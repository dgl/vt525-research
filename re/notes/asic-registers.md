# VT525 firmware and gate-array notes (V2.1 ROM)

Working notes. Addresses are `bank:addr` for code, XDATA addresses for I/O. Status of each
claim: **seen** (read directly in disassembly), **guess** (inferred, needs a trace).

## Code layout

- 8 banks x 64K. Bank = P1.6:P1.5:P1.4. Reset runs bank 7 (P1 = FFh). *seen*
- Reset vectors: banks 0-3 -> 0980, bank 4 -> 0F08, 5 -> 125C, 6 -> 145C, 7 -> 2947. *seen*
- 0030-0983 is byte-identical in all banks: interrupt handlers and bank-call glue. *seen*
- 0030: signature `AA 55 25 32 "DEC520"`. Code at 7:004E compares ROM 0030.. (MOVC) against
  XDATA 0030.. (MOVX), 10 bytes: looks like the ROM-cartridge presence check. *guess*
- 7:0075: ROM checksum. For each bank n (1-8, selected via P1.4-6) the byte sum of 0000-FFFF
  plus n must be 0 mod 256. Error counter in IRAM 77h. *seen*
- 7:4204: delay loop, A = count of ~100-unit delays. *seen*

## I/O page 7Fxx

All gate-array access is XDATA 7F00-7FFF, either `MOV DPTR,#7Fxx` or `P2=7Fh` + `MOVX @R0`.

The gate array registers are 7F80-7FFF. **7F00-7F7F is ordinary RAM**: the firmware keeps a
shadow copy of each write-only register 80h below it (which is why almost every write is
doubled). The vertical-interrupt handler (0:017C-024A) copies selected shadows into the real
registers, gated by request bits in IRAM 6Eh: bit 0: B1, B5; bit 1: B8-BA; bit 2: BC-BE;
bit 3: CA-CC; bit 4: D0, D2, A4-A7. Main code sets 6Eh bits then spins on `MOV A,6Eh; JNZ`
until the interrupt has applied them. *seen*

Confirmed by running the firmware in `re/scripts/vt525.py` (self-test passes with this model):

| Addr | Dir | Function | Evidence |
|---|---|---|---|
| 7FB6 (+7F36) | W | RAM page for XDATA 8000-FFFF. Bit 7 = map cartridge ROM into data space instead. Values seen 00-34h in test; 11h or 05h normal (chosen by flag 22h.7) | 7:2D4E, 7:08B3, 7:0042 |
| 7FA0-7FA7 (+7F20-27) | R/W | Bt481 RAMDAC, RS0-2 = A0-A2: write address, palette data (6-bit, 3 per entry), pixel mask, read address | 7:31C1, 7:32FF |
| 7FFB | R | PS/2 keyboard status: bit 1 = byte received, bits 2-3 = receive error, bit 5 = clock line, bit 6 = transmit done | 7:253A-25F0, ISR 7:010C |
| 7FFB | W | 0Eh clears keyboard status | same |
| 7FFA | R | keyboard received byte | 7:259D |
| 7FF8 (+7F78) | W | keyboard byte to send | 7:25A5 |
| 7F9B, 7FEA, 7FF5 | R | polled together from shared code 05D2/05F1/0610 in the main loop: *guess* status of Comm1-3 | trace |
| 7F12, 7F62, 7F6D, 7F9A, 7F9C, 7FDA, 7FDB, 7FE9, 7FF4 | R | read once per pass from 3:2A7F-2D2D: not yet identified | trace |
| 7FD6 | R/W | tested with bits 6/7 after filling 8000-81FF and 7E00-7EFF (7:2C91): *guess* video/row-buffer compare status | 7:2C91 |

Boot (7:2947): writes A0h/E0h to 7FB0, clears 7FF6, 7FD7, then loads a table at 7:2B96 of 33
(reg, ?, value) triples into page 7F (regs A2-F6).

## Keyboard start-up dialogue (7:247D)

Waits for the power-on AAh by counting 10 clock pulses on status bit 5, else sends FFh
(expects FA, AA). Then F2h (expects FA, AB, id). Then AFh: a reply of FEh (resend, what a PC
keyboard gives to an unknown command) sets flag 22h.2. *guess*: an LK411 answers AFh
differently, and 22h.2 is "PC-layout keyboard". The self-test then chases the LEDs with EDh.

## RAM (7:2BFA)

- 0000-7EFF: fixed RAM. 7E00-7EFF is cleared separately (7:2C86). 7F00-7FFF: gate array.
- 8000-FFFF: 32K window, page = register 7FB6.
- Sizing test probes four groups of page values (00-04, 10-14, 20-24, 30-34), storing a
  result pair per group in IRAM E0-E7: `00 00` absent, `0F 00` four pages, `FF FF` eight
  pages (page n+4 does not alias page n). Group 0 must exist. Result flags in 27h and 22h.7.
- The model currently gives every group 8 distinct pages (2 MB), which the firmware accepts.
  The real board has 3 x 256Kx4 DRAM, so the true layout is smaller and still **unknown**;
  which groups exist decides the 11h/05h default mapping.

## Block mover (7:2899, 7:28DD)

Modelled; the firmware's RAM clear and row clears work through it.

- 7FC0-7FC2: source linear address (C0 = bits 0-6, C1 = bits 7-14, C2 = bits 15+)
- 7FC3-7FC5: destination, same packing
- 7FC6-7FC7: negated byte count, low/high
- 7FC9: command 13h or 03h (03h when flag 27h.4 is set; difference unknown); starts the move
- Copy is ascending, so an overlapping move replicates a pattern: the firmware clears RAM by
  doubling a cleared block, and clears a screen row by replicating one 3-byte cell.
- 7FD6 read: taken to be the last byte moved (self-test 7:2C91 checks bit 7 after moving FFh
  and bit 6 after moving 00h). *guess that fits*
- P1.0 is polled (`JNB P1.0,$`) before C9 and before some B2 writes: a ready/safe-to-write
  line. Tied high in the models.

## Interrupts

- INT0 (0003 -> 0100): status 7FFB. Bit 1 keyboard byte, bit 4 vertical interrupt. Bits are
  cleared by writing 1s (02h, 0Eh, 10h seen). *seen*
- T0 (000B -> 0534): timer tick; polls 7FF5, 7F9B, 7FEA bit 4 (one per comm port).
- INT1 (0013 -> 13E4, bank-specific code): not examined; *guess* UART service.

## Memory map

Linear RAM addresses are what the block mover and page register use.

