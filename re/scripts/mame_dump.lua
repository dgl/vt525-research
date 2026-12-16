-- Dump VT525 linear RAM (CPU internal RAM to FILE.iram, display cells to FILE.cells, screen to snap/) after DUMP_AFTER emulated seconds, then exit.
-- mame vt525 -autoboot_script re/scripts/mame_dump.lua   (env: DUMP_AFTER, DUMP_FILE)
local after = tonumber(os.getenv("DUMP_AFTER") or "30")
local path = os.getenv("DUMP_FILE") or "ram.bin"
local done = false

-- KEYS="8:F3;9.5:Down;11:Shift (Left)+a  A": press the named keyboard fields at the given times (seconds)
local presses = {}
for item in string.gmatch(os.getenv("KEYS") or "", "[^;]+") do
	local t, names = string.match(item, "^([%d%.]+):(.+)$")
	local fields = {}
	for name in string.gmatch(names, "[^+]+") do
		local found = nil
		for tag, port in pairs(manager.machine.ioport.ports) do
			if port.fields[name] then found = port.fields[name] end
		end
		if not found then error("no input field named " .. name) end
		fields[#fields + 1] = found
	end
	presses[#presses + 1] = { at = tonumber(t), fields = fields, state = 0 }
end

-- NMBAUD=13: set the comm1 null modem's speed (an RS232_BAUD_* value from bus/rs232/rs232.h; 13 = 115200, default 7 = 9600)
do
	local baud = tonumber(os.getenv("NMBAUD") or "7")   -- always set: MAME saves the value in cfg/
	for tag, port in pairs(manager.machine.ioport.ports) do
		if string.find(tag, "comm1:null_modem:RS232_[TR]XBAUD") then
			for name, field in pairs(port.fields) do field.user_value = baud end
		end
	end
end

-- BPS=file (needs -debug -debugger none): lines of "HEXADDR debugger-action", e.g. 2ABC logerror "rx p1=%02X\n",p1
if os.getenv("BPS") then
	local dbg = manager.machine.devices[":maincpu"].debug
	for line in io.lines(os.getenv("BPS")) do
		local addr, action = string.match(line, "^(%x+) (.*)$")
		if addr then dbg:bpset(tonumber(addr, 16), "1", action .. "; g") end
	end
	manager.machine.debugger.execution_state = "run"
end

-- TAPS=file TAP_AFTER=seconds: from TAP_AFTER on, profile RAM writes per instruction. At exit the file gets one
-- line per (ROM bank, PC): lowest and highest linear RAM address written and the number of writes.
local taps_file, tap_after, tap_handle = os.getenv("TAPS"), tonumber(os.getenv("TAP_AFTER") or "0"), nil
local tap_stats = {}
local function install_taps()
	local cpu = manager.machine.devices[":maincpu"]
	local ram = manager.machine.memory.shares[":ram"]
	local state = cpu.state
	tap_handle = cpu.spaces["xdata"]:install_write_tap(0x0000, 0xffff, "profile", function(offset, data, mask)
		if offset >= 0x7f00 and offset < 0x8000 then return end
		local lin
		if offset >= 0x8000 then
			lin = ((ram:read_u8(0x27f36) & 0x3f) << 15) | (offset & 0x7fff)
		elseif offset < 0x1000 then
			lin = 0x20000 | ((offset + (ram:read_u8(0x27f3b) << 11)) & 0x7fff)
		elseif offset < 0x1800 then
			lin = 0x20000 | ((offset - 0x1000 + (ram:read_u8(0x27f3f) << 11)) & 0x7fff)
		else
			lin = 0x20000 | offset
		end
		local key = ((state["P1"].value >> 4) & 7) * 0x10000 + state["CURPC"].value
		local st = tap_stats[key]
		if not st then
			tap_stats[key] = { lin, lin, 1 }
		else
			if lin < st[1] then st[1] = lin end
			if lin > st[2] then st[2] = lin end
			st[3] = st[3] + 1
		end
	end)
end

emu.register_frame_done(function()
	local now = manager.machine.time:as_double()
	if taps_file and not tap_handle and now >= tap_after then install_taps() end
	for _, p in ipairs(presses) do
		if p.state == 0 and now >= p.at then
			for _, f in ipairs(p.fields) do f:set_value(1) end
			p.state = 1
		elseif p.state == 1 and now >= p.at + (tonumber(os.getenv("HOLD")) or 0.12) then
			for _, f in ipairs(p.fields) do f:set_value(0) end
			p.state = 2
		end
	end
	if not done and manager.machine.time:as_double() >= after then
		done = true
		local share = manager.machine.memory.shares[":ram"]
		local f = assert(io.open(path, "wb"))
		local chunk = {}
		for i = 0, share.size - 1 do
			chunk[#chunk + 1] = string.char(share:read_u8(i))
			if #chunk == 65536 then f:write(table.concat(chunk)); chunk = {} end
		end
		f:write(table.concat(chunk))
		f:close()
		local iram = manager.machine.memory.shares[":maincpu:internal_ram"]
		f = assert(io.open(path .. ".iram", "wb"))
		for i = 0, iram.size - 1 do f:write(string.char(iram:read_u8(i))) end
		f:close()
		local pal = manager.machine.palettes[":ramdac"]
		if pal then
			f = assert(io.open(path .. ".pal", "w"))
			for i = 0, 255 do f:write(string.format("%02x %06x\n", i, pal:pen_color(i) & 0xffffff)) end
			f:close()
		end
		local cells = manager.machine.memory.shares[":cells"]
		if cells then
			f = assert(io.open(path .. ".cells", "wb"))
			for i = 0, cells.size - 1 do f:write(string.char(cells:read_u8(i))) end
			f:close()
		end
		if taps_file then
			f = assert(io.open(taps_file, "w"))
			for key, st in pairs(tap_stats) do
				f:write(string.format("%d:%04X %06X %06X %d\n", key >> 16, key & 0xffff, st[1], st[2], st[3]))
			end
			f:close()
		end
		manager.machine.video:snapshot()
		manager.machine:exit()
	end
end)

-- KBDLOG=1: print every byte the firmware reads from or writes to the keyboard port.
if os.getenv("KBDLOG") then
	local sp = manager.machine.devices[":maincpu"].spaces["xdata"]
	kbd_rtap = sp:install_read_tap(0x7ffa, 0x7ffa, "kbdr", function(offset, data, mask)
		print(string.format("%.3f kbd rx %02X", manager.machine.time:as_double(), data))
	end)
	kbd_wtap = sp:install_write_tap(0x7ff8, 0x7ff8, "kbdw", function(offset, data, mask)
		print(string.format("%.3f kbd tx %02X", manager.machine.time:as_double(), data))
	end)
end

-- WATCH=hexaddr: print every write to that XDATA address with the time, ROM bank and PC.
if os.getenv("WATCH") then
	local cpu = manager.machine.devices[":maincpu"]
	local wa = tonumber(os.getenv("WATCH"), 16)
	watch_tap = cpu.spaces["xdata"]:install_write_tap(wa, wa, "watch", function(offset, data, mask)
		print(string.format("%.3f watch %04X <- %02X at %d:%04X", manager.machine.time:as_double(), offset, data,
			(cpu.state["P1"].value >> 4) & 7, cpu.state["CURPC"].value))
	end)
end

-- TRACE="start,end,file" (needs -debug -debugger none): instruction trace of the CPU between two emulated times,
-- each line prefixed with the ROM bank.
if os.getenv("TRACE") then
	local t0, t1, file = string.match(os.getenv("TRACE"), "^([%d%.]+),([%d%.]+),(.+)$")
	local state = 0
	local function start()
		manager.machine.debugger:command('trace ' .. file .. ',maincpu,noloop,{tracelog ' ..
			(os.getenv("TRACEFMT") or '"%X ",(p1>>4)&7') .. '}')
		state = 1
	end
	if tonumber(t0) == 0 then
		start()		-- as early as a script can: some instructions have run by now
	end
	trace_periodic = emu.add_machine_frame_notifier(function()
		local now = manager.machine.time:as_double()
		if state == 0 and now >= tonumber(t0) then
			start()
		elseif state == 1 and now >= tonumber(t1) then
			manager.machine.debugger:command('trace off,maincpu')
			state = 2
		end
	end)
	manager.machine.debugger.execution_state = "run"
end
