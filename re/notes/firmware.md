# VT525 firmware V2.1: what it does with the hardware

How the firmware in ROM 23-011ED-00 (V2.1) is laid out, how it starts, where it keeps
things, and how it behaves where that matters to an emulator or to a program driving the
terminal. The hardware it runs on is in [asic-registers.md](asic-registers.md) and
[hardware.md](hardware.md); sessions and TD/SMP in [tdsmp.md](tdsmp.md); character sets
and soft fonts in [charsets.md](charsets.md); the memory-safety review in
[firmware-audit.md](firmware-audit.md).

Marks as in asic-registers.md: *seen* (in the disassembly at the address given, or by
running the firmware in emulation and looking), *inferred*, *guess*; "VT520" is the owner's
terminal (mono, V2.1, LK450 keyboard). Code addresses are `bank:address`, `c:` being the
common code at 0030-0983.

RAM addresses below are for the layout the emulators give the firmware (sixteen pages in
group 0, low RAM at linear 20000h). On the real board the firmware very likely chooses
other pages; see "RAM" in asic-registers.md.

## Code layout

- Eight banks of 64K, chosen by P1.4-P1.6. Reset runs bank 7. *seen*
- Reset vectors: banks 0-3 -> 0980, bank 4 -> 0F08, 5 -> 125C, 6 -> 145C, 7 -> 2947. *seen*
- 0030-0983 is byte for byte the same in every bank: the interrupt handlers and the glue
  for calling between banks. *seen*
- 0030: the signature `AA 55 25 32 "DEC520"`.
- 7:0075: the ROM checksum. For each bank n (1-8) the sum of its bytes plus n must be 0
  modulo 256. Errors are counted in IRAM 77h. *seen*
- 7:4204: a delay loop, A = the number of delays of about 100 units. *seen*
- Thunks at 13F4, 13FC, 1404 lead to 5:1DD0, 5:1DF5, 5:1E16 (serial transmit). *seen*
- Where the firmware's data is, by the number of `MOV DPTR,#` sites with a `MOVX`: 7Fxx
  2410, 91xx 1400, 00xx 824, 74xx 772, 0Dxx 710, 0Exx 661, 90xx 616, 73xx 377, 08xx 341,
  70xx 267.

## Start-up (7:2947)

The parts of it, each *seen*. The order of 1, 2 and 4 was read from 7:2947-2AC5; the order
of the rest was not checked.

1. Ports and stack; 7FB0 = A0h; 7FF6 and 7FD7 cleared; the RAMDAC set up (7:32FF); the
   registers loaded from the table at 7:2B96.
2. The keyboard (7:247D), below.
3. The ROM checksum, and the check for a ROM cartridge (7:004E, 7:0042).
4. RAM: sizing (7:2BFA), then 7FB0 and the default page (7:2A98), then the block mover and
   7FD6 are tried (7:2C91: 8000-81FF filled with FFh, the line tables cleared, a move, bit
   7 of 7FD6; the same with 00h and bit 6).
5. The serial ports: a byte sent and expected back at each speed in internal loopback
   (7:222D); a test of the modem lines that probably needs a loopback plug (7:21A6, table
   7:2216).
6. The fonts unpacked into RAM (6:1600), the palette loaded (7:347D-351A; 3:2290 and
   3:22F9 save and restore it around the test), the screen rows erased.
7. The settings read from the EEPROM (0:ACB8), below.
8. The step counter in IRAM 77h reaches 30h, interrupts are enabled (IE = 87h: INT0, T0,
   INT1) and the main loop runs in banks 0, 1 and 3.

The screen then says "Selftest OK" on a double-width line. The bell sounds 0.3 s after
reset and again at the end. The whole takes about 16 s of the terminal's time in
emulation; how long on a real VT525 was not measured.

A serial port is running (command 03h, loopback off) about a second before the terminal
takes input, and what arrives before "Selftest OK" is lost. The first byte received after
that only dismisses the message and repaints.

The firmware has messages for self-test errors 1-11: NVR, Comm1-3 data and controls,
keyboard, parallel, ROM cartridge, parallel test module. "NVR Error - 1" appears when the
EEPROM does not answer at all; a blank one is set up silently.