- CPU 8000-FFFF = linear (page register 7FB6) << 15. Post-boot pages seen: 02, 03 (character
  generator), 05 (default), 0C, 0D (screen rows).
- CPU 0000-7F7F is modelled as linear 20000-27F7F. Evidence: the power-up clear skips exactly
  20000-27FFF, and default page 05h makes 20000-2FFFF one flat 64K. *inferred*
- 7E00-7EFF: a table `00 08 10 ... D8 FF FF` (28 entries, step 8) appears at 7E00. *guess*:
  the display line table read by the gate array. Not decoded.
- Screen rows: 3 bytes per cell (blank cell = `00 00 70`), 132 cells = 18Ch bytes per row,
  rows seen around linear 066000-069000.
- 7FB8-7FBB and 7FBC-7FBF are two parallel register groups, selected by which of the two
  on-screen windows a session occupies (routine 0:10C4). B8/BC hold mode bits, B9/BD colour
  nibbles from 7011h, BB/BF a per-session value from tables at 08AB/08AF. Not decoded.

## Character generator

Decoded and confirmed by rendering (`re/scripts/chargen2png.py`, images in `re/notes/img/`).
The firmware decompresses its fonts from ROM into linear 10000-1FFFF (loader at 6:1600).

For font number f, character code c, scanline r (0-15):

    addr = 10000h + ((c >> 3) & 3) * 4000h + (c & 7) * 800h + r * 80h + col
    col  = f * 8 + (c >> 5)

`mem[addr]` is the left 8 pixels (bit 0 leftmost); pixels 9-10 are bits 0-1 of a nibble at
`addr - col + 50h + col/2` (low nibble for even col). So each 128-byte scanline record holds
80 glyph columns: room for 10 fonts of 256 characters. Font 0 is ISO Latin-1 with DEC
control pictures. Only font 0 is displayed as far as seen; the firmware reloads this RAM when
the cell size changes (see "Display, additions").

## MAME status

`re/mame-vt525.patch` (against mamedev/mame 701cae98) adds a `vt525` machine. In MAME the
firmware passes the same self-test steps and shows the same keyboard dialogue as the Python
model (FF, F2, AF, then LED writes 01, 04, 05). It then loads its fonts and clears the screen
rows. Block mover, vertical interrupt and INT0 are in. (Later: display, EEPROM, serial ports
and keyboard work; see the last section.)

## Boot progress in the model

Self-test step counter (IRAM 77h) reaches 30h, interrupts are enabled (IE=87h: INT0, T0,
INT1) and the firmware runs its main loop in banks 0, 1 and 3. No video yet.

## Other XDATA regions (by count of `MOV DPTR,#` + MOVX sites)

7Fxx 2410, 91xx 1400, 00xx 824, 74xx 772, 0Dxx 710, 0Exx 661, 90xx 616, 73xx 377, 08xx 341,
70xx 267. Everything outside 7Fxx is RAM (fixed below 7F00, paged from 8000; see RAM above).

## IRAM

58h/59h: status flag bytes (59h bit 1 set on one boot path). 74h: set to 10h at reset, used
as DPL with DPH=02h. 77h: self-test step counter.

## Findings of 2026-12-15 (supersede earlier sections where they differ)

### RAM reads are pipelined
A RAM read returns the byte fetched by the *previous* RAM read and starts the fetch for its own
address. Evidence: every RAM read in the firmware is `MOVX A,@DPTR / NOP / MOVX A,@DPTR`; the
stack restore loop at 2:D1BD reads address n+1 to get the byte at n; without this the firmware
restarts itself after ~10 s (2:D1AD pushes a garbage return frame). I/O registers (7F80-7FFF)
are read directly (single MOVX). Modelled as one latch shared by low RAM and paged RAM.

### Low RAM
CPU 0000-7F7F = linear 20000-27F7F is confirmed: the block mover clears CPU 0100-7EFF with
destinations 020100-027E00 and fills the line table with 027E00 -> 027E01.
Bit 7 of the page register (cartridge) also removes low RAM in the model (reads FF).

### EEPROM
I2C bit-bang at 0:3423-34CD. P1.1 = SCL, P1.2 = SDA. Device select byte is A0h | page<<1
(0:345E), i.e. a 24C164 strapped A2-A0 = 010; MAME's 24C16 answers the same addresses.
A blank (FFh) EEPROM is initialised silently; "NVR Error - 1" appears when the device does
not answer.

### Display: cell engine commands (7FC9, bit 7 or bits 2-3 set)
Besides the plain copies (13h/03h) the mover register takes "cell" commands. They address
display memory by context, row and column, not by linear address:

- 7FB2 bits 1-2 = number of the session being worked on (& 3: session 4 -> 0). It does not
  select a separate display memory: there is one, repainted on a session switch (see
  `tdsmp.md`, Display). Bit 3 from 2Fh.0
  (set for 132-column erase); bit 0 set when the session is the second window (29h.1);
  high bits from table 7:1632 [E0 90 70] indexed by XDATA 08D5.
- 7FC4 = row id (multiples of 8, 00-F0); 7FC3 = column (doubled for double-width lines).
- 7FC6 = negated cell count (FF = 1, FE = 2, 7C = 132, B0 = 80).
- 7FC7 = F0/F6/F8 by display mode (table 7:162C). Meaning unknown.
- 7FC0 = character, 7FC1 = attribute byte, 7FCD = second attribute byte, 7FCF = colours
  (70h = foreground 7, background 0).
- 9Ch = write character (shared routine 0678-06C4). 9Eh = erase (7:3FE6 erases all 31 rows,
  7:4032 erases part of a row). C0/C1 are stale mover source bytes during 9Eh so erase must
  not use them.
- 9Dh = copy cells (*seen* 2026-12-17). Set-Up's Actions > Show character sets draws the
  first row of its table with 9Ch and copies it to the other fifteen (7:91D5, calling
  7:1484): C0-C2 = 05 80 00, C3 = 05, C4 = 48h..B8h, C6 = BAh (70 cells), CE cleared first.
  The source is a linear address packed as the block mover's is, 256 cells to a row: the
  caller reads the first row's id (40h) from the line table and shifts it left one bit into
  C1, with the carry into C2, and puts the column in C0. The destination is column and row
  as for 9Ch. Without it the table had its column rules on the first row only, which is how
  it was found (the owner compared the VT520). That each cell's rendition and colours are
  copied too is *inferred* (it is a copy of display memory; the source row had rendition 00
  throughout, so this run does not show it). Column bit 7 from C1 bit 0 is *inferred* from
  the packing and not seen used.
