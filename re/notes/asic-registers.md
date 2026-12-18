# VT525 hardware: the gate array and what it controls

What is known of the VT525's hardware as the firmware sees it: the memory map, every gate
array register the V2.1 firmware touches, the display, the ports. The board itself (parts,
clocks, the ROM image) is in [hardware.md](hardware.md). What the firmware does with the
hardware, and where it keeps things in RAM, is in [firmware.md](firmware.md). The emulators
built from these notes are described in [emulators.md](emulators.md); how `xvt525` draws the
screen, and where that may differ from a real terminal, is in that repository's
[DISPLAY.md](https://github.com/dgl/xvt525/blob/main/DISPLAY.md).

Nothing here was measured on a real VT525. The sources are the firmware image, read as
disassembly and run in emulation, and the owner's VT520 (mono, firmware V2.1), used as a
black box. Each claim is marked:

- *seen*: read in the disassembly at the address given, or watched while the firmware ran in
  emulation (register writes logged, memory compared before and after a change). This says
  what the firmware does. What the chip does with it is a further step.
- *inferred*: follows from things seen, and the emulators work when built that way.
- *guess*: fits, nothing more.
- "VT520" means it was checked on the owner's terminal, by eye or from photographs.

Code addresses are `bank:address`; `c:` is the code at 0030-0983, which is the same in every
bank. Registers are given by their address in external data space (XDATA).

## Summary

An 80C32 runs 512K of ROM in eight banks. One Toshiba TC160G41AF gate array does everything
else: it decodes the bus, drives three 256K x 4 DRAMs and pages them into the CPU's data
space, moves blocks of memory, holds the display (a memory of character cells it is given
commands to write, a line table it reads from RAM, fonts it reads from RAM), and contains
three UARTs with receive buffers in RAM, the PS/2 keyboard port, the parallel port and the
sound output. Pixels leave it as palette indexes for a Bt481 RAMDAC. A 24C164 EEPROM hangs
on two CPU port pins.

## CPU

Philips P80C32 at 19.8145 MHz (half the dot clock). *[VCF]*, see hardware.md

| Pin | Use | Status |
|---|---|---|
| P0, P2 | multiplexed bus. The firmware reaches the registers both as `MOV DPTR,#7Fxx` and as `MOV P2,#7Fh` with `MOVX @R0` | *seen* |
| P1.0 | in: gate array ready. `JNB P1.0,$` before each mover command and some writes of 7FB2 | *seen* 7:28DD; that it means "ready" is *inferred* |
| P1.1 | EEPROM SCL | *seen* 0:3423-34CD |
| P1.2 | EEPROM SDA | *seen* |
| P1.3 | set at reset (7:295A), not otherwise followed | unknown |
| P1.4-P1.6 | ROM bank, through a latch clocked by ALE: A16-A18. P1 is FFh after reset, so bank 7 runs first | *[VCF]*, *seen* |
| P3.2 INT0 | gate array: keyboard byte, vertical interrupt (status in 7FFB) | *seen* c:0100 |
| P3.3 INT1 | gate array: serial ports | *seen* 5:1A6C |
| P3.4 T0 | pulses at about 35.0 kHz, counted by timer 0 | *seen*; the source is a *guess*, below |

TMOD is 26h: timer 0 is an 8-bit auto-reload counter of pulses on T0 (reload 16h, an
interrupt every 234 pulses). *seen*

### Interrupts

| Vector | Source | What is known |
|---|---|---|
| INT0 (0003 -> c:0100) | 7FFB bit 1: keyboard byte received. Bit 4: vertical interrupt, once a frame (72.9 Hz) | *seen*. Bits are cleared by writing them back as ones (02h, 0Eh, 10h) |
| T0 (000B -> c:0534) | 234 pulses on P3.4: about 149.6 a second | *seen*. Every third is the firmware's 50 Hz tick |
| INT1 (0013 -> 13E4, then 5:1A6C) | any serial port with an enabled event (the port's interrupt register) | *seen* |

The T0 input: the firmware's time of day clock counts 2992 ticks to the minute, three
interrupts to a tick, 234 pulses to an interrupt, which makes the input 35.0 kHz. *seen*
(c:0534-058D). It is not the line rate (37.922 kHz). 12/13 of the line rate fits, which
would be one pulse for each of the 480 displayed lines of the 520 in a frame, and is what
both emulators feed. *guess*. Two things on the VT520 agree with the resulting speed: its
cursor is on for 0.67 s and off for 0.33 s (video at 30 frames a second) where the emulated
firmware switches it 0.66 s and 0.34 s apart, and it grants TD/SMP credits every 20 ms.
Without pulses the firmware never looks at received data or the keyboard queue.

## The data address space

| CPU address | What is there | Status |
|---|---|---|
| 0000-0FFF | low RAM, 4K of it chosen by 7FBB: the firmware's "current session" | *inferred*, below |
| 1000-17FF | low RAM, 2K of it chosen by 7FBF: its "current port" | *inferred* |
| 1800-7EFF | low RAM, fixed | *seen* |
| 7E00-7EFF | low RAM that the gate array reads as well: the two line tables | *inferred* |
| 7F00-7F7F | low RAM. The firmware keeps a copy of each write-only register here, 80h below the register | *seen* |
| 7F80-7FFF | gate array registers | *seen* |
| 8000-FFFF | a 32K page of RAM chosen by 7FB6, or the ROM cartridge when its bit 7 is set | *seen* |

Code space is the ROM bank alone. The firmware looks for a ROM cartridge by comparing ten
bytes of its own signature at 0030 (`AA 55 25 32 "DEC520"`) with data space at the same
address with bit 7 of 7FB6 set (7:004E). *seen*; that this is the cartridge check is a
*guess* (the firmware has a "ROM cartridge" self-test error).

## RAM

### Linear addresses and pages

The block mover, the page register and the cell commands that name a font all use one
linear address for RAM. A 32K page n is linear n << 15, and 7FB6 (low six bits) puts a page
at CPU 8000-FFFF. *seen*

Page numbers are in four groups of sixteen: 00-0F, 10-1F, 20-2F, 30-3F. The firmware sizes
each group at start-up (7:2BFA, 7:2D4E) and takes it to hold no pages, four, or sixteen:

- It writes the page number to offset 55h, and its complement to AAh, of the first four
  pages of the group and reads them back. A mismatch: the group is absent.
- It then writes the fifth page the same way and reads the first again. Unchanged: sixteen
  pages. Overwritten (the fifth is the first again): four.
- The results go to IRAM E0-E7, two bytes a group: `00 00`, `0F 00` or `FF FF`, which read
  as a map of the sixteen pages. Flags: 22h.7 = group 0 has sixteen; 27h.4, .5, .6 = groups
  1, 2, 3 present; 27h.1, .2, .3 = they have sixteen (7:2DE8). *seen*
- It refuses to go on unless group 0 is present, group 2 is present, and group 1 is present
  or group 0 has sixteen pages. Group 3 may be absent. *seen* (7:2DE8-2E69)

Four pages is 128K bytes and sixteen is 512K: what a 256K x 4 and a 1M x 4 DRAM hold if a
byte is two of its four-bit words. So each of the board's three 256K x 4 chips is probably
one group of four pages, and the gate array would take a larger chip in a group's place.
*guess*: it fits the two sizes the firmware allows for and the three groups it insists on
when they are small, and nothing else was found to say how the chips are wired. hardware.md
notes that a VT520 has two DRAMs; this firmware would not start on two groups of four, so
either that board differs in more than the count or its ROM does.

The test itself cannot tell eight pages from sixteen. The map of sixteen it stores and the
pages the firmware goes on to use (0A-0D) say sixteen.

### Low RAM

CPU 0000-7F7F is RAM that also has a linear address, because the firmware uses the block
mover on it: with sixteen pages in group 0 it clears CPU 0100-7EFF with destinations
020100-027E00 and fills the line table by copying 027E00 to 027E01. So low RAM is page 04h
there, and the page the firmware leaves at 8000-FFFF, 05h, makes the 64K above linear 20000h
one flat piece. *seen* (the mover's addresses), *inferred* (the mapping)

With four pages in group 0 the firmware leaves page 11h selected instead (7:2AA7), and
writes A0h to 7FB0 where it otherwise writes 80h (7:2A98: bit 5 is the complement of
22h.7). *seen*. Page 04h does not exist then, so low RAM must be somewhere else, and 7FB0
bit 5 is the only thing the firmware does differently that the gate array can see.
*inferred*: bit 5 of 7FB0 puts low RAM at page 10h (linear 80000h) instead of 04h. 7FB0 is
A0h from reset until the sizing is done, so until then low RAM would be page 10h on any
board; the test itself keeps its results in the CPU's internal RAM.

### Layouts tried in emulation

A throwaway build of the `xvt525` core gave each group four or sixteen pages (or none),
with low RAM at page 10h when 7FB0 bit 5 is set, and was started with the factory settings
and one word sent to it. *seen*:

| Groups 0, 1, 2, 3 | Result | 7FB0 | Pages selected once running |
|---|---|---|---|
| 16, 16, 16, 16 (what the emulators have) | starts | 80h | 05, 0C, 0D |
| 16, -, 4, - and every other with 16 in group 0 and something in group 2 | starts | 80h | 05, 0C, 0D |
| 4, 4, 4, - (three 256K x 4 chips) | starts | A0h | 11, 23 |
| 4, 4, 16, - | starts | A0h | 11, 26, 27 |
| 4, 16, 4 or 16, - | starts | A0h | 11, 18, 19 |
| 4, 4, 4, 4 | starts | A0h | 11, 32, 33 |
| 4, -, 4 / 4, 4, - / 16, -, - / -, 16, 16 | does not start | | |

Where it starts, the picture is the same to the pixel in every layout, so the fonts are at
linear 10000h in all of them and the display does not depend on where page memory is. Only
this was tried in the small layouts: not Set-Up, other sessions, soft fonts or 132 columns.

So on the real board the firmware very likely runs with page 11h as its default and its
tables in other pages than the emulators show. The emulators give all 64 pages (2 MB), the
firmware takes group 0 to have sixteen, and everything below about where the firmware keeps
things (page memory at linear 50000h, soft fonts at 30000h, session data at 20000h + n x
1800h) is for that layout only. The gate array's own fixed addresses, as far as known, are
the fonts at 10000h and the line tables in low RAM.

### Windows in low RAM: 7FBB and 7FBF

CPU 0000-0FFF shows low RAM from offset 7FBB << 11, and CPU 1000-17FF from offset
7FBF << 11. The firmware writes 7FBB = 03h, 06h, 09h, 0Ch (table at c:08AB) to reach the
data of sessions 1-4 at offsets 1800h, 3000h, 4800h, 6000h, and 7FBF = 05h, 08h, 0Bh (c:08AF)
for offsets 2800h, 4000h, 5800h, before any access to "current session" data at CPU
0000-0FFF or "current port" data at 1000-17FF (c:08C3, c:08D0). *seen*. Each of those three
2K pieces begins with a serial port's 1K receive ring (the ring bases are 28h, 40h, 58h)
and has the port's data after it. *inferred*: without the windows the firmware sets up
every session in the same bytes, no session gets a port, and no input is processed; with
them the status line reads "S1=comm1" and all four sessions work. 7FBB = 00h and 7FBF = 02h
(the reset values, from the table at 7:2B96) are no offset at all.

The firmware walks 7FBB through the sessions about every 60 ms, so its value says nothing
about what is on the screen.

### Reads come one access late

A read of RAM returns the byte fetched by the read before it and starts the fetch for its
own address. Every RAM read in the firmware is `MOVX A,@DPTR / NOP / MOVX A,@DPTR`, and the
loop at 2:D1BD reads address n + 1 to get the byte at n; with ordinary reads the firmware
restarts itself after about ten seconds. *seen*. The registers at 7F80-7FFF are read with a
single `MOVX`. One latch for low and paged RAM alike is what the emulators have. Why the
board does this is not known (a DRAM cycle that finishes after the CPU's read strobe would
look like it).

## The registers, 7F80-7FFF

Every register the V2.1 firmware reads or writes. Found by scanning the ROM for the two
forms of access and checking the hits by hand, and by counting the reads and writes of each
register while the firmware ran through the display tests, Set-Up, printing and half an
hour left idle (see "How these were found"). W: values the firmware writes. An address not
listed is not accessed.

| Address | Name here | W values, and what it is | Status |
|---|---|---|---|
| 7F90-7F9C | Comm2 | UART, see "Serial ports" | |
| 7FA0-7FA3 | RAMDAC | Bt481: palette write address, data, pixel mask (FFh), read address | *seen* 7:31C1-32FF |
| 7FA4-7FA7 | RAMDAC | Bt481 registers 4-7. Written each time the video group of shadows is applied: A4 = 28h, A5 = 00h, A6 = E0h, A7 = 00h | *seen*; meaning not worked out |
| 7FA8-7FAF | parallel | see "Parallel port" | |
| 7FB0 | system | A0h at reset; E0h then A0h around loading the register table and at keyboard start; then 80h, or A0h with four pages in group 0 | bit 5 *inferred* (low RAM, above); bits 6, 7 unknown |
| 7FB1 | display control | 80h, 82h, 88h, 8Ah; AEh in the CRT saver | see "Display" |
| 7FB2 | cell context | E0h-EAh, 9xh, 7xh, 50h | see "Cell commands" |
| 7FB3 | sound | F0h, 70h, B0h, 30h | see "Sound" |
| 7FB4 | sound | 1Dh, always | unknown (pitch?) |
| 7FB5 | | 00h, then scanlines to a row less four: 0Ch, 06h, 04h | *seen* 3:69C6; purpose unknown |
| 7FB6 | RAM page | page at 8000-FFFF; bit 7 = cartridge | *seen* |
| 7FB8 | mode | scanlines to a row, 132 columns, reversed screen | see "Display" |
| 7FB9 | frame colour | 07h, 00h; 31h at reset | *inferred* |
| 7FBA | | 02h or 03h; bit 0 from bit 7 of the session's byte at +11h (0:C2EF) | unknown |
| 7FBB | session window | 00h, 03h, 06h, 09h, 0Ch | *inferred*, above |
| 7FBC-7FBE | second window | as 7FB8-7FBA, for the lower of two windows. 5Fh, 31h, 03h at reset, then 7FBC = 07h | *inferred*, not exercised |
| 7FBF | port window | 02h, 05h, 08h, 0Bh | *inferred*, above |
| 7FC0-7FC7 | mover | addresses and count; for cell commands character, attribute, column, row | *seen* |
| 7FC9 | mover command | 13h, 03h copies; 9Ch, 9Dh, 9Eh, BCh cell commands | *seen* |
| 7FCA-7FCC | smooth scroll | scanline offset, last line, first line | *inferred* |
| 7FCD | rendition | for the cells written next | *seen*, VT520 |
| 7FCE | size | double width and height, for the cells written next | *seen*, VT520 |
| 7FCF | colours | foreground << 4 or background, for the cells written next | *seen* |
| 7FD0, 7FD2 | | 00h and 88h, rewritten with the video group of shadows. 3:1EF7 saves 7FD2's copy and writes 88h | unknown |
| 7FD6 | mover data | read: the last byte the mover moved. The self-test also writes it (13h, 7:2CAE) | read is a *guess* that fits |
| 7FD7 | | 00h at reset (7:2975), nothing after | unknown |
| 7FD8-7FDB | Comm1, Comm3 | the UARTs' last two registers | |
| 7FE0-7FEA | Comm3 | UART | |
| 7FEB-7FF5 | Comm1 | UART | |
| 7FF6 | | 00h at reset (7:2970), nothing after | unknown |
| 7FF8-7FFB | keyboard | data out, control, data in, status | see "Keyboard port" |

Not accessed at all: 7F80-7F8F, 7F9D-7F9F, 7FB7, 7FC8, 7FD1, 7FD3-7FD5, 7FDC-7FDF, 7FF7,
7FFC-7FFF. *seen* (the scan; the few byte patterns that match in those ranges have P2 set to
something other than 7Fh). A register that does not exist reads as 00h in the emulators,
which is a *guess*.

### Shadows and the vertical interrupt

The registers that are written cannot be read back, so the firmware writes each value twice:
to the register and to RAM 80h below it. *seen*

Display registers are changed between frames. Main code writes only the copy, sets a bit in
IRAM 6Eh, and waits (`MOV A,6Eh / JNZ`) for the vertical interrupt (c:017C-024A) to copy it
into the register. Bit 7 of 6Eh must be set as well for any to be applied. *seen*

| 6Eh bit | Registers applied |
|---|---|
| 0 | 7FB1, 7FB5 |
| 1 | 7FB8, 7FB9, 7FBA |
| 2 | 7FBC, 7FBD, 7FBE |
| 3 | 7FCA, 7FCB, 7FCC |
| 4 | 7FD0, 7FD2, 7FA4-7FA7 |

At reset the firmware loads 33 registers from a table of (register, group, value) at
7:2B96; the group byte is the 6Eh bit above and is not used by the loader. Its values:
D7 = 00, F6 = 00, D0 = 00, D2 = 88, A4 = 28, A6 = E0, B1 = 80, BF = 02, BB = 00, A2 = FF,
CA = 0F, CB = 3F, CC = 3F, B8 = 0F, B9 = 31, BD = 31, BA = 03, BE = 03, BC = 5F, then the
serial ports (E2, 92 = C0 twice; EB = 01, EC = 55, EF = FB, F0 = 00, F2 = 28, F3 = FC,
F1 = 04, D9 = 02, ED = C0 twice). *seen*

## Video timing

From hardware.md: dot clock 39.629 MHz, 1045 dots to a line (37.922 kHz), 520 lines to a
frame (72.928 Hz), 802 by 480 visible. *[VCF]* The firmware has no register for any of it;
the vertical interrupt is its only view of the raster. Where in the frame the interrupt
comes is not known; the emulators raise it after line 480. Sync and porches were not
measured.

The dots are not square. In one photograph of the owner's VT520, taken from a little above
and so only roughly, the 480 lines fill the height of the tube's picture and the 802 dots
about nine tenths of its width: a dot is about 1.4 times as tall as it is wide. (Filling a
4 to 3 screen both ways would make it 1.25.) What a VT525 looks like depends on the
monitor it is given.

## Block mover

The gate array copies bytes of RAM on command. *seen* (7:2899, 7:28DD) and modelled; the
firmware's memory clear, scrolling of page memory and row clears go through it.

- 7FC0-7FC2: source, a linear address. C0 = bits 0-6, C1 = bits 7-14, C2 = bits 15 up.
- 7FC3-7FC5: destination, packed the same way.
- 7FC6, 7FC7: the count, negated, low and high.
- 7FC9: 13h copies with both addresses counting up; 03h counts them down from the addresses
  given (the firmware uses it to open a gap: ICH moves page memory with the source at the
  last byte to move). Writing 7FC9 starts the move.
- A copy that overlaps its source repeats a pattern, and the firmware relies on it: it
  clears memory by doubling a cleared piece and clears a row of page memory by copying one
  three-byte cell along it.
- 7FD6 read gives the last byte moved: the self-test (7:2C91) moves FFh and tests bit 7,
  moves 00h and tests bit 6. *guess* that fits
- The firmware waits for P1.0 before a command. How long a move takes is not known; in the
  emulators it takes no time and P1.0 is always high.

## Display

The gate array builds the picture from four things: a memory of cells, which the firmware
can only write and only through commands; a table in RAM that says which row of cells is on
each line of the screen; fonts in RAM; and a handful of registers. The firmware separately
keeps every page of every session in ordinary RAM ("page memory", see firmware.md) and
writes the part that is on show into the display through the commands.

Where the cells are physically is not known. Nothing the firmware reads or moves shows
them, so they are either in DRAM the CPU cannot reach or the emulators' model of them as a
separate array is hiding a mapping. One hint that they have linear addresses: the copy
command, 9Dh, names its source the way the mover does.

### Cell commands

A value written to 7FC9 with bit 7 set, or bits 2-3, is a command on cells. The mover's
registers take other meanings:

| Register | In a cell command |
|---|---|
| 7FC0 | character code |
| 7FC1 | attribute byte: bits 0-1 choose the font; the upper bits repeat the rendition for ordinary text |
| 7FC2 | for BCh, the 32K page the soft font is in |
| 7FC3 | column. For a double-width line the firmware doubles it |
| 7FC4 | row: a number in units of two scanlines, the same number the line table uses |
| 7FC6 | cells, negated: FFh = 1, B0h = 80, 7Ch = 132 |
| 7FC7 | the height of a row, negated: F0h = 16, F6h = 10, F8h = 8 (table 7:162C); erases also use F3h and F9h |
| 7FCD, 7FCE, 7FCF | rendition, size and colours given to the cells |
| 7FB2 | context, below |

| Command | Does | Status |
|---|---|---|
| 9Ch | writes the character to `count` cells from the column (c:0678-06C4) | *seen*, VT520 |
| 9Eh | erases them. C0 and C1 hold whatever the last move left, so they are not used | *seen* (7:3FE6 erases all rows, 7:4032 part of one) |
| BCh | writes a character of a soft font; see "Soft fonts" | *seen* |
| 9Dh | copies cells. The source is in C0-C2 packed as the mover's is, 256 cells to a row: column = C0 & 7Fh with C1 bit 0 as its bit 7, row = C1 >> 1 with C2 bit 0 as its bit 7. The destination is column C3, row C4 | *seen*: Set-Up's Show character sets draws the first row of its table and copies it to the other fifteen (7:91D5 calling 7:1484, with C0-C2 = 05 80 00, C3 = 05, C4 = 48h-B8h, C6 = BAh). VT520: the table has its rules on every row |
| 8Dh | the same routine with 8Dh (7:1488), chosen when 27h.4 is set (7:14EA) | *guess*: the copy counting down, as 03h is to 13h. Never seen to run |
| 9Fh, 1Ch, 1Eh, 8Ch, 8Eh | in the firmware | never seen to run |

That 9Dh carries the rendition and colours with the character is *inferred*: the one use
seen has plain cells. Column bit 7 from C1 bit 0 follows from the packing and was not seen
used.

A double-size character is two cells written with a count of two: the left half, then the
right. *seen*

7FB2, written before commands: bits 1-2 are the number of the session being drawn (session
4 as 0); bit 0 is set for the second window (29h.1); bit 3 for 132 columns; the high bits
follow the height of a row, E0h, 90h, 70h for 16, 10, 8 scanlines (table 7:1632). *seen*.
There is nevertheless one display memory, repainted when the session changes (see
[tdsmp.md](tdsmp.md)), and the emulators ignore 7FB2. What the gate array does with it is
not known.

### What a cell holds

| From | Bits | Meaning | Status |
|---|---|---|---|
| 7FC0 | 8 | character: its place in the font | *seen* |
| 7FC1 | bits 0-1 | font 0, 1 or 2 | *seen*: the character sets come out as the manual shows them |
| 7FC1 | bits 4-7 | for BCh, the 2K block of the soft font | *seen* |
| 7FCD | 08h | invisible | *seen*; VT520 shows nothing for SGR 8 |
| 7FCD | 10h | underline | *seen*, VT520; the scanline is below |
| 7FCD | 20h | reverse | *seen*, VT520 |
| 7FCD | 40h | blink | *seen*, VT520 |
| 7FCD | 80h | dim | *seen*, VT520 (Set-Up's unavailable items) |
| 7FCD | 03h | set with BCh | *seen*; meaning unknown |
| 7FCE | 01h, 02h, 04h | double height, double width, bottom half | *seen*, VT520 |
| 7FCF | high, low nibble | foreground and background, 0-15 | *seen* |

The underline, from a photograph of the VT520: with 16 scanlines to a row it is clear of
the letters, a scanline or so below the one they stand on (the emulators use scanline 14;
the letters stand on 12). A double-height character has it once, about two scanlines
thick, under its bottom half, so the hardware doubles it with the shape. With 10 and 8
scanlines to a row it is close under the letters and the photograph does not show which
scanline; the emulators use the last but one.

7FCD is what is displayed. 7FC1's upper bits carry the same for ordinary text but not for
the status line or menu highlights, and a cell written reversed while the whole screen is
reversed has bit 5 of 7FC1 clear, which is not understood. Bold is not a bit: the firmware
writes foreground colours 8-15 for it. There is no cursor in the hardware: the firmware
writes the cell under the cursor again, reversed or underlined, and times the blink itself.

### The line table

Low RAM at CPU 7E00, or 7E80 when bit 1 of 7FB1 is set, has a byte for each line of the
screen from the top: the row of cells shown there. A second byte 40h further on is the
line's attributes. The firmware builds the table it is not showing and flips the bit at a
vertical interrupt (3:66E1, c:0510). *seen*. Scrolling, and inserting and deleting lines,
only rotate entries.

Row numbers are in units of two scanlines: with 16 scanlines to a row the entries step by 8,
with 10 by 5, with 8 by 4. *seen*

| Attribute bit | Meaning | Status |
|---|---|---|
| 3 (08h) | lines of the frame at the left and right of the row | *inferred*, VT520 |
| 4 (10h) | a line along the bottom of the row | *inferred*, VT520 |
| 5 (20h) | a line along the top | *inferred*, VT520 |
| 6 (40h) | the last line of the table | *seen* that the firmware sets it there; that the hardware stops at it is *inferred* |
| 7 (80h) | the line belongs to the second window | *seen* 3:6C71; what the hardware does with it is not known |

The frame bits were worked out from a photograph of the VT520 showing four sessions, set
against the table the firmware had built: 38h on the title bar, 08h on text lines, 18h on
the status line. The frame is also why the screen is 802 dots wide: 80 columns of ten and
one dot each side. Which scanline the top and bottom lines are on was not measured; the
emulators use the first and the last of the row.

The firmware's tables fill the screen exactly: 30 lines of 16 scanlines, 48 of 10 or 60 of
8. *seen*

### Display registers

**7FB8, mode.** Bits 0-3: scanlines to a row, less one (0Fh, 09h, 07h). Bit 4: 132 columns
of six dots instead of 80 of ten. Bit 6: the whole screen reversed; DECSCNM and Set-Up's
light background set it and no cell or palette entry changes. Bit 5: set while Set-Up is
showing, meaning unknown. *seen*; the VT520 agrees on bits 0-4 and 6.

**7FB9, frame colour.** 07h normally. 00h with Framed windows turned off in Set-Up (the
line attributes keep their frame bits, and the VT520's outline goes), and 00h while the
screen is reversed. *seen*. *inferred*: it is the colour of the frame lines. The value is a
nibble of XDATA 7011h (0:C2C4); the reset value, 31h, has a high nibble too, which is not
understood.

**7FBA.** 02h or 03h. Unknown. It is not a choice of palette group: drawing text from
entries 20h up when it is 02h gave grey text.

**7FBC-7FBE** are the same three for the second window, when two sessions share the screen
(0:10C4 picks the set). The firmware was never run that way, so nothing is known of how
the hardware divides the screen: by line attribute bit 7, probably.

**7FB1, display control.** Bit 7 is always set. Bit 1 chooses the line table. Bit 3 is
changed by the firmware once a second, with or without frames (*seen* by logging the
writes): *guess*, the phase
of blinking, which is a second each way on the VT520. Bits 2 and 5 are set when the CRT
saver has blanked the screen (AEh after half an hour idle, with the whole palette loaded
black as well): *seen*, meaning unknown.

**7FB5** follows the height of a row and nothing else: the firmware writes one less than
the number at XDATA 720A, which is 13, 7 or 5 for rows of 16, 10 or 8 scanlines (3:69C6).
*seen*. It is not a count of lines: it stays the same with 24 or 25 lines to the page,
with and without a status line, and in 132 columns.

### Fonts

The gate array reads character shapes from RAM at linear 10000h-1FFFF, where the firmware
unpacks them from ROM (6:1600). There are three fonts of 256 characters; the low two bits
of a cell's attribute byte choose one. For font f, character c and scanline r (0-15):

    record = 10000h + ((c >> 3) & 3) * 4000h + (c & 7) * 800h + r * 80h
    column = (c >> 5) + (f == 0 ? 0 : 8 + f * 8)

The byte at `record + column` is the left eight dots, bit 0 leftmost. The other two dots
are bits 0-1 of a nibble at `record + 50h + column / 2`, the low nibble for an even column.
*seen*, and confirmed by drawing them (`re/scripts/chargen2png.py`, pictures in `img/`).
A record has room for 80 columns; columns 0-7, 16-23 and 24-31 are the three fonts, 32-47
repeat 16-31 and 8-15 are empty.

The firmware loads this RAM again when the size of a cell changes: shapes of 10 by 16, 10
by 10 and 10 by 8 for 24, 36 and 48 lines, and six dots wide for 132 columns, at the same
addresses. *seen*. In those three sizes capital letters end on scanline 12, 8 and 6, and
the underscore is on that same scanline. What is in the fonts is in
[charsets.md](charsets.md).

### Soft fonts

A character a program has loaded (DECDLD) is not looked up by code. *seen* by loading a set
and displaying it:

- The firmware keeps the shapes in the same form as the font RAM, 80h bytes a scanline,
  48 characters to a 2K block: with sixteen pages in group 0, characters 0-47 at linear
  30000h and 48-95 at 30800h.
- The set has a second form for 132 columns in the same blocks, in the bytes the first
  leaves free: characters 0-31 of a block at 30h-4Fh of each record and 32-47 at 68h-77h.
  Which form is shown follows the width of the screen.
- It writes such a character with command BCh: C0 = its number in the block, C1 = block
  << 4, C2 = the page (06h), and 7FCD with 03h in its low bits. The shape is at
  (C2 << 15) + (C1 >> 4) * 800h + scanline * 80h + C0, and the two extra dots as for the
  built-in fonts.
- The display reads the shape every frame: loading a character that is on the screen
  changes it there at once. The whole ten dots of the cell are the shape's, so two soft
  characters join with no gap.

### Smooth scroll: 7FCA, 7FCB, 7FCC

*seen* by logging the registers while lines scroll with DECSCLM set:

- For each line the firmware first shows the line table as it will be after the scroll,
  with 7FCA = 6Fh and 7FCB = 7FCC = 3Fh.
- A frame later it adds the line that is coming to the end of the scrolling region in that
  table, so the region has one line more than there is room for, and writes 7FCC = the
  index in the table of the region's first line, 7FCB = that of its last (the added one),
  7FCA = 21h.
- At each vertical interrupt after that it writes 7FCA = 03h, 05h ... 0Dh, and at the
  eighth starts on the next line. The scroll speed (DECSSCLS) only changes how many frames
  the firmware takes over a line: four at speed 5, one at 9. No other register is involved.

*inferred*: bits 0-4 of 7FCA are a number of scanlines. The lines from 7FCC to 7FCB are
drawn starting that far down the first of them, in the room of one line fewer, so that the
last comes into view from the bottom; lines after the region do not move. 3Fh in 7FCB and
7FCC is no region. Bits 5 and 6 of 7FCA (6Fh, 21h) are not understood. `xvt525` draws it
this way; the VT520 was not filmed scrolling.

### Palette

The Bt481 has 256 entries of three six-bit values. The firmware loads 128 of them (7:347D-
351A), each gun a four-bit value shifted left twice, so 4096 colours as the manual says.

| Entries | Contents | Used for |
|---|---|---|
| 00-0F | the sixteen colours of the session (DECCTR rewrites them, DECRQTSR reports them). With the factory colours 07 is 1C/1C/1C of 3Fh and 0F is 3C/3C/3C | text: a cell's colour nibbles are the index. *seen*, *inferred* |
| 10-1F | the same at about two thirds (17 = 10/10/10, 1F = 28/28/28), but black is 0C/0C/0C | cells with the dim bit: index 10h + colour. *inferred*; the VT520 dims the same menu items |
| 20-2F | white, but 20 = 20/20/20 and 2A = 2A/2A/2A | unknown |
| 30-3F | white | unknown |
| 40-7F | loaded by the same routines with 40h added to the index, from the table at XDATA 7600. All white with one session on the screen | unknown. *guess*: the second window's |

The dump is of the factory settings with one session showing. So a pixel is at least a
five-bit index and probably seven. What chooses entries from 20h up is not known. Blinking
is one candidate: on the VT520 a blinking cell alternates between normal and slightly
dimmer, a second each. The emulators use 10-1F for the dimmer phase, which is a *guess*.

The firmware saves and restores the 128 entries around the self-test (3:2290, 3:22F9), and
loads them all black for the CRT saver.

## Serial ports

Three identical UARTs in the gate array. *seen*, and modelled except where said.

| Register | Comm1 | Comm2 | Comm3 | What it is |
|---|---|---|---|---|
| mode | 7FEB | 7F90 | 7FE0 | 21h or 01h in use. Bit 0 = 8 data bits; bits 2-4 parity (*guess*) |
| speed | 7FEC | 7F91 | 7FE1 | high nibble receive, low transmit: 0-A = 300, 600, 1200, 2400, 4800, 9600, 19200, 38400, 57600, 76800, 115200 (from the delay table 7:23A1) |
| command | 7FED | 7F92 | 7FE2 | C0h twice = reset; 03h = run; 00h |
| transmit data | 7FEE | 7F93 | 7FE3 | |
| control | 7FEF | 7F94 | 7FE4 | bit 7 = internal loopback (FBh in the self-test, 7Bh or 7Ah otherwise); bit 0 enables the transmitter in loopback only; bits 1-2 modem outputs (*guess*) |
| interrupt | 7FF0 | 7F95 | 7FE5 | write: enables, low nibble. Read: bits 1 and 2 = receive ring level events, bit 3 = transmitter empty. Any enabled event raises INT1 |
| threshold | 7FF1 | 7F96 | 7FE6 | 04h or 08h at start; the INT1 handler writes 38h, 30h, 04h, 00h |
| ring base | 7FF2 | 7F98 | 7FE7 | high byte of the receive ring's offset in low RAM: 28h, 40h, 58h |
| ring mask | 7FF3 | 7F99 | 7FE8 | FCh: a ring of 400h bytes |
| modem out | 7FF4 | 7F9A | 7FE9 | written from IRAM 6Fh (07h, 03h, 00h seen); read bits 0-1 gate transmission |
| status | 7FF5 | 7F9B | 7FEA | bit 6 = ring not empty; bit 7 = a character has arrived (acknowledged by writing 80h); bit 4, see below (acknowledged with 10h). Write 08h = one byte taken from the ring; 06h after level interrupts |
| modem change | 7FDB | 7F9C | 7FDA | bits 6-7; C0h written to clear |
| extra | 7FD9 | 7F97 | 7FD8 | 02h, 01h |

The gate array stores received bytes itself, in a ring in low RAM that the firmware names
by base and mask. The first byte after a reset goes to base + 1 (the self-test starts its
read pointer there). The firmware takes bytes out by reading RAM and writing 08h to the
status register for each (0:2ABC). *seen*

Not understood, or not modelled:

- Status bit 4 is polled from the timer interrupt (c:05CE), and makes the firmware send
  XOFF. Probably "ring above its high level". Not modelled.
- The interrupt register's bits 1-2 with the threshold and "extra" registers. The MAME
  driver raises bit 1 when the ring holds threshold x 16 bytes and bit 2 when it drains to
  extra x 16; the units are guesses, though the firmware does send XOFF and XON around long
  bursts that way.
- The modem lines: which bits are which signal. The self-test at 7:21A6 tests them and
  probably wants a loopback plug (table 7:2216).
- Parity and stop bits in the mode register beyond what the default settings write.

The self-test sends a byte at each speed in loopback and expects it back (7:222D).

## Parallel port

7FA8-7FAF. *seen* in the printing routine at 0:2E8C: it reads 7FAE and gives up for now if
bit 1 is set (busy), otherwise writes the next byte to 7FAF and then 09h and 08h to 7FAD (a
strobe on bit 0). At start-up (7:37BD) 7FAD = 08h, 7FA9 = FFh, 7FA8 = 75h; the firmware also
writes 0Ch to 7FAD and 01h to 7FAA, and the self-test reads 7FAA and 7FAC and writes 7FAB
(7:1891-1ACD), which is likely the test for the "parallel test module" the firmware has an
error message for. Not read further and not modelled: the emulators' 7FAE reads 00h, which
the firmware takes as a printer that is ready.

## Keyboard port

A PS/2 port. *seen* (7:247D-25F0 and the interrupt handler c:0100):

| Register | | |
|---|---|---|
| 7FFB read | status | bit 1 = byte received; bits 2-3 = receive error; bit 4 = vertical interrupt; bit 5 = the clock line; bit 6 = byte sent |
| 7FFB write | acknowledge | 02h after taking a byte, 0Eh to clear an error, 10h for the vertical interrupt |
| 7FFA read | | the byte received |
| 7FF8 write | | the byte to send (the firmware also puts FEh, resend, here after an error) |
| 7FF9 write | | 00h then 40h after a byte is put in 7FF8, then bit 6 of the status is polled, up to eleven times (c:02FF). *guess*: 40h starts or releases the transmission |

At power on the firmware waits for the keyboard's AAh by counting ten clock pulses on
status bit 5. What it says to the keyboard is in firmware.md.

## EEPROM

An Atmel 24C164 on P1.1 (SCL) and P1.2 (SDA), driven bit by bit (0:3423-34CD). The device
select byte is A0h + (block << 1) (0:345E), i.e. the chip is strapped A2-A0 = 010. *seen*.
A 24C16 model answers the same addresses.

## Sound

7FB3. *seen* by logging writes: a bell writes 7FB4 = 1Dh, 7FB3 = F0h and, 120 ms later,
70h. A key click (when turned on) writes B0h and 19 ms later 30h. So bit 7 is the sound on,
and bit 6 tells the bell from the click (volume, probably). The low bits and 7FB4 (pitch?)
are not understood, and what the sound is was not measured.

## What is not known

Gathered from the sections above, most important for an emulator first.

- Where display cells are stored, and what 7FB2 selects.
- Which scanline the underline is on in rows of 10 and 8 scanlines, and those of the
  frame's top and bottom lines.
- What blinking looks like exactly (which palette entries), and whether 7FB1 bit 3 is its
  phase.
- What chooses palette entries 20h-7Fh.
- Two windows on the screen: 7FBC-7FBE, line attribute bit 7, 7FB2 bit 0.
- 7FB5, 7FBA, 7FB8 bit 5, 7FCA bits 5-6, 7FCD bits 0-1, 7FB1 bits 2 and 5, 7FB0 bits 6-7.
- 7FD0, 7FD2, 7FD7, 7FF6 and the RAMDAC's registers 4-7 (A6 = E0h is its command register).
- The source of the T0 pulses, and where in the frame the vertical interrupt comes.
- How long the mover and the cell commands take (P1.0).
- The real board's RAM: the layout is a guess, and the firmware has not been run through
  its paces in it.
- The serial ports' flow control levels, modem lines, parity bits.
- The parallel port beyond data, strobe and busy.
- Sound: pitch and volume.
- What an LK411 answers to the keyboard commands (see firmware.md).
- With frames off the VT520's text moves up a little and may be slightly larger; the
  emulated registers show no difference but the frame colour. Whether a VT525 does the same
  is not known (the VT520 has an Overscan setting the VT525 may lack).

## How these were found

- Disassembly: `re/scripts/dis51.py ROM BANK START [COUNT]`.
- A scan of the ROM for register accesses: `MOV DPTR,#7Fxx` followed by `MOVX`, and
  `MOV R0,#xx` with `MOVX @R0` (which also matches where P2 is not 7Fh, so those hits were
  read by hand).
- Counting, in a throwaway build of the `xvt525` core, each register's reads and writes and
  the values written, over these runs with the factory settings: start-up; the eighteen
  screens of `tools/vtshow.sh`, then a bell, smooth scroll, print screen, printer controller
  mode, DECSCNM, DECCOLM, the status displays, Set-Up entered and walked through, and a
  key held; lines to the screen and page changed; and 2000 s left alone. Registers the
  firmware only touches in other circumstances (two windows, errors, a printer that is
  busy, modem control) will have values not listed.
- For the firmware's own data: change one setting, dump memory before and after, compare.
- For the display: photographs of the owner's VT520 showing `tools/vtshow.sh` a screen at a
  time, against the emulator's picture of the same step (`regress/show.sh`); both scripts
  are in `xvt525`. The results are in firmware.md.