## Variables

Internal RAM, *seen* where an address is given elsewhere in these notes:

| IRAM | Use |
|---|---|
| 22h.0, 22h.1 | keyboard transmit state |
| 22h.2 | PC-layout keyboard |
| 22h.7 | RAM group 0 has sixteen pages |
| 25h.0 | set by the 50 Hz tick for the main loop |
| 27h | RAM sizing results (bits 1-6); later 27h.4 = the mover counts down, 27h.7 used in the 7FD6 test |
| 29h.1, 29h.2 | drawing the second window; line attribute bits 3-5 are kept (frames) |
| 2Fh.0 | 132-column erase (goes to 7FB2 bit 3) |
| 45h | divides the timer interrupt by three (bits 6-7) and adjusts the minute (low bits) |
| 58h, 59h | status flags (59h bit 1 is set on one path through start-up) |
| 5Ah, 5Bh | read pointer into a receive ring |
| 6Eh | which register shadows the vertical interrupt is to apply |
| 6Fh | modem outputs, as written to a port's modem register |
| 0Dh bits 6-7 | XOFF and XON to be sent |
| 74h | 10h at reset, used as DPL with DPH = 02h |
| 77h | self-test step and error counter |
| E0h-E7h | RAM sizing: a map of each group's pages |

External RAM (CPU addresses):

| XDATA | Use |
|---|---|
| 7011 | colours; a nibble goes to 7FB9 |
| 7200-720A | counts of the screen's parts, from which the line table is built |
| 7303.. | queue of scan codes from the keyboard |
| 7349 | FFh once any key has been pressed (see "Set-Up key") |
| 7403-7405 | time of day: seconds, minutes, hours |
| 7483, 7484 | printer queue: next index and count |
| 74D0, 74DD | high byte of the active session's data (18h, 30h, 48h, 60h), and its number (1-4): the session that has the keyboard. *seen*: F4 changes them 1 -> 2 -> 1 |
| 7600 | table the palette is loaded from |
| 08D5 | index of the row height in use (tables at 7:162C, 7:1632) |
| 2E00 | a transmit queue |
| 91A9 | FFh when a block of the EEPROM failed its checksum |

## Time

The timer 0 interrupt (c:0534, about 149.6 a second) first runs the transmit rate limiters
of the three ports, then lets every third one further: the 50 Hz tick. The tick polls the
serial ports, runs the time of day clock (50 ticks a second, with 45h preloaded once a
minute so that a minute is 2992 ticks) and sets 25h.0, on which the main loop does its
periodic work: input for the sessions, TD/SMP credit grants. *seen*

Things the firmware times itself, all from that tick:

- The cursor: 0.66 s on, 0.34 s off (the writes are at 3:06C4). VT520: 0.67 s and 0.33 s.
- Bit 3 of 7FB1, changed once a second. VT520: blinking text is a second each way.
- Key repeat. It tells the keyboard to send make and break codes and no repeats (F8h) and
  repeats a held key itself: a key held for 2 s types 39 characters. *seen*
- Smooth scroll, a step at each vertical interrupt.
- TD/SMP credits: every 20 ms, as the VT520's log shows.

Because of this an emulator must not run the terminal faster than real time while a key is
down. *seen*: with output pending, ^L held for 120 ms became 824 clear-screens over three
presses, and typing during a flood of output gave `aaaaaaaaaabbbbbbbbbbbbcc`.

### Waiting

With nothing to do the firmware polls. Two loops were *seen*: before anything has been
received, 15 instructions at 0:2190-21D3 (IRAM 24h, 25h, 50h-52h and XDATA 7004h); after,
one of 88 instructions through 0:2242...2ACF and 0:CD2E that also rewrites the page
register with the value it has and reads Comm1's status. Both are left only by an
interrupt: the vertical one at 72.9 Hz and timer 0 at about 150 Hz. 96.6% of the
instructions executed at idle are the loop.

After about half an hour idle (by 2000 s; the moment was not looked for) the CRT saver
loads the whole palette black and sets bits 2 and 5 of 7FB1. *seen*