- 8Dh: the same entry with R5 = 8Dh (7:1488), and 7:14EA picks 8Dh when 27h.4 is set.
  *Guess*: the copy counting addresses down, as 03h is to 13h. Not seen executing.
- Not yet seen executing: 9Fh, 1Ch/1Eh, 8Ch/8Eh.

The firmware also keeps every page in "page memory" with direct CPU writes (3:799D): 3 bytes
per cell (attribute, character, colours), 18Ch bytes per row, at 64K segment 05h for the
power-up screen. BB/BF (03/06/09/0C by session, 05/08/0B) look like 64K segment numbers.
Where the gate array keeps display cells physically is unknown; MAME uses a private array.

### Display: line table
Low RAM 7E00 (or 7E80 when 7FB1 bit 1 is set) holds one row id per screen line, FFh ends the
list. 7E40/7EC0 hold one attribute byte per line (seen: 00, 08, 18, 38, 40; bit meanings not
decoded). Shared code 040A-04E6 edits these tables.

Line attribute bits, from a photo of a real VT520 with four sessions (2026-12-16) set against
the table the firmware builds (header row 00, bar row 38, text rows 08, status row 18):
bit 3 = frame lines at the left and right of the row, bit 4 = line along its bottom, bit 5 =
line along its top. *inferred*; MAME draws them so. The frame explains the 802 pixel width:
80 columns of 10 plus one pixel each side.

Framed windows (Set-Up, Display), 2026-12-17. On the real VT520 turning it off takes away
the outline as well as the icons and the title bar (owner). *seen* in `vtrun`, registers and
line table with it on and after turning it off: the line attributes stay 38h, 08h, 18h; the
icon and title rows are still there but blank; 7FB1 goes from 8Ah to 82h and 7FB9 from 07h
to 00h. No palette entry changes. *inferred*: 7FB9 is the colour of the frame (07h is what
was guessed before), and with frames off it is entry 0, the background. The core draws the
frame in the entry 7FB9 names. The MAME driver still draws it always, in entry 7.

Bit 3 of 7FB1 is not the frame: the two dumps only caught it in different states. *seen* by
logging writes: the firmware changes it once a second (0:0196), 8Ah, 82h, 8Ah ..., frames on
or off. A first version of the core took it for "frame shown" and the frame flashed (owner).
*guess*: it is the phase of blinking, which was measured on the VT520 as a second each way;
the core still times blinking itself.
With frames off the emulated VT525 keeps the two blank rows at the top. On the VT520 the
owner sees the text move up slightly, with the same number of lines and perhaps a little
larger; the VT520 also greys out its Overscan setting while Framed windows is on, which the
VT525 (sold without a monitor) may not have at all. So the real layout with frames off is
not known for a VT525, and the blank rows are left as the firmware has them.

Blink (cell rendition bit 6): SGR 5 sets it, and so does the icon of a hidden session that
has new output. On the real VT520 that icon "greys slightly" (owner), it does not vanish.
MAME now alternates such cells between the normal and the dim palette entries (10-1F); which
entries the hardware uses is a guess. Rate from 30 fps video of the real VT520 (2026-12-16):
1 s normal, 1 s dim (30 frames each); MAME uses 72 frames each.
Cursor on the same terminal: 20 frames on, 10 off (0.67 s / 0.33 s). The emulated firmware
toggles its cursor 0.66 s / 0.34 s apart (writes at 3:06C4), so the corrected T0 rate checks
out against hardware. Entries 20-2F are not it: 27 is brighter
than 07 in a dump.

### Palette
Routines at 7:347D-351A load 16 entries at RAMDAC index 00/40 (per-session table), 10/50,
20/60, 30/70 (from XDATA 7600). Each entry is 3 bytes of 4-bit values shifted left twice
(4 bits per gun, written to a 6-bit DAC). So the pixel index is 7 bits: bit 6, a 2-bit
group and a 4-bit colour. 7FBA/7FBE low 2 bits are used as the group in MAME (guess: BA = 02
while group 2 is the only one giving visible text). 3:2290 saves and 3:22F9 restores 128
entries around the self-test.

### Serial ports
Three identical ports in the gate array. Register (Comm1, Comm2, Comm3):

| reg | C1 | C2 | C3 | function |
|---|---|---|---|---|
| mode | 7FEB | 7F90 | 7FE0 | 21h/01h normal. Bit 0 = 8 data bits; bits 2-4 parity (guess) |
| speed | 7FEC | 7F91 | 7FE1 | high nibble rx, low nibble tx: 0-A = 300, 600, 1200, 2400, 4800, 9600, 19200, 38400, 57600, 76800, 115200 (from the delay table 7:23A1) |
| command | 7FED | 7F92 | 7FE2 | 00, C0 C0 = reset; 03 = run |
| tx data | 7FEE | 7F93 | 7FE3 | |
| control | 7FEF | 7F94 | 7FE4 | bit 7 = internal loopback (FBh in self-test, 7Bh normal); bit 0 = transmit enable; bits 1-2 modem outputs? |
| int | 7FF0 | 7F95 | 7FE5 | write: enables (low nibble). read: bit 1/2 = receive ring level events, bit 3 = transmitter empty. INT1 |
| threshold | 7FF1 | 7F96 | 7FE6 | 04/08 at init; 38h/30h/04h/00h written by the INT1 handler |
| ring base | 7FF2 | 7F98 | 7FE7 | high byte of the receive ring in low RAM: 28h, 40h, 58h |
| ring mask | 7FF3 | 7F99 | 7FE8 | FCh = 400h-byte ring |
| modem out | 7FF4 | 7F9A | 7FE9 | written from 6Fh; read bits 0-1 gate transmission |
| status | 7FF5 | 7F9B | 7FEA | bit 6 = ring not empty; write 08h = one byte consumed. bit 4 (polled in T0 ISR, ack 10h) and bit 7 (ack 80h) unknown; 06h written after level interrupts |
| modem change | 7FDB | 7F9C | 7FDA | bits 6-7; C0h written to clear |
| extra | 7FD9 | 7F97 | 7FD8 | 02/01 |

Received bytes are stored by the gate array in the ring: the first byte after reset goes to
base+1 (self-test sets its read pointer 5Bh:5Ah to base:01). Consumer: 0:2ABC. Transmit
interrupt handler: 5:1BFB (queue at 2E00, XON/XOFF from 0Dh bits 7/6). INT1 handler: 5:1A6C.
Thunks: 13F4/13FC/1404 -> 5:1DD0/1DF5/1E16.
Self-test: 7:222D sends one byte at each speed in loopback and expects it back; 7:21A6 is a
modem-line test that probably needs an external loopback plug (table 7:2216).
Flow-control thresholds (int bits 1-2, status bit 4) are not modelled.

