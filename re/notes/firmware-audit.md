# VT525 V2.1 firmware: memory-safety audit (2026-12-15)

All results are from the ROM running in the MAME driver, driven over Comm1 at 9600 baud with a
factory-default (blank or freshly saved) NVR, session 1, VT500 mode. Nothing here has been
tried on real hardware.

## Method

1. `re/scripts/fuzz.py CASEFILE`: sends each case, then CAN, ST and DSR, and reports cases after
   which the terminal stops answering, reboots (unsolicited XON) or answers DSR with 3.
   - `fuzz_cases1.py`: 91 hand-written cases (parameter counts, huge numbers, long strings,
     UDK, DECDLD, DECDMAC, DECRSPS/DECRSTS, DECCTR, rectangles, page and size changes).
   - `fuzz_cases2.py`: 2298 single sequences (every final byte with each intermediate,
     parameters 0/9/99/255/999; DEC and ANSI modes 0-119/0-40).
   - `fuzz_cases3.py`: 672 DECRSTS blobs with one byte changed, each followed by screen activity.
2. `re/scripts/tapdiff.py`: runs a normal-sized and an oversized form of the same sequence with
   per-instruction RAM write profiling (`TAPS=` in `mame_dump.lua`) and lists store instructions
   whose address range grew. Each lead was then checked against the code.
3. Reading the handlers behind the leads.

Not covered: writes done by the gate array itself (block mover and cell commands are not seen by
the profiler), CPU internal RAM and stack depth, keyboard and Set-Up input, the printer port,
sessions 2-4 and split screen, and the non-VT emulations (WYSE/ADDS/PCTerm etc.).

## Finding 1: palette conversion loop overruns its buffer (DECCTR, DECRSTS)

Routines 5:C424 (and its twin 5:C48A) convert the session's 16-colour table (2 bytes per colour
at session offset 25h) into a work table at XDATA 7600. The loop counter R5 starts at 20h and is
decremented by 1 for a non-black entry (`DJNZ R5` at C44A) but by 2 for a black entry
(`DEC R5 / DEC R5 / CJNE R5,#00h` at C459). With the default table (two blacks) it happens to end
at zero after 23 entries, already 7 past the table. With an odd number of non-black colours R5
steps from 1 to FFh and the loop keeps going.

Reproduce: `DCS 2 $ p 1;2;0;0;0 ST` (define colour 1 as black).
Observed: stores at 5:C450/C452/C472 reach 7600-79AD (942 bytes; normal 46). A simulation of the
loop over all 65536 black/non-black patterns on a default session gives 462-703 entries
(up to 7B7D) for exactly half of them. The bytes written are a transform of whatever follows
the colour table in the session structure (key definitions and so on).

Effect seen: none visible. 762E-7DFF is zero in normal running and holds scratch buffers (78E3 is
an NVR staging buffer, 1:8B1D). The run length depends on session contents, some of which the
host can set (programmed keys); whether it can be steered into the line table at 7E00 or the
register page at 7F00 was not tested. Probably also reachable from Set-Up "Define colors", and
repeated at every palette load once such a table is saved; neither was tested.

## Finding 2: DECRSTS restores unvalidated state, including the page number

`DCS 1 $ p D...D ST` (restore terminal state, the counterpart of the DECRQTSR report
`CSI 1 $ u`) is accepted if it is exactly 338 characters and its checksum is right:
0:4808 stores up to 152h characters at 0B00, 0:4843 checks the count and that
55h + sum(first 336 characters) + last byte == 0. Each byte is two characters, 40h + nibble, low
nibble first. The 168 bytes are then copied into the settings by the tables at 0:474E-47E0
(whole bytes or masked bits) with no range checks.

Byte 107 is the current page number (0DCB; the status line shows it). With it set to 40h, text
sent afterwards (3 bytes per character: colours, attribute, character) was stored at linear
021800-0218EF, which is session 1's own settings structure; the terminal then stopped
answering. With FFh the text went to 03D811.., with 09h to 038000... So a host can make the
terminal write host-chosen bytes over its own variables.

Other bytes with out-of-range effects (value FFh, same test):
- byte 2 (0D02): line table entries become FFh, cell writes go to display context 3 row FFh,
  stores at 0:B212/B220/2:C213 land at 1FFFFF and 021800-0224C4; no answer afterwards.
- byte 1 (0D01): the session window changes (0:829D writes 020DA8 instead of 0225A8); no answer.
- bytes 33/34/49/50 etc. (colour table): trigger finding 1.
- bytes 81-87 are the comm port settings (speed, format), so the line is lost; not a memory bug.
- bytes 0, 4, 9, 89, 90, 101, 162, 163 change where things are stored but stay inside page
  memory or tables whose size was not checked.

Reproduce: `re/scripts/fuzz_cases3.py` builds the blobs (`blob()`), from a report saved with
`serial_test.py ... 'b"\x1b[1$u"'`.

8051 code runs only from ROM, so this is not code injection. What it gives is corruption of
settings and of the saved task stacks kept in RAM (2:D1AD), i.e. hangs, wrong behaviour and
possibly redirected control flow inside the ROM. Not explored further.