## The keyboard

### Start-up dialogue (7:247D)

The firmware waits for the keyboard's power-on AAh, counting ten clock pulses on bit 5 of
the status register; failing that it sends FFh, expecting FAh and AAh. (7:24E2 pulses bit 6
of 7FB0 and then looks at the status register, on a path not taken when the keyboard
answers: *guess*, a reset of the port.) Then F2h (expects FAh, ABh and a second identity
byte, which it reads and does not check). Then AFh. Then it chases the LEDs with EDh (01h,
04h, 05h). *seen*

The reply to AFh decides the layout (7:24CE): FEh, "resend", which is what a PC keyboard
says to a command it does not know, sets 22h.2: PC layout, and `Pk` = 1 in the DA2 reply.
Anything else leaves it clear: LK layout, `Pk` = 0. What an LK411 really answers is not
known. VT520: with the LK450 the DA2 reply is `ESC[>64;21;0c`, so that keyboard does not
answer FEh. The emulated keyboards answer FAh, and 83h for the second identity byte, both
guesses.

When running, the firmware's script for the keyboard (c:0368) is F5h, AFh, F5h, F0h 03h
(scan code set 3), F8h (all keys make and break), F4h. *seen*

### Scan codes

The firmware works in scan code set 3. The interrupt handler queues codes at 7303; 2:48F6
takes them out from the bottom half of the timer interrupt (c:0648). Table 2:5670 turns a
code into an internal key number (07h, 0Fh, 17h ... 5Eh, the function keys, become
5Fh-6Ah); codes of 73h and above are ignored. *seen*

LK layout (22h.2 clear). *seen* by pressing every key in emulation and reading what Comm1
sends, and checked on the VT520 where said:

- F13 09h, F14 0Ah, Help 0Bh, Do 0Ch, F17 10h, F18 57h, F19 5Fh, F20 62h (`CSI 25 ~` to
  `CSI 34 ~`). The first five and keypad minus agree with Brouwer's "Keyboard scancodes",
  section 5 (LK411).
- The editing keys send the code of the PC key with the nearest meaning: Find 6Eh, Insert
  Here 67h, Remove 64h, Select 65h, Prev 6Fh, Next 6Dh (`CSI 1 ~` to `CSI 6 ~`). Table
  2:565D does the mapping.
- Keypad: PF1-PF4 76h, 77h, 7Eh, 84h; minus 13h; comma 7Ch; the rest as a PC keypad.
- 08h gives `` ` ~ `` and 0Eh gives `< >` (2:565D: 5Eh -> 00h, 00h -> 26h). *inferred* from
  photographs of the owner's LK450-AA and Brouwer's of the LK411: the key left of 1 sends
  08h (marked ESC on the LK450, `` ` ~ `` "(ESC)" on the LK411) and the key left of Z sends
  0Eh. VT520: the ESC key types `` ` `` and the `` ~ ` `` key types `<`. The codes on the
  wire were not captured.
- Left Compose 28h, right Compose 58h, Alt 19h and 39h, Lock 14h, Ctrl 11h. The LK411 has
  one Ctrl, left of Lock on the home row; its bottom row is Compose, Alt, space, Alt,
  Compose. The LK450 differs only in having Control in place of the right Compose.
- The LK450's blue PC legends agree with the codes: Find, Insert Here, Remove = Home, Ins,
  Del; Select, Prev, Next = End, PgUp, PgDn; F18-F20 = PrtSc, Scroll Lock, Pause; PF1-PF4 =
  Num Lock, /, *, -. The `\ |` key is beside Return, which is why 2:565D maps 19h to 25h.
- 51h, 53h, 5Dh, 68h, 78h are in the table as well and not identified (53h is the ISO key
  beside Return).

F20. VT520 with the LK450-AA: one press sends `CSI 34 ~` over and over until the terminal
is turned off, and typing `reset` does not stop it; with Auto repeat off in Set-Up it sends
once. *seen* in emulation: if the release of 62h never arrives the firmware does exactly
that, and goes back to repeating it after another key has been pressed and released.
*inferred*: the LK450 sends no break code for that key (it is Pause on a PC keyboard, which
has none in the other scan code sets) and the firmware repeats a key it never sees
released. What is on the wire was not captured, and what the firmware tells the keyboard
about key 62h was not looked for.