### Boot result in MAME
With EEPROM and serial ports the screen shows "Selftest OK" (double-width line) and the
firmware idles in its main loop at 0:2190.

## Findings of 2026-12-15, part 2 (supersede the sections above where they differ)

### Session and port data windows (7FBB, 7FBF)
The low RAM is not all fixed. CPU 0000-0FFF shows the two 2K pages selected by 7FBB and CPU
1000-17FF the 2K page selected by 7FBF: linear = 20000h + offset + (reg << 11). Evidence:
tables at 08A7 (18h, 30h, 48h, 60h = high byte of the session structures 1800/3000/4800/6000)
and 08AB/08AF are written to 7FBB (03/06/09/0C = 1800h >> 11 ...) and 7FBF (05/08/0B = port
blocks 2C00/4400/5C00 minus 1000h >> 11) by 08C3/08D0 before any access to "current session"
data at 0000-0FFF or "current port" data at 1000-17FF. Without the windows the firmware
initialises every session into the same bytes, no session gets a comm port (`[+0Bh] & 3`),
and neither serial nor keyboard input is processed. With them: session 1 = Comm1,
session 2 = Comm2, status line shows "S1=comm1 9600N81".
7FBB = 3 * session and 7FBF = 3 * session + 2: three 2K pages per session. The firmware walks
7FBB through all sessions about every 60 ms and leaves it on another session while Port
select edits that session's column, so it says nothing about what is on screen.

### Timer 0 input (P3.4)
TMOD = 26h: timer 0 is an 8-bit auto-reload *counter* of external pulses on T0, reload 16h
(234 pulses per interrupt). Its handler (common 0534) first runs the transmit rate limiters
of the three ports, then takes only every third interrupt further (45h bits 6-7 count 40h,
80h, C0h; 0576-058D): that third one is the 50 Hz tick. The tick polls the serial ports, runs
the time of day clock (50 ticks a second, 60 s, 60 min, 24 h at 7403-7405, 45h low bits
preloaded with 8 once a minute, i.e. 2992 ticks a minute) and sets 25h.0, on which the main
loop does its periodic work (session input, TD/SMP credit grants).
So there are about 149.6 interrupts a second and T0 is about 35.0 kHz. The source is unknown;
12/13 of the 37.9 kHz line rate fits (one pulse for each of the 480 displayed lines of the 520
in a frame) and is what MAME feeds. Without T0 pulses the firmware never polls receive
activity and never drains the keyboard queue.

