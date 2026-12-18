# The emulators built from these notes

Three models of the VT525 run its firmware. Each was a way of finding out what the hardware
does (a guess that is wrong shows on the screen or stops the firmware), and what they
assume is as much part of the record as what was read in the ROM. The hardware is in
[asic-registers.md](asic-registers.md), the firmware in [firmware.md](firmware.md).

| Model | Where | State |
|---|---|---|
| Python | `re/scripts/vt525.py` (CPU: `emu51.py`) | The first. Memory map, block mover, keyboard dialogue; the self-test passes. No display. Kept for the fuzzing harness (firmware-audit.md) |
| MAME driver | `re/mame-vt525.patch`, against mamedev/mame 701cae98 | Display, EEPROM, serial ports, LK411 keyboard. Not upstream |
| C core | [xvt525](https://github.com/dgl/xvt525), `core/` | The most complete; a second implementation written from these notes and the MAME driver. Has an X11 frontend and a headless runner (`regress/vtrun`) |

## What all of them assume

Where the hardware is not known the models do the simplest thing the firmware accepts:

- RAM is 64 pages of 32K, all there; the firmware then takes its sixteen-page layout, which
  is probably not the real board's.
- The block mover and the cell commands take no time, and P1.0 (ready) is always high.
- The T0 input gets 12/13 of the line rate.
- The vertical interrupt comes after line 480 of 520.
- A register nothing is known of reads 00h.
- The parallel port is not there (its status reads 00h, which is "ready"), nor is the sound
  beyond noticing that the bell rang.
- Serial flow control levels are not modelled (the C core), or guessed (MAME: the level
  events are raised at threshold x 16 and "extra" x 16 bytes in the ring).
- The keyboard answers FAh to AFh and gives 83h as its second identity byte.

## MAME driver

The `vt525` machine starts to "Selftest OK", shows the screen with fonts, colours, dim,
blink (72 frames each way, using palette entries 10-1F), double-size characters, window
frames, soft fonts (command BCh), 132 columns and 36 and 48 lines, and takes keys from an
`lk411_device` (`bus/pc_kbd/lk411.cpp`: high level, with its own key matrix, each key at
row x 16 + column = its scan code). EEPROM is MAME's 24C16. Display cells are a private
array indexed by the full row number.

Not in it, all of which the C core has:

- smooth scroll (lines below the region jump down a row during a scroll);
- the cell copy command 9Dh (Set-Up's character set table has its rules on one row only);
- the frame colour register (the frame is always drawn, in entry 7) and the reversed
  screen bit;
- invisible text;
- the bell;
- a default EEPROM image: until Session, Save settings for all has been done once, saved
  settings do not survive a restart (firmware.md, "Settings in the EEPROM").

MAME's own PC keyboards (pcat101, ms_naturl) need ROMs that are not here, so they are not
offered and are untested with this firmware. An earlier generic PS/2 device that
translated set 2 to set 3 was dropped for the LK411.

Checked in MAME with the V2.1 ROM: "Selftest OK" with no NVR or Comm errors; the DA and DSR
replies in firmware.md; Set-Up opens with F3 and has the Color menu; SGR colours and bold,
DECAC, DECCTR set and report, DECDWL and DECDHL, DECCOLM, DECSNLS 36, ICH, DCH, IL, DL and
scrolling display as expected; keys typed arrive at the host.

### Tools for it

- `re/scripts/mrun.sh SECS DUMP [mame args]`: a headless run. `KEYS="14:F3;15:Down"`
  presses keys; `BPS=file` with `-debug -debugger none` logs at breakpoints (see
  `mame_dump.lua`). Dumps RAM, IRAM, display cells (`cells.py DUMP.cells [-a]`), the
  palette, and a PNG.
- `re/scripts/serial_test.py SECS DUMP 'bytes or [(t, bytes), ...]' 0 [mame args]`: Comm1
  on a socket; prints what the terminal sent back.

### Two places MAME's 8051 differs from Intel's definition

Found by running ROMs of random instructions (`regress/fuzzrom.py`) through MAME and the C
core and comparing every register after every instruction (`regress/tracecmp.py`,
`regress/mametrace.sh`):

- MUL AB sets OV from bit 8 of the product (`result & 0x100`), not when the product is
  above 255: 12h x 5Ch = 0678h leaves OV clear in MAME.
- SUBB computes OV from `(s8)a - (s8)(data + c)`, which is wrong when data + c wraps (data
  7Fh or FFh with carry set): 1Fh - 7Fh - 1 sets OV in MAME.
- DIV AB by zero leaves A and B unchanged in MAME (undefined on the chip); the core does
  the same.

The core follows Intel. With the two differences imitated, eight random ROMs (about five
million instructions) and the first 978599 instructions of the real start-up match MAME
exactly; later stretches match until the timing of the two keyboard models differs.

## C core and X frontend

How it draws the screen is in xvt525's
[DISPLAY.md](https://github.com/dgl/xvt525/blob/main/DISPLAY.md), and how it is put
together and tested in its `AGENTS.md`. What it showed about the firmware:

- Speed: the core runs the terminal at about 85 times real time on the Linux build
  machine, a little over 1% of a processor at real speed.
- Waiting: the core does not know the addresses of the firmware's idle loops. It marks a
  place, and when the program is back there with the processor's state unchanged, having
  changed nothing outside it and read nothing that changes by itself, it passes over whole
  turns of the loop up to the next hardware event (`wait_loop()`). Runs with this on and
  off end with the same RAM, internal RAM, display and serial output in five scenarios of
  40 s. Idle costs about 1 ms of host time for a second of the terminal's, from 14.
- The X frontend, when nothing is passing, runs the terminal ahead until its screen would
  change and sleeps until then, going back to a kept copy if woken sooner: three wakeups a
  second (the cursor), and one every 8 s with a steady cursor.
- It waits 1.5 s after a serial port comes up before starting the program, since the
  terminal loses input until then.
- It tells the pseudo-terminal the UART's speed, because programs pad by it: OpenBSD's ksh
  pads its clear-screen (`clear=\E[H\E[2J$<50>`) with NULs counted from the tty's speed,
  213 of them at Linux's default of 38400, which a terminal at 9600 takes 0.2 s to get
  through.
- It reads the Fkey rate limit of session 1 from the firmware's RAM to decide whether
  programs' output may run ahead of the line's speed, and the page size to set the tty's
  window size (and its size in pixels, so that tmux does not send the xterm requests that
  the firmware takes for DECSLPP). The offsets are in firmware.md and hold for V2.1 only.

## Wrong turns

Readings that were wrong for a while, with what they looked like, in case the same thing is
seen again:

| Reading | What it caused | Right |
|---|---|---|
| Every timer 0 interrupt is the firmware's tick (T0 fed 4/13 of the line rate) | everything timed by the tick ran at a third of its speed; TD/SMP credits every 60 ms where a VT520 sends them every 20 | every third interrupt is the tick |
| Low RAM is all fixed | every session set up in the same bytes, no session had a port, no input; "115200" as the default speed | the windows of 7FBB and 7FBF |
| RAM reads are ordinary | the firmware restarts itself after about 10 s | reads come one access late |
| Font number f is at column f x 8, and only font 0 is shown | `v` for the checkerboard, DEC Technical wrong | columns 0, 16, 24 by the attribute's low bits |
| 7FBA's low bits choose a palette group | grey text | not known what it is |
| Bit 3 of 7FB1 is "frame shown" | the frame flashed once a second | the firmware toggles it every second regardless |
| The line table ends at an FFh entry | | attribute bit 6 marks the last line |
| 7FB5 is the number of lines | (not used by any model) | it follows the height of a row |
| A RAM group has four or eight pages | | four or sixteen |
| The rate limits are at session + 1502h | the Fkey limit read as None after any visit to Set-Up | + 1402h (tdsmp.md) |
| The keyboard repeats keys (F8h taken to allow it) | 52 characters for a key held 2 s, not 39 | the firmware repeats them itself |