### Set-Up key

- LK layout: F3 (17h), at any time.
- PC layout: F3 only until the first key of any kind has been pressed after power on
  (2:4B20 takes F3 as Set-Up only while XDATA 7349 is not FFh, and 2:7ED4 writes FFh there
  at the first key). After that Set-Up is Alt + Print Screen, or Caps Lock held + Print
  Screen (code 57h). *seen*: A then F3 does nothing; A then Alt + Print Screen opens
  Set-Up.

### Key numbers in the Define Key Editor

The "Key number" of Set-Up's Keyboard, Define key is a position number in the style of the
IBM 101-key numbering (`` ` `` 001, F1 112, the Num Lock position 090), not the internal
key number. [lk411-key-numbers.txt](lk411-key-numbers.txt) lists it for every emulated key.
VT520: fourteen keys read there with the LK450 give the same numbers as the emulation
(`` ` `` 001, F1 112, F11 122, F13 124, F14 125, Help 126 "F15", Do 127 "F16", F17 130,
left Compose 059, the right Compose position 063, PF1 090, PF4 105, keypad minus 106,
keypad comma 107), so those scan codes are right. The VT520's Keyboard menu has no setting
to make `` ` ~ `` send ESC; the key editor is how to do it.

## Settings in the EEPROM

Start-up (0:ACB8 -> 0:8CEC) reads blocks with checksums (0:3373): one for each session
(loop 0:8CF3, sessions 1-4) and then a common one (0:8D0F). Any block failing sets XDATA
91A9 = FFh and then everything is the factory defaults (0:8FAD), with no message and
nothing written. *seen*

- A blank EEPROM (all FFh) fails every block. The terminal then starts without its window
  frame and status line, though Set-Up shows the same settings as when they are saved.
- "Save settings" writes the current session's block and the common one (1277 bytes).
  On an EEPROM that began blank the other three sessions' blocks are still bad, so the next
  start is all defaults again. *seen*: read errors at EEPROM 0102h, 017Ah, 01F2h, and
  0:8FAD runs.
- Session, "Save settings for all" writes every block (1734 bytes in use), and the next
  start has the saved speed and port assignment. A terminal presumably left the factory
  that way.
- The session blocks are 78h apart. The byte with a session's page size (below) is at
  EEPROM 08Ch, 104h, 17Ch, 1F4h for sessions 1-4. *seen*
- With nothing saved every port is 9600, 8 bits, no parity.

`xvt525` carries an EEPROM image the firmware wrote itself (`nvdefault.h`, made by pressing
keys in Set-Up in emulation and saving for all).

## Sessions

Session n's data is 6K of low RAM at offset n x 1800h. The firmware reaches the first 4K
at CPU 0000-0FFF and the last 2K, which holds the session's port data after a serial
port's receive ring, at CPU 1000-17FF, by setting 7FBB and 7FBF. Offsets in it, *seen* by
changing a setting and comparing memory:

| Offset | What |
|---|---|
| +0002h | page size: bits 4-5 lines to a page (0 = 24, 1 = 36, 2 = 48, 3 = 72), bit 3 makes 24 into 25 and 36 into 42; bits 0-1 lines on the screen (0 = 24, 1 = 36, 2 = 48) |
| +000Bh | low four bits: the session's port, 1 Comm1, 2 Comm2, 0 none |
| +0011h | bit 7 goes to bit 0 of 7FBA |
| +085Ch | icon name: a length byte and the text (`OSC 2L ; name ST`) |
| +08D3h | TD/SMP credit count |
| +08D9h | columns, 50h or 84h |
| +0D58h | window title: a length byte and the text (`OSC 21 ; title ST`) |
| +1402h | bits 6-7 Fkey rate limit (0 none, 1 150 cps, 2 50, 3 30), bit 5 seven-bit characters, bits 3-4 transmit rate limit. Factory value 4Ch. A second copy at +1502h is cleared on leaving Set-Up and is not the one in use |

The firmware itself writes a credit count over the byte at +1402h in one case; see
"A fault in the firmware" in tdsmp.md. A setting that changes by itself is not always the
emulator's doing.

### Page memory

Besides the display, the firmware keeps every page of every session in ordinary RAM, with
direct writes (3:799D) and the block mover: three bytes a cell (colours, attribute,
character), 18Ch bytes a row of 132, a blank cell being `70 00 00`. Cell n of a row is at
row base + 3n - 1 to 3n + 1 (session 1, line 5 begins at linear 66ABBh). It is in the four
32K pages from linear 50000h. ICH and the like move it with the mover; the screen is then
written again from it. *seen*

Which shapes of the soft font are in use is found by reading page memory, not only the
screen (charsets.md).

### The screen

The firmware builds the line table from counts of the screen's parts at XDATA 7200 (3:66E1
on). With 16 scanlines to a row there are 30 lines: the session icons, the striped title
bar, 25 lines of the page, the status line, and two spare. *seen*

- Line attributes: 00h on the icon row, 38h on the title bar, 08h on text lines, 18h on
  the status line, 00h and then 40h on the last two. Bits 3-5 are only kept when 29h.2 is
  set (3:6C71).
- XDATA 7209 is the number of lines of the window left unused: 1 with 24 lines and a
  status line, 2 without the status line, 0 with 25 lines to the page; 19 with 36 lines on
  the screen and a page of 24, 7 with a page of 36, 1 with a page of 42; 31 with 48 on the
  screen and a page of 24. *seen*. So the window holds 26 rows of 16 scanlines, 44 of 10
  or 56 of 8, including the status line. *inferred*
- XDATA 720A is 13, 7 or 5 for those row heights; one less goes to 7FB5.
- Set-Up uses the table at 7E00 without attributes: its title on line 0, the summary of
  settings on line 28.
- Scrolling, IL and DL rotate entries of the table. Nothing more than the 9Ch and 9Eh cell
  commands was needed for output of the kind vttest makes; Set-Up also uses 9Dh.
- The cursor is a cell written reversed (or underlined). There is no cursor in the
  hardware.
- With Framed windows off the table and its attributes are the same, the icon and title
  rows are blank, and the frame colour register is 00h.
- Changing session repaints the one display memory (tdsmp.md).
- After every soft font load the firmware writes the whole screen again (5:D9D2-DA66), a
  quarter of a second's work. A load first fills the set with a blank pattern (FCh) unless
  told to keep it (Pe = 1). One set of 94 or 96 is all there is: loading under another name
  goes to the same place. A load of two 10 by 16 characters with Pe = 1 is 89 bytes.

### The size of the page

*seen* by comparing memory after DECCOLM, DECSLPP (`CSI Ps t`) and DECSNLS (`CSI Ps * |`),
and against the row the terminal reports after `CSI 999;999 H`:

- DECSLPP 41 and 42 give 42 lines; 52, 53, 72 and 144 give 72. The page lengths it takes
  are 24, 25, 36, 42, 48 and 72.
- DECSNLS alone leaves the page, and the reported row, at 24.
- Rows are 16 scanlines for 24 lines on the screen, 10 for 36, 8 for 48 (the fourth value
  of the bits was not seen).
- `CSI Ps t` with Ps under 24 sets 24 lines (0, 1, 14, 18, 23 tried), and only the first
  parameter counts. xterm's window requests `CSI 18 t` and `CSI 14 t`, which tmux sends to
  a terminal whose tty has no size in pixels, therefore undo a longer page. *seen* in the
  owner's typescript played back: the session's byte went from 99h to 81h.
- DECSLPP leaves the bottom margin at line 24 until DECSTBM is sent, so text scrolls in
  the top 24 lines of a longer page. VT520: the same.

## Serial input and output

- Received bytes are put in a ring in RAM by the gate array. The firmware takes them at
  0:2ABC; its idle loop (0:23BE) waits for bit 7 of a port's status.
- The INT1 handler is 5:1A6C; the transmit side 5:1BFB, with a queue at 2E00 and
  XON and XOFF requested through IRAM 0Dh bits 7 and 6 (bit 6 -> 5:1DD0). The timer
  interrupt polls status bit 4 of each port and asks for XOFF.
- The control register outside loopback: the transmitter runs whatever bit 0 is (7Ah, with
  it clear, is the usual value while replies are being sent); in loopback the self-test
  needs it set.
- The VT520 needs flow control for the 1751 bytes of one screen of `vtshow.sh` at 115.2K:
  without XOFF reaching the sender in time it showed error characters from part way down.
  The emulated terminal sends no XOFF for the same bytes; the speeds were not compared.
- Printing goes through a queue (7483, 7484) to the parallel port at 0:2E8C.

## Colour and renditions

*seen* in the cells the firmware writes:

- The colour byte is foreground << 4 | background, 70h by default. SGR 30-37 and 40-47 set
  them, 39 and 49 the defaults. Bold is not a rendition bit: it turns foreground 3 into Bh
  (F0h for bold white on black). SGR 90-97 and 100-107 do nothing, and `38;5;4` is read as
  three separate attributes (blink and underline go on).
- Cells erased (EL, ED, ECH), inserted (ICH, IL) or scrolled in get 70h whatever the
  current background. DECRQM of ?117 (DECECM) answers 2 before and after `CSI ? 117 l`.
- SGR 8 sets bit 3 of the rendition (`CSI 8 m` gives 08h, with 7 as well 28h, with 4 18h).
  VT520: nothing of the text shows.
- Set-Up writes menu items that are not available with the dim bit. VT520: "ASCII
  emulation", "PC Keyboard language" and "Map PC keyboard to VT" are dimmer with an LK
  keyboard, the same three.
- Blink is SGR 5, and also the icon of a hidden session that has new output. VT520: that
  icon "greys slightly", it does not vanish.
- DECSCNM sets bit 6 of the mode register and takes the frame colour to 00h; no cell
  changes.
- DECAC (`CSI 1;14;4 , |`), DECCTR (`DCS 2 $ p`, which rewrites palette entries 00-0F) and
  its report by DECRQTSR (`CSI 2;2 $ u`) work.
- The Color menu of Set-Up: Assign colors, Alternate text colors, Define colors, Select
  color mode (ANSI SGR, Alternate, Mono).

## Reports

DA1 `ESC[?65;1;2;7;9;12;18;19;21;22;23;24;42;44;45;46c`. DA2 `ESC[>65;21;0c`: 65 is the
VT525, 21 the firmware version, and the last 0 an LK keyboard (1 a PC one). DSR `ESC[0n`.
Set-Up says "VT525 V2.1". The owner's VT520 answers DA2 with 64.

## Compared with the VT520

Photographs of the eighteen screens of `tools/vtshow.sh` (in `xvt525`) on the owner's VT520
(mono, V2.1, frames off), against the emulator's pictures of the same steps.

The same: bold, underline, reverse and their combinations on a normal and on a reversed
screen (bold on a reversed screen is a lighter block, and the status line turns dark);
double-size lines; line drawing; the three character sets glyph for glyph, with the error
character in the same places of DEC Technical; the colour table as far as a mono screen
shows it; 132 columns; 36 and 48 lines; 25 lines to
the page; the three status displays (the host's is not reversed); both cursors; erasing (EL
after SGR 7 does not leave a reversed line); the bottom margin staying at 24 on a longer
page; invisible text showing nothing; the table of Set-Up's Show character sets.

Not settled by them:

- Whether the underline of an invisible character is hidden (the photograph has only plain
  invisible text).
- With Framed windows off the VT520's text moves up slightly and may be a little larger,
  with the same number of lines; in emulation the two blank rows stay at the top. The
  VT520 greys out its Overscan setting while Framed windows is on, a setting the VT525,
  sold without a monitor, may not have.
- "26 lines" among Set-Up's lines per screen was not tried. The window's 26 rows of 16
  scanlines (above) would be it: 25 lines and the status line.
- Blinking and smooth scroll cannot be compared from photographs. The blink and cursor
  rates are from video (see "Time"); the VT520 was not filmed scrolling.