## Checked and found bounded

- CSI/DCS parameters: 16 values at 2578 and 2588 (0:833A, 0:8351); extra parameters are dropped.
  Parameter values saturate. Intermediates are not stored beyond a fixed few.
- Answerback 30 bytes (0:77F3), window title 30 (0:7886), icon name 12 (0:78A3), banner 30
  (0:7865), unit id, DECAUPSS, DECRQSS: all stop at their limits.
- UDK: one key is collected in a 255-byte buffer at 1900 and stops there (2:4644); total space is
  accounted. DECPFK/DECPAK key numbers go through a lookup (2:CE08) that rejects unknown keys.
- DECDLD: character number and count are clamped to the 4K font buffer (0:CA9B..); the sixel
  column buffer address is bounded by construction (0:C7C0-C824), extra columns only rotate bits.
- DECDMAC: macros are stored in the two spare bits of each nibble of the font RAM (3:E6F3,
  3:E791), space is accounted (15th 700-byte macro refused), ids above 63 rejected,
  self- and mutually-invoking macros do not recurse.
- DECRSPS: tab stops stay in the 17-byte bitmap (0:5D1A); cursor report values are clamped.
- DECRSTS collector itself is bounded (finding 2 is about what is done with the data).
- Cursor movement, margins, ICH/DCH/IL/DL/ECH/REP with 9999, rectangles with out-of-range
  coordinates and pages, DECSCPP/DECSLPP/DECSNLS with odd values: no crash, no stray writes seen.

## Things that looked like failures but are not

- RIS reboots; CRM (`CSI 3 h`), DECTME 9 and `CSI ? 99 h` change how input is interpreted, so the
  DSR probe goes unanswered.
- DA3 (`CSI = c`) and DECSTUI are followed by DSR answering 3 (malfunction). The harness starts
  from a blank EEPROM; probably the unit id read fails its checksum and sets the NVR error flag.
  Not followed up.

## What a host can do with no bug at all (2026-12-17)

Tried on the same firmware with `regress/vtrun`; `regress/filter.in` has the sequences and
`regress/filter.expected` what came back. None of this needs the findings above.

- Text of the host's choosing sent straight back, with no key pressed:
  `DCS 1 v 6964200D ST ENQ` (DECLANS, then ENQ) sends `id \r`; text written to the screen and
  then `CSI 2 i` (MC, send screen) sends the screen, line ends and all. `CSI ? 2 i`, `CSI 2 ; i`
  and `CSI 2 DEL i` were taken as the same.
- The same hidden in a macro: `DCS 1;0;1 ! z <hex of the above> ST CSI 1 * z`.
- Keys: DECUDK (F6 sends `id\r`), DECPFK (Return sends `id\r`), DECPAK (A types `r`; an empty
  definition makes a key type nothing). Definitions do not survive RIS unless saved in Set-Up.
- DECRQSS with a string it does not know answers nothing: no echo. DECSTUI did not take.
- `CSI 5 SP ~` (DECTME, WYSE 60) and `CSI ? 1 r` (DECPCTERM): the terminal stops answering as a
  VT, and keys send scan codes. `CSI 2 h` (KAM): keys send nothing.

- *Seen:* at VT100 level (`CSI 61 " p`) and in VT52 mode (`CSI ? 2 l`) the firmware drops the
  eighth bit of what it receives: 0x9B `[c` is answered as DA, and 0x85 as ENQ (the answerback
  came back). At level 4 they are CSI and NEL. Inside an escape or control sequence it also
  takes 0xA0-0xFF as 0x20-0x7F at any level (`ESC 0xDB c` and `ESC [ 0xE3` are both answered
  as DA). A filter that passed 0x9B `[2i` as "CSI with final `[`, then text" let send-screen
  and the answerback through; filter.c now sends every C1 control as ESC and a letter, and
  never passes an unfinished sequence that a 0xA0-0xFF byte interrupts.
- *Seen:* `CSI ? 81 h` (DECKPM): keys send position reports (`ESC _ : G0500/C13/C01`), not
  characters. Left out as well.
- *Seen:* parameters do not wrap: `CSI 258 h`, `CSI 65538 h`, `CSI 4294967298 h` do not lock
  the keyboard, nor do `CSI > 2 h`, `CSI 2 SP h`, `CSI 2:1 h` or KAM as a 19th parameter.
  DC3 (XOFF) alone does not stop the keyboard sending.
- A differential test (mutated forms of each sequence above, with mode changes and unfinished
  sequences before them, through the filter and into the firmware, then ENQ, DA and three
  keys): 12000 cases, none got an effect past the filter. The only ones that changed what
  keys sent contained RIS, which is sent on. Not covered by it: DECRSTS/DECCTR (no effect the
  test can see), DECCKD, DECPKA, and the other emulations.

`frontends/x11/filter.c` leaves these and findings 1 and 2 out of what xvt525 sends the
terminal unless it is given -S.

Key definition memory is 971 bytes on this firmware, not the manual's 768 (`CSI + x`). An
Alt definition for a key that types characters costs 14 bytes, for a function key 6.
