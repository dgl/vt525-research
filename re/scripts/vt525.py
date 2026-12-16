#!/usr/bin/env python3
"""VT525 hardware model on top of emu51, grown register by register from firmware traces.

Usage: vt525.py ROM [max_instructions]
Unmodelled gate-array reads return 0 and are reported, so the summary shows what to do next.
"""
import sys
import collections
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from emu51 import Cpu
from dis51 import decode

CYC_PER_FRAME = 543400 / 24.0      # dot clock 39.629 MHz, CPU = /2, machine cycle = /12
CYC_PER_LINE = 1045 / 24.0
PS2_HALF = 66                      # machine cycles per half clock period (~12.5 kHz)


class Ps2Keyboard:
    """Byte-level PS/2 keyboard with enough clock-line detail for the firmware's edge counting.

    Gate array side (seen in 7:253A-25F0):
      7FFB read  bit1 = byte received, bits 2-3 = receive error, bit5 = clock line,
                 bit6 = transmit complete.   7FFB write 0Eh = clear status.
      7FFA read  = received byte.            7F78/7FF8 write = byte to send.
    """
    def __init__(self, cpu):
        self.cpu = cpu
        self.queue = collections.deque()    # (ready_cycle, byte)
        self.rx_start = None
        self.rx_byte = None
        self.rx_full = False
        self.data = 0
        self.tx_done_at = None
        self.tx_done = False
        self.sent = []
        self.send(0xAA, 600000)             # power-on BAT

    def send(self, b, delay):
        last = self.queue[-1][0] if self.queue else self.cpu.cycles
        self.queue.append((max(last + 22 * PS2_HALF + 200, self.cpu.cycles + delay), b))

    def poll(self):
        now = self.cpu.cycles
        if self.rx_start is None and self.queue and self.queue[0][0] <= now and not self.rx_full:
            self.rx_start = now
            self.rx_byte = self.queue.popleft()[1]
        if self.rx_start is not None and now >= self.rx_start + 22 * PS2_HALF:
            self.data = self.rx_byte
            self.rx_full = True
            self.rx_start = None
        if self.tx_done_at is not None and now >= self.tx_done_at:
            self.tx_done = True
            self.tx_done_at = None

    def status(self):
        self.poll()
        clk = 1
        if self.rx_start is not None:       # 11 low pulses, low first
            clk = ((self.cpu.cycles - self.rx_start) // PS2_HALF) & 1
        return (0x02 if self.rx_full else 0) | (clk << 5) | (0x40 if self.tx_done else 0)

    def clear(self, v):
        self.rx_full = False
        self.tx_done = False

    def read(self):
        self.poll()
        return self.data

    def write(self, b):
        self.sent.append(b)
        self.tx_done_at = self.cpu.cycles + 24 * PS2_HALF
        d = 30 * PS2_HALF
        if b == 0xFF:
            self.queue.clear(); self.send(0xFA, d); self.send(0xAA, 20000)
        elif b == 0xF2:
            self.send(0xFA, d); self.send(0xAB, 400); self.send(0x83, 400)
        elif b in (0xED, 0xF0, 0xF3, 0xF4, 0xF5, 0xF6, 0xF8, 0xFB) or b < 0x80:
            self.send(0xFA, d)
        elif b == 0xEE:
            self.send(0xEE, d)
        else:
            self.send(0xFE, d)              # PC keyboards answer unknown commands with resend


class Ramdac:
    """Bt481 at 7FA0-7FA7 (RS0-2 = low address bits). Writes are also sent to 7F20-7F27.

    RS: 0 write address, 1 palette data (3 writes/reads per entry, 6-bit), 2 pixel mask,
    3 read address, 4-7 overlay/command (stored only). Seen in 7:31C1 and 7:32FF.
    """
    def __init__(self):
        self.pal = [[0, 0, 0] for _ in range(256)]
        self.addr = 0
        self.comp = 0
        self.mask = 0xFF
        self.other = [0] * 8

    def write(self, rs, v):
        if rs == 0 or rs == 3:
            self.addr, self.comp = v, 0
        elif rs == 1:
            self.pal[self.addr][self.comp] = v & 0x3F
            self.step()
        elif rs == 2:
            self.mask = v
        else:
            self.other[rs] = v

    def read(self, rs):
        if rs == 1:
            v = self.pal[self.addr][self.comp]
            self.step()
            return v
        if rs == 2: return self.mask
        if rs in (0, 3): return self.addr
        return self.other[rs]

    def step(self):
        self.comp += 1
        if self.comp == 3:
            self.comp = 0
            self.addr = (self.addr + 1) & 0xFF


class Vt525(Cpu):
    def __init__(self, rom):
        # Linear RAM. The page register gives linear address bits 15-20 for CPU 8000-FFFF.
        # CPU 0000-7F7F is taken to be linear 20000-27F7F: the boot-time RAM clear (done with
        # the block mover) skips exactly that range, and the default page 05h puts linear
        # 28000 at CPU 8000, making segment 2 a flat 64K.
        self.mem = bytearray(0x200000)
        self.page = 0
        self.vbl = False
        self.frame = 0
        self.mover_log = []
        self.mover_last = 0
        self.rlatch = 0
        self.io_r = collections.Counter()
        self.io_w = collections.Counter()
        self.io_wvals = collections.defaultdict(list)
        self.io_rpc = collections.defaultdict(collections.Counter)
        self.regs = bytearray(256)
        self.wlog = collections.defaultdict(list)
        self.ports = []
        super().__init__(rom)
        self.kbd = Ps2Keyboard(self)
        self.dac = Ramdac()

    def here(self):
        return '%d:%04X' % (self.bank(), self.pc)

    def io_read(self, r):
        if r == 0xFB:
            self.video_poll()
            return self.kbd.status() | (0x10 if self.vbl else 0)
        if r == 0xFA: return self.kbd.read()
        if 0xA0 <= r <= 0xA7: return self.dac.read(r & 7)
        if r == 0xD6: return self.mover_last
        self.io_r[r] += 1
        self.io_rpc[r][self.here()] += 1
        return 0

    def io_write(self, r, v):
        self.regs[r] = v
        self.wlog[r].append(v) if len(self.wlog[r]) < 2000 else None
        if r == 0xFB:                       # write 1 to clear
            if v & 0x0E: self.kbd.rx_full = False
            if v & 0x10: self.vbl = False
            return
        if r == 0xF8:
            self.kbd.tx_done = False
            return self.kbd.write(v)
        if r == 0xC9:
            g = self.regs
            src = (g[0xC0] & 0x7F) | (g[0xC1] << 7) | (g[0xC2] << 15)
            dst = (g[0xC3] & 0x7F) | (g[0xC4] << 7) | (g[0xC5] << 15)
            cnt = (-(g[0xC6] | (g[0xC7] << 8))) & 0xFFFF
            if len(self.mover_log) < 4000:
                self.mover_log.append((self.insn, v, src, dst, cnt, self.here()))
            if v not in (0x13, 0x03):
                self.io_w[r] += 1; self.io_wvals[r].append(v)
            m = self.mem
            for k in range(cnt):            # ascending byte copy; overlap replicates
                m[(dst + k) & 0x1FFFFF] = m[(src + k) & 0x1FFFFF]
            self.mover_last = m[(dst + cnt - 1) & 0x1FFFFF] if cnt else 0
            return
        if r == 0xB6:                       # RAM page for 8000-FFFF (also written to 7F36)
            self.page = v
            return
        if 0xA0 <= r <= 0xA7: return self.dac.write(r & 7, v)
        self.io_w[r] += 1
        if len(self.io_wvals[r]) < 12:
            self.io_wvals[r].append(v)

    def xr(self, a):
        # RAM reads are pipelined: a read returns the byte fetched by the previous RAM read
        # and starts the fetch for this address (hence "MOVX; NOP; MOVX" everywhere, and
        # loops such as 2:D1BD that read address n+1 to obtain the data at n).
        if 0x7F80 <= a < 0x8000:
            return self.io_read(a & 0xFF)
        if self.page & 0x80:                # cartridge ROM mapped into data space: none fitted
            new = 0xFF
        elif a & 0x8000:
            new = self.mem[((self.page & 0x3F) << 15) | (a & 0x7FFF)]
        else:
            new = self.mem[0x20000 | a]
        v, self.rlatch = self.rlatch, new
        return v

    def xw(self, a, v):
        if a & 0x8000:
            if not self.page & 0x80:
                self.mem[((self.page & 0x3F) << 15) | (a & 0x7FFF)] = v
            return
        if a >= 0x7F80:
            return self.io_write(a & 0xFF, v)
        self.mem[0x20000 | a] = v

    def pin_r(self, port):
        if port == 0xB0:                    # P3.2 = INT0: keyboard byte or vertical interrupt
            self.video_poll()
            self.kbd.poll()
            return 0xFB if (self.kbd.rx_full or self.vbl) else 0xFF
        return 0xFF

    def video_poll(self):
        f = int(self.cycles // CYC_PER_FRAME)
        if f != self.frame:
            self.frame = f
            self.vbl = True

    def port_w(self, port, v):
        if len(self.ports) < 400 and (not self.ports or self.ports[-1][1:3] != (port, v)):
            self.ports.append((self.insn, port, v, self.here()))


def summary(cpu, rom, pcs):
    print('ran %d instructions, %.2f s emulated, now at %s SP=%02X IE=%02X TCON=%02X' % (
        cpu.insn, cpu.cycles * 24 / 39.629e6, cpu.here(), cpu.sfr[0x81], cpu.sfr[0xA8], cpu.sfr[0x88]))
    print('\nhot PCs at end:')
    for (b, pc), n in sorted(pcs.most_common(14), key=lambda x: x[0]):
        _, txt, _, _ = decode(rom[b << 16:(b + 1) << 16], pc)
        print('  %d:%04X x%-5d %s' % (b, pc, n, txt))
    print('\nunmodelled gate array reads:')
    for r in sorted(cpu.io_r):
        top = ', '.join('%s x%d' % kv for kv in cpu.io_rpc[r].most_common(3))
        print('  7F%02X x%-7d from %s' % (r, cpu.io_r[r], top))
    print('\nunmodelled gate array writes (first values):')
    for r in sorted(cpu.io_w):
        if r in (0x20, 0x21, 0xA0, 0xA1):
            continue
        print('  7F%02X x%-6d %s' % (r, cpu.io_w[r], ' '.join('%02X' % v for v in cpu.io_wvals[r])))
    print('\nport writes (first 40 changes):')
    for i, p, v, h in cpu.ports[:40]:
        print('  @%-8d P%d=%02X at %s' % (i, (p - 0x80) >> 4, v, h))
    print('\nblock mover commands (last 25 of %d):' % len(cpu.mover_log))
    for i, c, src, dst, cnt, h in cpu.mover_log[-25:]:
        print('  @%-9d cmd=%02X src=%06X dst=%06X count=%04X at %s' % (i, c, src, dst, cnt, h))
    print('\nkeyboard got: %s' % ' '.join('%02X' % b for b in cpu.kbd.sent))
    print('IRAM 22h=%02X 27h=%02X 58h=%02X 59h=%02X 77h=%02X  E0-E7=%s  pages used=%s' % (cpu.ram[0x22], cpu.ram[0x27], cpu.ram[0x58], cpu.ram[0x59], cpu.ram[0x77], cpu.ram[0xE0:0xE8].hex(), ''))


def main():
    rom = open(sys.argv[1], 'rb').read()
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 2_000_000
    cpu = Vt525(rom)
    pcs = collections.Counter()
    try:
        while cpu.insn < limit:
            if cpu.insn > limit - 20000:
                pcs[(cpu.bank(), cpu.pc)] += 1
            cpu.step()
    except Exception as e:
        print('STOP:', repr(e), 'at', cpu.here())
    summary(cpu, rom, pcs)


if __name__ == '__main__':
    main()