An earlier reading took every interrupt as a tick and fed 4/13 of the line rate, three times
too slow. Everything on the tick ran at a third of its speed. It showed in TD/SMP: credit
grants came every 60 ms where a real VT520 sends them every 20 ms (owner's log, 2026-12-16).

### Serial ports, additions
- status bit 7: set when a character has been received; the idle loop (0:23BE) waits for it
  and acknowledges with 80h. Without it received data sits in the ring unread.
- status bit 4: polled by the T0 interrupt (7:05CE), acknowledged with 10h; makes the
  firmware send XOFF (0Dh bit 6 -> 5:1DD0). Probably "ring above high level". Not modelled.
- int bits 1/2: MAME raises bit 1 when the ring count reaches threshold * 16 and bit 2 when it
  drains to extra * 16. The units and the use of "extra" are guesses; the firmware does send
  XOFF/XON around long bursts with this.
- control: outside loopback the transmitter runs regardless of bit 0 (bit 0 clear, 7Ah, is
  the normal value while replies are sent); in loopback the self-test needs bit 0.
- A blank EEPROM gives 9600 8N1 on all ports (the "115200" seen before was the missing
  port window, not a default).
- The first byte received after power-up only dismisses "Selftest OK" and repaints.

### Keyboard
The firmware works in **scan code set 3**. Its run-time start-up script (common area 0368)
sends F5, AF, F5, F0 03, F8 (all keys make/break), F4. Table 2:5670 maps a set 3 code to an
internal key number (07, 0F, 17 ... 5E = F1-F12 -> 5F-6A); codes of 73h and above are ignored.
Scancodes are queued by the INT0 handler at 7303.. and consumed by 2:48F6 from the T0
interrupt's bottom half (0648).

The reply to AFh decides the layout (7:24CE): FEh (resend, what a PC keyboard answers) sets
22h.2 = PC layout, `Pk = 1` in DA2. Any other reply leaves it clear = LK layout, `Pk = 0`.
What an LK411 really answers is **unknown**; MAME answers FAh. The second ID byte after F2
(AB xx) is read and not checked; MAME sends 83h, also a guess.

LK layout (22h.2 clear), from pressing every key in MAME and reading Comm1:
- F13 09, F14 0A, Help 0B, Do 0C, F17 10, F18 57, F19 5F, F20 62 (CSI 25~ ... 34~). The first
  five and keypad minus agree with Brouwer's "Keyboard scancodes" section 5 (LK411).
- Editing keys send the code of the PC key with the nearest meaning: Find 6E, Insert Here 67,
  Remove 64, Select 65, Prev 6F, Next 6D (CSI 1~ ... 6~). Table 2:565D does this remap.
- Keypad: PF1-PF4 76, 77, 7E, 84; minus 13; comma 7C; the rest as a PC keypad.
- 08 gives `` ` ~ `` and 0E gives `< >` (2:565D: 5E -> 00, 00 -> 26). *inferred* from photos
  of the owner's LK450-AA and Brouwer's LK411 photos: the key left of 1 sends 08 (marked ESC
  on the LK450, `` ` ~ `` "(ESC)" on the LK411) and the key left of Z sends 0E (marked `` ~ ` ``
  on the LK450, `< >` on the LK411).
  *seen* on the physical VT520 with the LK450-AA (2026-12-16): DA2 is `ESC[>64;21;0c` (LK
  keyboard, so AFh is not answered with FEh), the ESC key types `` ` `` and the `` ~ ` `` key
  types `<`. The codes on the wire were not captured.
- Left Compose 28, right Compose 58, Alt 19 / 39, Lock 14, Ctrl 11. The LK411 has one Ctrl,
  left of Lock on the home row; bottom row is Compose, Alt, space, Alt, Compose. The LK450
  differs only in having Control in place of the right Compose.
- The LK450's blue PC legends agree with the codes found: Find/Insert Here/Remove =
  Home/Ins/Del, Select/Prev/Next = End/PgUp/PgDn, F18-F20 = PrtSc/Scroll Lock/Pause,
  PF1-PF4 = Num Lock / * -. The `\ |` key sits beside Return, which is why 2:565D maps 19 -> 25.
- F20 on the physical VT520 with the LK450-AA, *seen* by the owner (2026-12-17): one press
  sends `CSI 34 ~` over and over until the terminal is turned off; typing `reset` did not
  stop it. *seen* in the emulator (`vtrun -k 14:62:6 -k 16:1c`): with the release of 62
  never arriving the firmware does the same, and goes back to repeating it after another
  key has been pressed and released. *seen* by the owner on the VT520: with Auto repeat off
  in Set-Up, F20 sends once and no more. *inferred* from the two: the LK450 sends no break
  code for that key (it is Pause on a PC keyboard, which has none in the other scan code
  sets), and the firmware repeats a key it never sees released. What is on the wire was not
  captured, and what the firmware tells the keyboard about key 62 was not looked for.
- 51, 53, 5D, 68, 78 are in the table too; not identified (53 is the ISO key beside Return).

Define Key Editor (Set-Up, Keyboard, Define key...): its "Key number" is a key position number
in the style of the IBM 101-key numbering (`` ` `` 001, F1 112, Num Lock position 090), not the
internal key number. `lk411-key-numbers.txt` lists it for every emulated key. *seen*: the 14
keys read on the physical VT520 with the LK450 (`` ` `` 001, F1 112, F11 122, F13 124, F14 125,
Help 126 "F15", Do 127 "F16", F17 130, left Compose 059, right Compose position 063, PF1 090,
PF4 105, keypad minus 106, keypad comma 107) give the same numbers in MAME, so those scan
codes are right. The VT520's Keyboard menu has no option to make `` ` ~ `` send ESC; the key
editor is the way to do it.

Set-Up key:
- LK layout: F3 (17h) at any time.
- PC layout: F3 only until the first key of any kind has been pressed after power-on. 2:4B20
  takes F3 as Set-Up only while XDATA 7349 is not FFh, and 2:7ED4 writes FFh there at the
  first key press. After that Set-Up is Alt + Print Screen or Caps Lock (held) + Print Screen
  (set 3 code 57h). Checked with an earlier PC-keyboard model: A then F3 does nothing, A then
  Alt+Print Screen opens Set-Up.

MAME: `lk411_device` (bus/pc_kbd/lk411.cpp), high level, own key matrix with each key at
row * 16 + column = scan code. An earlier generic PS/2 device that translated set 2 to set 3
was dropped in its favour. MAME's own PC keyboards (pcat101, ms_naturl) need ROMs that are not
here, so they are not offered as options and are untested with this firmware.

### NVR
Boot (0:ACB8 -> 0:8CEC) reads blocks with checksums (0:3373). With a blank EEPROM every read
fails, the firmware falls back to factory defaults (0:8FAD) without an error message, and
writes nothing. Set-Up "Save settings" writes 1277 bytes; the next boot loads them (checked:
"Selftest OK", same DA replies, EEPROM file unchanged by the boot).

Start-up loads one block per session (loop 0:8CF3, sessions 1-4) and then a common block
(0:8D0F). Any block whose checksum fails sets XDATA 91A9 = FF, and then everything falls back
to factory defaults (0:8FAD). "Save settings" writes the current session and the common block
only (1277 bytes), so on an EEPROM that started blank the other three session blocks stay
invalid and the next start is all defaults. *seen*: after "Save settings" the trace shows
sessions 2-4 failing (read errors at EEPROM 0102, 017A, 01F2) and 0:8FAD running; after
Session, "Save settings for all" (1734 bytes used) no block fails and speed and port
assignment are back after a restart. A real terminal presumably left the factory with all
blocks written. The driver has no default EEPROM image; until it has, save for all once.

### Block mover direction
Command 13h counts both addresses up; 03h counts them down from the addresses given (7:2812
sets 27h.4 for it). ICH moves page memory with 03h: source = last byte of the last cell moved.
Page memory cells are (colours, attribute, character) at row base + 3n - 1 .. 3n + 1, rows
18Ch apart, e.g. session 1 line 5 at linear 66ABB.

### Display, additions
- **Row ids are in units of two scanlines**, not row numbers: line table entries step by 8 with
  16-line rows, by 5 with 10-line rows (DECSNLS 36), and by 4 with 8-line rows. MAME keys its
  private cell array by the full id.
- 7FC7 = negated row height (F0 = 16, F6 = 10, F8 = 8; erases also use F3 and F9).
- 7FB8 bits 0-3 = scanlines per row - 1 (0Fh, 09h); bit 4 = 132 columns (6-pixel cells; the
  firmware reloads the font RAM with narrow glyphs, same addressing); bit 5 is set in Set-Up
  (unknown); bit 6 is the whole screen reversed. *seen* 2026-12-17: `CSI ? 5 h` (DECSCNM)
  takes 7FB8 from 0Fh to 4Fh and the frame colour 7FB9 from 07h to 00h, `CSI ? 5 l` puts both
  back, and no cell or palette entry changes but that a cell written reversed loses bit 5 of
  its attribute byte (not understood). The owner's VT520 shows the whole screen inverted. The
  core had taken no notice of the bit; it now swaps every cell's colours for it. The single
  pixel columns beside rows that have no frame stay black, which is a guess. 7FB2 high bits follow the row height (E0/90/70), bit 3 = 132 columns.
- 7FCE (stored per cell): bit 1 = double width, bit 0 = double height, bit 2 = bottom half.
  Double-size characters are written as two cells with count 2 (C6 = FEh): left then right half.
- 7FCD is the rendition that is displayed: 08h invisible, 10h underline, 20h reverse, 40h blink. 7FC1 carries
  the same bits for ordinary text but not for the status line or menu highlights.
- Bold is not an attribute bit: it selects colours 8-15 (CF = F0h for bold white on black).
- The text cursor is drawn by the firmware as a reverse cell; there is no cursor register.
- Line table: bit 1 of 7FB1 selects the table (0 = 7E00, 1 = 7E80); the firmware builds the
  other one and flips the bit (3:66E1). The table is not FF-terminated: attribute bit 6 marks
  the entry after the last line (7FB5 gets the count at 720A - 1 at the same time; 7FB4 stays 1Dh).
  Attribute bit 7 = line belongs to the second window. Bits 3-5 are only kept when 29h.2 is
  set (3:6C71) and are 38h on the window title line, 08h on text lines and 18h on the status
  line: probably the window frame (sides, top, bottom). Not drawn in MAME.
- Screen layout comes from the element counts at 7200 (3:66E1 ff.): with 16-line rows there
  are 30 lines: session icons (S1, S2), striped title bar, 25 text lines, status line, 2 spare.
  Set-Up uses the plain 7E00 table (no attributes): title on line 0, summary on line 28.
- Scrolling, IL and DL only rotate line table entries; no further cell commands were needed
  for vttest-style output (8Dh/9Fh/1Ch/1Eh/8Ch/8Eh still unseen; 9Dh is used by Set-Up, above).

### Palette, corrected
The 16 text colours are RAMDAC entries 00-0F (6-bit guns; MAME scales them to 8 bits).
Entries 10-1F hold the same colours at about 2/3 intensity, 20-3F and 40-7F are also loaded;
what selects them is unknown (7FBA = 02 is *not* a group select: using it gave grey text).
DECCTR (`DCS 2 $ p`) rewrites entries 00-0F; DECRQTSR (`CSI 2;2 $ u`) reports the table.

### Phase 3 checks (MAME, V2.1 ROM, 2026-12-15)
- Power-up: "Selftest OK"; no NVR or Comm errors.
- DA1 `ESC[?65;1;2;7;9;12;18;19;21;22;23;24;42;44;45;46c`, DA2 `ESC[>65;21;0c` (65 = VT525,
  firmware 2.1; third field 1 = PC keyboard, 0 = LK, which is what the LK411 model now gives), DSR `ESC[0n`.
- Set-Up opens with F3, shows "VT525 V2.1", and has the Color menu (Assign colors, Alternate
  text colors, Define colors, Select color mode: ANSI SGR / Alternate / Mono, ...).
- SGR 30-37/40-47 and bold, DECAC (`CSI 1;14;4,|`), DECCTR set and report, DECDWL/DECDHL,
  DECCOLM 132, DECSNLS 36, ICH/DCH/IL/DL and scrolling render as expected.
- Keys typed on the emulated keyboard arrive at the host (letters, Return, cursor keys, F6).

### Tools
- `re/scripts/mrun.sh SECS DUMP [mame args]`: headless run; `KEYS="14:F3;15:Down"`
  presses keys; `BPS=file` with `-debug -debugger none` logs at breakpoints (see
  `mame_dump.lua`). Dumps RAM, IRAM, display cells (`cells.py DUMP.cells [-a]`), palette, PNG.
- `re/scripts/serial_test.py SECS DUMP 'bytes or [(t, bytes), ...]' 0 [mame args]`: Comm1 on a
  socket; prints what the terminal sent back.

### Dim rendition
Cell rendition (CD) bit 7 selects the dim half of the palette: RAMDAC index = 10h + colour.
The firmware loads entries 10-1F with darker copies of 00-0F (07 = 24/24/24, 17 = 10/10/10 of
3F). Set-Up writes unavailable menu items with CD = 80h. *seen* on the physical VT520 (green
screen): "ASCII emulation", "PC Keyboard language" and "Map PC keyboard to VT" are dimmer
with an LK keyboard, the same three items MAME now dims. That the bit applies to the
background colour as well is *inferred*. Entries 20-2F (as 10-1F) and 30-7F (all white) are
loaded too; what selects them is unknown.

## Findings of 2026-12-16 from the standalone core (`core/`, `frontends/x11/`)

The core is a second implementation of everything above, in C, written from these notes and
the MAME driver. Where it showed the notes or the driver to be wrong:

### Fonts: cell attribute bits 0-1
The attribute byte written with a character (7FC1) selects one of three fonts in its low two
bits. The font RAM record of 128 bytes a scanline holds 8-pixel columns 0-7 for font 0, 16-23
for font 1 and 24-31 for font 2 (32-47 repeat 16-31; 8-15 are empty), with the two extra pixels
in nibbles from 50h as before. So column = (code >> 5) + (font ? 8 + font * 8 : 0).
The earlier "col = f * 8" and "only font 0 is displayed" were wrong: DEC Special Graphics uses
font 1 for its control pictures and pi and font 2 for the checkerboard, and DEC Technical is
nearly all font 1. *seen*: with the fonts selected this way those sets display as the manual
shows them; MAME showed `v` for the checkerboard before. Fixed in MAME too.
Font 0 is ISO Latin-1 with line drawing in 14-1F and 80-87 and menu symbols in 01-13; font 1
has control pictures, Latin-2, Hebrew, Greek and technical characters; font 2 has Cyrillic and
the PC character set. `core/mkglyphs.py` works out the Unicode character of each glyph by
having the terminal display every character of its sets (`core/glyphs.h`, 557 of 768 named).

### Keyboard repeat
The firmware repeats a held key itself: with a keyboard that sends one make code and nothing
more, holding A for 2 s types 39 characters. It tells the keyboard F8h (all keys make/break,
no repeat). MAME's LK411 took F8h to mean repeat as well and typed 52; fixed (39 now).

### Start-up
A serial port is running (command 03, loopback off) about a second before the terminal will
take input: what arrives before "Selftest OK" is on screen is lost. The standalone frontend
runs 1.5 s past the port coming up before it starts the program.

### Session titles (RAM of the V2.1 firmware)
- XDATA 74DD: number of the session that has the keyboard (1-4); 74D0 the high byte of its
  structure (18, 30, 48, 60). *seen*: F4 changes them 1 -> 2 -> 1.
- In a session's structure (session n at linear 20000h + n * 1800h): icon name at +085C
  (length byte, text), window title at +0D58 (length byte, text). *seen*: after
  `OSC 21 ; Zebra Title ST` and `OSC 2L ; IconNm ST` in session 1.

### CPU: two places MAME's 8051 differs from Intel's definition
Found by running ROMs of random instructions (`regress/fuzzrom.py`) through both cores and
comparing every register after every instruction (`regress/tracecmp.py`):
- MUL AB sets OV from bit 8 of the product (`result & 0x100`), not when the product is above
  255. 12h * 5Ch = 0678h leaves OV clear in MAME.
- SUBB computes OV from `(s8)a - (s8)(data + c)`, which is wrong when data + c wraps
  (data = 7Fh or FFh with carry set): 1Fh - 7Fh - 1 sets OV in MAME.
- DIV AB by zero leaves A and B unchanged in MAME (undefined on the chip); the core does the same.
The core follows Intel. With those two mimicked, eight random ROMs (about 5 million
instructions) and the first 978599 instructions of the real boot match MAME exactly; later
windows of the boot match until the two keyboard models' timing differs.

### Speed
The core runs the terminal at about 85 times real speed on the Linux build machine, i.e. a
little over 1% of a core at real speed; the X frontend as a whole measured 2-3%.

### Colour as the firmware does it (for terminfo)
*seen* in the cell colour byte (foreground << 4 | background, default 70h): SGR 30-37 and
40-47 set the colours and 39/49 the defaults; bold turns foreground 3 into Bh; 90-97, 100-107
do nothing and `38;5;4` is read as three separate attributes (blink and underline go on).
Cells erased (EL, ED, ECH), inserted (ICH, IL) or scrolled in get colour 70h whatever the
current background, and DECRQM of ?117 (DECECM) answers 2 before and after `CSI ? 117 l`.
ncurses' vt525 entry has no colour capabilities; `frontends/x11/vt525.terminfo` adds them.

### 7FB3: sound
*seen* by logging writes: BEL writes 7FB4 = 1Dh, 7FB3 = F0h, and 120 ms later 7FB3 = 70h.
The same happens 0.3 s after reset (100 ms) and at the end of the self-test. A key press
with keyclick on writes B0h then 30h 19 ms later. So bit 7 is sound on and bit 6 tells the
bell from the click (volume, probably); the low bits and 7FB4 (pitch?) are not understood.

### The firmware's waiting loops, and not running them
With nothing to do the firmware polls. Two loops were *seen*: before anything has been
received, 15 instructions at 0:2190-21D3 (IRAM 24h, 25h, 50h-52h and XDATA 7004h); after,
an 88-instruction one through 0:2242...2ACF and 0:CD2E that also rewrites the page register
(7FB6 and its copy at 7F36) with the value it has and reads Comm1's status (7FF5). Both are
left only by an interrupt: INT0 at 72 Hz (vertical) and timer 0 at about 150 Hz when idle.
96.6% of instructions at idle are the loop.

The core does not look for these addresses. It marks a place, and when the program is back
there with the processor's state unchanged, having changed nothing outside it and read
nothing that changes by itself, passes over whole turns of the loop up to the next hardware
event (`wait_loop()` in `core/vt525.c`). Runs with this on and off (`vtrun -S`) end with the
same 2 MB of RAM, internal RAM, display and serial output in five scenarios of 40 s
(keys, Set-Up, 132 columns, input during the self-test). Idle costs about 1 ms of host CPU
per emulated second, from 14.

The X frontend, when nothing is passing, runs the terminal ahead until its screen changes
(at most 500 ms, doubling to 8 s while left alone) and sleeps until then, going back to a
kept copy if woken sooner. Idle: 3 wakeups a second (the cursor) from 96, 0.5% of a core
from 2.1%; with a steady cursor (DECSCUSR 2) a wakeup every 8 s.

### Smooth scrolling: 7FCA, 7FCB, 7FCC
*seen* by logging register writes with DECSCLM set (`CSI ? 4 h`) while lines scroll, V2.1:

- For each line scrolled the firmware first shows the line table as it will be after the
  scroll (it writes the other copy of the table and flips 7FB1 bit 1 at a vertical
  interrupt), with 7FCA = 6Fh, 7FCB = 7FCC = 3Fh.
- One frame later it adds the next line to come to the end of the scrolling region in
  that table, so the region has one line more than there is room for, and writes 7FCC =
  index of the first line of the region in the table, 7FCB = index of the last (the added
  one), 7FCA = 21h.
- At each following vertical interrupt it writes 7FCA = 03h, 05h ... 0Dh, and at the
  eighth starts again with the next line. With scroll speed (DECSSCLS) 5 a line takes
  four frames and with 9 one; no other register is written, so the speed is all in the
  firmware.

*inferred*: 7FCA bits 0-4 are a count of scanlines. The lines from 7FCC to 7FCB are drawn
starting that many scanlines down the first of them, in the room of one line fewer, so
that the last comes into view from the bottom; lines after the region do not move. 3Fh in
7FCB/7FCC is no region. Bits 5-6 of 7FCA were not looked into. The standalone core draws
it this way (`vt525_screen` gives each line the scanlines of it that show); the MAME
driver does not yet, and there the lines below the region jump down a row during a scroll,
as the core's did before.

### Rate limits and speed, as the frontend uses them
- A session's rate limits are in its data at +1502h (session n at linear 20000h + n x
  1800h): bits 7-6 Fkey rate limit (0 None, 1 150 cps, 2 50, 3 30), bit 3 transmit rate
  limit on. Factory value 4Ch. *seen* by changing each in Set-Up and comparing memory.
- The X frontend reads the Fkey limit of session 1 to decide whether to hold what programs
  write to the speed of the line, and sets the pseudo-terminal's speed from the UART's.
  OpenBSD's ksh pads its clear-screen (`clear=\E[H\E[2J$<50>` in terminfo) with NULs
  counted from the pseudo-terminal's speed: 213 of them at Linux's default of 38400, which
  a terminal at 9600 takes 0.2 s to get through. With the speeds agreeing it is the 50 ms
  intended.
- `frontends/x11/nvdefault.h` is an EEPROM image the firmware wrote itself, in the
  emulator, with keys pressed in Set-Up by `mknvram.py`: 115.2K, both rate limits None in
  sessions 1 and 2, then Session, Save settings for all. With every block valid the
  terminal starts with its window frame and status line showing, which it does not when
  the EEPROM is blank, though Set-Up shows the same settings in both cases.
- Running the terminal ahead of real time while a key is down makes the firmware repeat
  the key: it times auto-repeat itself. *seen*: ^L held 120 ms in ksh, with output pending
  all the while, became 824 clear-screens for three presses; typing during a flood of output
  gave `aaaaaaaaaabbbbbbbbbbbbcc`. The frontend keeps to real time while any key is held.

### The size of a session's page
*seen* by comparing memory after DECCOLM, DECSLPP (`CSI n t`) and DECSNLS (`CSI n * |`), V2.1,
in a session's data (session n at linear 20000h + n x 1800h):

- +08D9h: columns, 50h or 84h.
- +0002h: bits 4-5 lines to a page (0 = 24, 1 = 36, 2 = 48, 3 = 72), with bit 3 set 25 for
  24 and 42 for 36; bits 0-1 lines on the screen (0 = 24, 1 = 36, 2 = 48). Checked against
  the row the terminal reports after `CSI 999;999 H`: DECSLPP 41 and 42 give 42; 52, 53, 72
  and 144 give 72. DECSNLS alone leaves the page, and the reported row, at 24.

The X frontend sets the pseudo-terminal's window size from the page, so programs get SIGWINCH
when it changes. A real terminal on a serial line has no way to say so.

Scanlines to a row by lines on the screen, *seen* 2026-12-17 from the row ids of the line
table after DECSNLS: 16 for 24 lines, 10 for 36, 8 for 48 (bits 0-1 = 3 not seen). The
frontend gives the pseudo-terminal a size in pixels from these, 10 or 6 pixels wide.

`CSI Ps t` with Ps under 24 sets 24 lines to a page (*seen*: 0, 1, 14, 18, 23; only the first
parameter counts). tmux sends `CSI 18 t` and `CSI 14 t`, xterm's window size requests, to a
terminal whose tty has no size in pixels, which undid a saved page of 42 lines each time it
attached (the owner's typescript, replayed in `vtrun`: session byte 99h became 81h). The
frontend's filter leaves these out and the tty now has a size in pixels, so tmux does not ask.

### Character sets
See charsets.md: every character set the firmware has, the glyph of each character, and
the Unicode mapping built from them.

### Soft fonts (DECDLD) and cell command BCh
*seen* by loading a soft character set with `DCS 1;1;0;10;1;2;16;0 { SP @ ... ST` and showing
it with `ESC ( SP @`:

- The firmware keeps the patterns at linear 30000h (32K page 6), in the format of the font
  RAM: 80h bytes a scanline, a byte of the left 8 pixels for each character (bit 0 leftmost)
  and from 50h a nibble of the other two. 48 characters to a 2K block: characters 0-47 at
  30000h, 48-95 at 30800h. A load first fills the set with a blank pattern (FCh) unless told
  to keep it (Pe = 1). One set of 94 or 96 is all there is: loading under another name
  goes to the same place.
- After every load the firmware writes all of the screen again (5:D9D2-DA66), a quarter
  of a second's work. The X frontend loads shapes for Unicode characters this way; how,
  and what else was seen of DECDLD, is in charsets.md.
- The set has a second form for 132 columns (Pss = 2, 6 pixels wide) in the same blocks,
  at the offsets the 80 column form leaves free: characters 0-31 of a block at 30h-4Fh and
  32-47 at 68h-77h. Which form is shown follows the width of the screen.
- A soft character is written to display memory with command BCh where built-in ones use
  9Ch: C0 = the character's number in its block, C1 = block number << 4, C2 = 06h (the
  page), and rendition register CD has 03h in its low bits. So for BCh the pattern is at
  (C2 << 15) + (C1 >> 4) * 800h + scanline * 80h + C0.
- Neither emulator knew BCh, so soft characters were blank. Both do now. Reverse, colour,
  bold and double width apply as to any character, and two soft characters side by side
  join with no gap (the cell is all ten pixels).
- Loading a character that is already on the screen changes it there at once, as the
  display reads the pattern each frame.
- A load of two 10 by 16 characters with Pe = 1 is 89 bytes.

## Register bits the firmware changes that the core takes no notice of (2026-12-17)

A way to look for display features that are missing, after two were found by accident (the
frame colour and the reversed screen): count, for each gate array register, the bits the
firmware changes during a run, and set that against what the core reads. A throwaway build
of `vtrun` did the counting (`io_write()` ORs old ^ new into a table); the run was the
default saved settings, then DECSCNM, DECCOLM, DECSNLS 36 and 48, the three status displays,
DECSCUSR 1-4, DECTCEM, blink, double-size lines, smooth scroll of 30 lines, Set-Up entered
and left, IRM, DECOM, margins and colours. Serial port, RAMDAC, block mover and keyboard
registers left out, these changed and are not modelled:

| Register | Bits that changed | What is known |
|---|---|---|
| 7FB0 | 60h | nothing; changes with no input at all |
| 7FB1 | 08h | once a second; perhaps the phase of blinking |
| 7FB5 | 0Eh | number of lines (see above); the core counts them from the table |
| 7FB8 | 20h | set in Set-Up |
| 7FBA | 01h | nothing |
| 7FBC | 58h | the second group of 7FB8-7FBB, for a second window |
| 7FAD | 04h | nothing |
| 7FD8 | 03h | nothing |
| 7FF4, 7FF5 | 07h, 88h | nothing |

Not in the run, so not covered: two windows on the screen, the CRT and energy savers, screen
alignment, and anything only the keyboard reaches. A register that is written but never
changes does not show up either.

The other half is `tools/vtshow.sh`, which shows display features a screen at a time on
whatever terminal it is run on, and `regress/show.sh`, which makes a picture of each step
from the emulator. Nothing has been compared with the real VT520 yet. One thing writing it
turned up, *seen* in `vtrun` by DSR after 40 line feeds: DECSLPP (`CSI 36 t`, also 25 and
48) leaves the bottom margin at line 24 until DECSTBM is sent, so text scrolls in the top
24 lines of the longer page. It is the firmware doing it; whether the VT520 does the same
is step 18.

Compared with the owner's VT520 (mono, V2.1, frames off), photographs of steps 3 to 18 of
`vtshow.sh`, 2026-12-17. The same as the emulator's pictures: double-size lines, line
drawing, the three character sets glyph for glyph (the error character in the same places
of DEC Technical), 132 columns, 36 and 48 lines, 25 lines to the page, the three status
displays (the host's one is not reversed), both cursors, and erasing: EL after SGR 7 does
not leave a reversed line. Step 18: the VT520 also scrolls at line 24 of a 36-line page, so
DECSLPP leaving the margin is the firmware's, not the emulator's. Step 4, screen reversed:
bold is dark text on a lighter block and the status line turns dark, both as the core now
draws them. Steps 1 and 2 were not photographed. In steps 3 and 4 the VT520 first
showed error characters from the fifth row of the colour table and nothing after it. That
was the line: the script was run over ssh from the host the terminal is on, so the
terminal's XOFF reached the sender late. Run on that host itself the whole table shows, the
same as the emulator's on a mono screen (bold columns lighter on the reversed screen). The
real terminal does need flow control for these 1751 bytes, though, and the emulated one
sends no XOFF for them in `vtrun`; the speeds were not compared.

Steps 1 and 2 photographed afterwards. The same: bold, underline, reverse and their
combinations on both a normal and a reversed screen (bold on a reversed screen is a lighter
block). Not the same: the VT520 shows nothing for SGR 8 and the core showed the text. *seen*
in the cell dump: SGR 8 sets bit 3 of both the attribute byte and 7FCD (`CD` after `CSI 8 m`
is 43.08.08.70), with 7 it is 28h, with 4 it is 18h. The core now draws such a cell in its
background colour alone. That the underline of an invisible character is hidden too is a
guess; the photograph has only plain invisible text.
