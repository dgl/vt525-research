# VT525 character sets and Unicode

What the V2.1 firmware (ROM 23-011ED-00) shows for every character of every character set
it has, and how Unicode is mapped onto them. Everything here was *seen*: the sets were found
by trying every designator, and the glyph of each character read back from display memory
of the standalone core (`regress/vtrun -a -c`). Nothing is from the manuals except the names
of the sets.

Files:

- `re/scripts/charsets.py vtrun rom > re/notes/charsets.tsv`: asks the terminal; the raw
  result is set, code, font, glyph.
- `core/mkglyphs.py charsets.tsv charsets-unicode.tsv > core/glyphs.h`: names the glyphs;
  `charsets-unicode.tsv` adds the Unicode character of each code and whether it is known
  from the definition of the set (`set`) or only from the glyph being the same as a named
  one (`glyph`).
- `frontends/x11/mkutf8tab.py charsets-unicode.tsv > utf8tab.h`: the table the X frontend
  uses to turn UTF-8 from programs into what the terminal can show.
- `re/scripts/charsets_md.py charsets-unicode.tsv`: prints the tables at the end of this file.

## Which sets there are

Found by sending `ESC ( I F` and `ESC - I F` for every final F from 30h to 7Eh, alone and
after each of the intermediates `! " % & ' $ # *`, and looking for characters that changed
(1422 designators in all):

| Designator | Size | Set |
|---|---|---|
| `B` (and everything not listed) | 94 | ASCII |
| `0` | 94 | DEC Special Graphics |
| `>` | 94 | DEC Technical |
| `<` | 94 | user-preferred supplemental; as shipped the same as ISO Latin-1's upper half |
| `% 5` | 94 | DEC Supplemental (DEC Multinational) |
| `% 0` | 94 | DEC Turkish |
| `" ?` | 94 | DEC Greek |
| `" 4` | 94 | DEC Hebrew |
| `& 4` | 94 | DEC Cyrillic (KOI-7 order) |
| `A` | 96 | ISO Latin-1 supplemental |
| `B` | 96 | ISO Latin-2 supplemental |
| `F` | 96 | ISO Greek supplemental |
| `H` | 96 | ISO Hebrew supplemental |
| `L` | 96 | ISO Cyrillic supplemental |
| `M` | 96 | ISO Latin-5 supplemental |

- An unknown designator is not ignored: it designates ASCII (94) or leaves Latin-1 (96).
- The national replacement sets (`A` United Kingdom, `K` German, `R` French and so on) are
  not designated by these sequences, with DECNRCM (`CSI ? 42 h`) set or reset. They depend
  on the keyboard language chosen in Set-Up and were not looked into; all their characters
  are in ISO Latin-1 anyway.
- 96-character sets go to G1-G3 only (`ESC - F`, `ESC . F`, `ESC / F`); 94-character sets
  to G0-G3 (`ESC ( F` ... `ESC + F`).
- A single shift works with both kinds: after `ESC / L`, `ESC O` followed by 20h-7Fh shows
  the ISO Cyrillic character of A0h-FFh, 20h and 7Fh included.
- A code a set has nothing at shows glyph 1Ah of font 1, a reversed question mark.

### PCTerm mode

`CSI ? 1 ; Ps r` (DECPCTERM) puts the terminal in PCTerm mode with PC character set Ps,
in which codes 01h-FFh are displayed. These still act as controls there and show nothing:
00 05 07 08 09 0A 0B 0C 0D 0E 0F 11 13 18 1A 1B 7F.

| Ps | Set | Compared with Python's codec |
|---|---|---|
| 0, 2, 8-31 | code page 437 | E1 is Greek beta not sharp s, E6 Greek mu not micro, F9 the middle dot of Latin-1 |
| 1 | code page 850 | F2 (double low line) is shown as the equals sign |
| 3 | code page 865 | as 437 |
| 4 | 437 with 86 À, 8F È, 91 Í, 92 Ó, 98 Á, 9B Ò, 9D Ú, 9F Ï and two unnamed glyphs at A9, AA | none matches; probably DEC's "PC Spanish" |
| 5 | code page 860 | 84 is a-diaeresis where 860 has a-tilde; else as 437 |
| 6, 7 | nothing is shown above 7Fh | |

The PC sets cannot be designated in VT mode, so the frontend does not use them: double line
boxes, block elements and the card suits are in the fonts but out of reach of a program
that is not in PCTerm mode, where the keyboard sends scan codes. They are here because
they give names to another 55 glyphs, for copying text off the screen.

## Fonts and glyphs

A character on the screen is a glyph number and, in the low two bits of its attribute byte,
one of three fonts of 256 glyphs (see asic-registers.md, "Fonts"). The firmware loads the
fonts into RAM from the ROM at start. Of the 768, the sets above use 576; 566 of those have a
Unicode name, and with the menu symbols named by hand `core/glyphs.h` names 610.

- Font 0: ISO Latin-1 in 20-7E and A0-FF; line drawing in 14-1F and 80-87; menu symbols
  (boxes, radio buttons, arrows, session icons) in 01-13; accents and a few capitals for
  Latin-2 and MCS in 88-9F.
- Font 1: control pictures in 00-1F; Latin-2, Turkish, Hebrew, Greek; DEC Technical from B6.
- Font 2: Cyrillic in 00-5E; code page 437's symbols, shades, boxes and blocks from 5F.

Glyphs with no name: font 1 E2-E8, the seven pieces of the large summation sign of DEC
Technical (31h-37h), which Unicode has not got; font 2 A2 and A3 (PCTerm set 4, A9 and AA).

Glyphs that stand for different characters in different sets:
space and no-break space (0.20); apostrophe and right quote (0.27); hyphen and horizontal
bar (0.2D); grave and left quote (0.60); middle dot and bullet operator (0.B7); Eth and
D-stroke (0.D0); sharp s and beta (1.B7); micro and mu (1.C1); square root and radical
symbol bottom (1.D4); light shade in code page 437 and the checkerboard of Special
Graphics (2.76). `glyphs.h` gives the first of each pair, so text copied off the screen may
have the wrong one of two characters that look the same.

## Unicode to the terminal

The frontend leaves the terminal in ISO Latin-1 (G0 ASCII, G2 Latin-1 in GR) and sends
U+0000-00FF as they are. A character above that is looked up in `utf8tab.h` and sent with
a single shift, designating its set as G3 first unless the character before left it so:
`ESC / F` `ESC O c` for a 96-character set, `ESC + F` `ESC O c` for a 94-character one.
The sets are tried in this order:

| Set | Characters above U+00FF taken from it |
|---|---|
| DEC Special Graphics | 27 |
| ISO Latin-2 | 57 |
| ISO Greek | 73 |
| ISO Cyrillic | 93 |
| ISO Hebrew | 28 |
| ISO Latin-5 | 4 |
| DEC Technical | 36 |
| DEC Supplemental | 3 (OE, oe, Y-diaeresis) |

That is 321 characters shown exactly, besides the 191 of Latin-1. DEC Turkish, Greek, Hebrew
and Cyrillic have no character the ISO sets lack, and are not used.

Characters no set has are shown from the soft font if they can be (next section). Failing
that they are mapped, in this order:

1. combining marks and format characters (1675) are dropped;
2. 805 to a character a set has: box drawing of any weight or doubling to the single
   lines of Special Graphics; shades to the checkerboard; letters with accents the sets
   lack to the letter without (in whichever set has it); and a list of symbols that look
   alike (long and heavy arrows to the arrows of DEC Technical, N-ary sum and product to
   Sigma and Pi, check mark to the square root, and so on);
3. 1794 to an ASCII or Latin-1 character by Unicode's compatibility decomposition or by a
   list of look-alikes (dashes, quotes, bullets, the euro sign as E);
4. wide characters (East Asian) to two question marks, so that columns stay in step;
5. anything else to one question mark.

Hebrew is shown in the order it is sent; the terminal's right-to-left modes are not used.

*seen* in the X frontend: a line of Polish, Greek, Russian, Hebrew, French, Turkish and
mathematical symbols sent as UTF-8 is displayed with the right glyphs, and selected with
the mouse comes back as the same UTF-8.

## Unicode by way of the soft font

The terminal has one soft font (DECDLD; how the hardware shows it is in
`asic-registers.md`). The X frontend keeps it for itself as a 96-character set named
`SP @`, and uses it as a cache of 96 cells' worth of shapes for characters no built-in set
has. A character in class 2 or 3 above (shown only as something like it), a wide
character, or one not in the table at all, is sent as

    ESC P 1 ; slot ; 1 ; 10 ; 1 ; 2 ; 16 ; 1 { SP @ sixels ESC \     the shape for 80 columns
    ESC P 1 ; slot ; 1 ; 6 ; 2 ; 2 ; 16 ; 1 { SP @ sixels ESC \      and for 132
    ESC / SP @                                                      the set as G3
    ESC O c                                                         c = 20h + slot

with the two loads left out when the slot has the shape already, and the designation when
the character before left the set as G3. A wide character has two slots, the left and
right halves, loaded by one sequence (`sixels ; sixels`) when they are next to each other.

What the firmware was seen to do, that this depends on (V2.1, in the emulator):

- Pe = 1 leaves the other characters of the set alone, and a set of 96 (Pcss = 1) has
  slots 0-95 for codes 20h-7Fh, the first and last included.
- A cell shows the slot's shape as it is now, not as it was when written: redefining a
  slot changes what is on the screen. So a slot cannot be given to another character
  while a cell on the screen uses it.
- There are two forms of the set, 10 pixels wide and 6, and the width of the screen picks
  which is shown. DECCOLM leaves both as they are. The firmware knows which characters
  of each form have been loaded: with the screen at 132 columns, characters given only
  their 10 pixel form were shown at first, but turned into the error sign (font 1 glyph
  1Ah, an ordinary cell and no longer a soft one) when the screen was next written again
  for a later load. Hence both loads, whatever the width is at the time. The exact rule
  was not worked out from the code.
- **Every load is followed by the firmware writing all of the screen again** (the loop at
  5:D9D2-DA66, one cell command a turn), 0.25 s for a load. Twenty loads sent together
  take 5 s to get through. A real VT525 must do the same.
- Loads do not disturb the G3 designation. RIS (`ESC c`) forgets the set: designating
  `SP @` afterwards does nothing, and the single shift gives a character of the set that
  was G3 before. The terminal takes no notice of what it is sent for a second or two
  after RIS.

How slots are managed (`frontends/x11/soft.c`):

- Lines (U+2500-257F), blocks and shades (U+2580-259F), Braille (U+2800-28FF) and sextants
  (U+1FB00-1FB3B) are drawn by rule so that they meet across cells and meet the
  terminal's own lines: its line drawing strokes are at columns 4-5 and row 8 of the
  10x16 cell, column 2 and row 7 of the 6x16 one. Everything else is drawn by FreeType
  from the first font fontconfig lists for "monospace" that has the character and is not
  in colour, in a process that has no other job (pledged "stdio rpath" on OpenBSD).
- A free slot is used if there is one. Otherwise the screen is read (cells with a soft
  font page; slot = block x 48 + offset, offsets as in `asic-registers.md`) and a slot no
  cell shows is taken.
- The frontend is ahead of the terminal: a character it has sent may not be on the
  screen yet, and a clear of the screen may not have happened yet. The core counts the
  times the firmware is found in a waiting loop with nothing unread on any port
  (`vt525_idles`). A slot is not taken until that count has moved since the terminal was
  given the last use of it; and before giving up on a character for want of a slot,
  translation stops until the count moves, then looks at the screen again. Output from
  the program is translated 32 bytes at a time for the same reason.
- Bytes of a load are given to the terminal as fast as it takes them, not at the speed of
  the line, and the terminal is run 0.6 s ahead of time for each load so that the
  redrawing is not waited for.
- Selected text gets the character back from the slot table.
- `ESC c`, or a device control string from the program (which may be a soft font of its
  own), marks every slot as needing its shape sent again.

Sessions (`-m`), *seen* in the X frontend on Linux with two sessions on Comm1 (2026-12-17):

- The font is one for all sessions, but a session that has not loaded a character itself
  cannot use it: with shapes loaded from session 1 only, `ESC / SP @` in session 2 did
  nothing, and `ESC O` and a code showed the Latin-1 character that was G3 before. So each
  session loads what it uses (same slot, same shape), and a slot records which sessions
  have. Whether one load in a session would do for the whole set was not tried.
- A session that is not on the screen is only in page memory, so a slot's use cannot be
  told from the screen. Page memory is at linear 50000h-6FFFFh on V2.1, in every 32K page 82
  rows of 132 cells from offset 2, a cell being colours, attribute, character; a soft
  character has 3 in bits 0-1 of the attribute and its code (20h + slot) as the character
  (*seen*: `70 03 20`, `70 03 52` for slots 0 and 50 at 6648Dh on, session 1 line 1). The
  pool was the same with one session and with two. `vt525_soft_used()` reads all of it, rows
  that belong to no page included, which can only keep a slot longer than needed. This also
  covers lines of a page that are not on the screen, which the screen alone did not.
- With session 2 holding 18 slots and not showing, session 1 was sent 150 other characters,
  50 a screen: all were shown, and session 2's were as they had been when it was brought
  back. Idle, 60 ms of CPU in 10 s.
- Not tried: three and four sessions, 132 columns, sessions with different numbers of lines
  (shapes are for one height of cell, that of the screen showing).

*seen* in the X frontend on Linux and OpenBSD: single, heavy, double and mixed boxes join
up; block elements, shades, Braille; check mark, star, card suits and others from DejaVu;
Chinese characters two cells wide; the same in 132 columns; 160 different characters
written a screen at a time, each screen right; selected text comes back as the characters
sent. With only a colour emoji font installed, emoji are question marks.

Not handled: Set-Up actions that clear the soft font (the frontend does not know), and
36 or 48 lines a screen beyond sending shapes of the right height (not tried).

## The sets

Rows are the low four bits of the code and columns the high four; for the 96-character
sets the code is the one in GL (add 80h for GR). A character in brackets is known only
from its glyph; `.` is a blank; `-` is the sign for no character; `f.GG` is an unnamed glyph.

### DEC Special Graphics, `ESC ( 0`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 |  | 0 | @ | P | ◆ | ⎻ |
| x1 | ! | 1 | A | Q | ▒ | ─ |
| x2 | " | 2 | B | R | ␉ | ⎼ |
| x3 | \# | 3 | C | S | ␌ | ⎽ |
| x4 | $ | 4 | D | T | ␍ | ├ |
| x5 | % | 5 | E | U | ␊ | ┤ |
| x6 | & | 6 | F | V | ° | ┴ |
| x7 | ' | 7 | G | W | ± | ┬ |
| x8 | ( | 8 | H | X | ␤ | │ |
| x9 | ) | 9 | I | Y | ␋ | ≤ |
| xA | \* | : | J | Z | ┘ | ≥ |
| xB | + | ; | K | \[ | ┐ | π |
| xC | , | \< | L | \\ | ┌ | ≠ |
| xD | - | = | M | \] | └ | £ |
| xE | . | \> | N | ^ | ┼ | · |
| xF | / | ? | O | . | ⎺ |  |

### DEC Technical, `ESC ( >`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 |  | ⎬ | ∴ | Π | ¬ | π |
| x1 | ⎷ | 1.E2 | ∝ | Ψ | α | ψ |
| x2 | ┌ | 1.E3 | ∞ | - | β | ρ |
| x3 | ─ | 1.E4 | ÷ | Σ | χ | σ |
| x4 | ⌠ | 1.E5 | Δ | - | δ | τ |
| x5 | ⌡ | 1.E6 | ∇ | - | ε | - |
| x6 | │ | 1.E7 | Φ | √ | φ | ƒ |
| x7 | ⎡ | 1.E8 | Γ | Ω | γ | ω |
| x8 | ⎣ | - | ∼ | Ξ | η | ξ |
| x9 | ⎤ | - | ≃ | Υ | ι | υ |
| xA | ⎦ | - | Θ | ⊂ | θ | ζ |
| xB | ⎛ | - | × | ⊃ | κ | ← |
| xC | ⎝ | ≤ | Λ | ∩ | λ | ↑ |
| xD | ⎞ | ≠ | ⇔ | ∪ | - | → |
| xE | ⎠ | ≥ | ⇒ | ∧ | ν | ↓ |
| xF | ⎨ | ∫ | ≡ | ∨ | ∂ |  |

### DEC Supplemental (Multinational), `ESC ( % 5`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 |  | ° | À | - | à | - |
| x1 | ¡ | ± | Á | Ñ | á | ñ |
| x2 | ¢ | ² | Â | Ò | â | ò |
| x3 | £ | ³ | Ã | Ó | ã | ó |
| x4 | - | - | Ä | Ô | ä | ô |
| x5 | ¥ | µ | Å | Õ | å | õ |
| x6 | - | ¶ | Æ | Ö | æ | ö |
| x7 | § | · | Ç | Œ | ç | œ |
| x8 | ¤ | - | È | Ø | è | ø |
| x9 | © | ¹ | É | Ù | é | ù |
| xA | ª | º | Ê | Ú | ê | ú |
| xB | « | » | Ë | Û | ë | û |
| xC | - | ¼ | Ì | Ü | ì | ü |
| xD | - | ½ | Í | Ÿ | í | ÿ |
| xE | - | - | Î | - | î | - |
| xF | - | ¿ | Ï | ß | ï |  |

### User-preferred supplemental as shipped, `ESC ( <`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 |  | (°) | (À) | (Ð) | (à) | (ð) |
| x1 | (¡) | (±) | (Á) | (Ñ) | (á) | (ñ) |
| x2 | (¢) | (²) | (Â) | (Ò) | (â) | (ò) |
| x3 | (£) | (³) | (Ã) | (Ó) | (ã) | (ó) |
| x4 | (¤) | (´) | (Ä) | (Ô) | (ä) | (ô) |
| x5 | (¥) | (µ) | (Å) | (Õ) | (å) | (õ) |
| x6 | (¦) | (¶) | (Æ) | (Ö) | (æ) | (ö) |
| x7 | (§) | (·) | (Ç) | (×) | (ç) | (÷) |
| x8 | (¨) | (¸) | (È) | (Ø) | (è) | (ø) |
| x9 | (©) | (¹) | (É) | (Ù) | (é) | (ù) |
| xA | (ª) | (º) | (Ê) | (Ú) | (ê) | (ú) |
| xB | («) | (») | (Ë) | (Û) | (ë) | (û) |
| xC | (¬) | (¼) | (Ì) | (Ü) | (ì) | (ü) |
| xD | (SHY) | (½) | (Í) | (Ý) | (í) | (ý) |
| xE | (®) | (¾) | (Î) | (Þ) | (î) | (þ) |
| xF | (¯) | (¿) | (Ï) | (ß) | (ï) |  |

### DEC Turkish, `ESC ( % 0`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 |  | (°) | (À) | (Ğ) | (à) | (ğ) |
| x1 | (¡) | (±) | (Á) | (Ñ) | (á) | (ñ) |
| x2 | (¢) | (²) | (Â) | (Ò) | (â) | (ò) |
| x3 | (£) | (³) | (Ã) | (Ó) | (ã) | (ó) |
| x4 | - | - | (Ä) | (Ô) | (ä) | (ô) |
| x5 | (¥) | (µ) | (Å) | (Õ) | (å) | (õ) |
| x6 | - | (¶) | (Æ) | (Ö) | (æ) | (ö) |
| x7 | (§) | (·) | (Ç) | (Œ) | (ç) | (œ) |
| x8 | (¤) | - | (È) | (Ø) | (è) | (ø) |
| x9 | (©) | (¹) | (É) | (Ù) | (é) | (ù) |
| xA | (ª) | (º) | (Ê) | (Ú) | (ê) | (ú) |
| xB | («) | (») | (Ë) | (Û) | (ë) | (û) |
| xC | - | (¼) | (Ì) | (Ü) | (ì) | (ü) |
| xD | - | (½) | (Í) | (Ÿ) | (í) | (ÿ) |
| xE | (İ) | (ı) | (Î) | (Ş) | (î) | (ş) |
| xF | - | (¿) | (Ï) | (ß) | (ï) |  |

### DEC Greek, `ESC ( " ?`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 |  | (°) | (ϊ) | - | (ϋ) | - |
| x1 | (¡) | (±) | (Α) | (Π) | (α) | (π) |
| x2 | (¢) | (²) | (Β) | (Ρ) | (β) | (ρ) |
| x3 | (£) | (³) | (Γ) | (Σ) | (γ) | (σ) |
| x4 | - | - | (Δ) | (Τ) | (δ) | (τ) |
| x5 | (¥) | (µ) | (Ε) | (Υ) | (ε) | (υ) |
| x6 | - | (¶) | (Ζ) | (Φ) | (ζ) | (φ) |
| x7 | (§) | (·) | (Η) | (Χ) | (η) | (χ) |
| x8 | (¤) | - | (Θ) | (Ψ) | (θ) | (ψ) |
| x9 | (©) | (¹) | (Ι) | (Ω) | (ι) | (ω) |
| xA | (ª) | (º) | (Κ) | (ά) | (κ) | (ς) |
| xB | («) | (») | (Λ) | (έ) | (λ) | (ύ) |
| xC | - | (¼) | (Μ) | (ή) | (μ) | (ώ) |
| xD | - | (½) | (Ν) | (ί) | (ν) | (΄) |
| xE | - | - | (Ξ) | - | (ξ) | - |
| xF | - | (¿) | (Ο) | (ό) | (ο) |  |

### DEC Hebrew, `ESC ( " 4`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 |  | (°) | - | - | (א) | (נ) |
| x1 | (¡) | (±) | - | - | (ב) | (ס) |
| x2 | (¢) | (²) | - | - | (ג) | (ע) |
| x3 | (£) | (³) | - | - | (ד) | (ף) |
| x4 | - | - | - | - | (ה) | (פ) |
| x5 | (¥) | (µ) | - | - | (ו) | (ץ) |
| x6 | - | (¶) | - | - | (ז) | (צ) |
| x7 | (§) | (·) | - | - | (ח) | (ק) |
| x8 | (¤) | - | - | - | (ט) | (ר) |
| x9 | (©) | (¹) | - | - | (י) | (ש) |
| xA | (ª) | (º) | - | - | (ך) | (ת) |
| xB | («) | (») | - | - | (כ) | - |
| xC | - | (¼) | - | - | (ל) | - |
| xD | - | (½) | - | - | (ם) | - |
| xE | - | - | - | - | (מ) | - |
| xF | - | (¿) | - | - | (ן) |  |

### DEC Cyrillic, `ESC ( & 4`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 |  | - | (ю) | (п) | (Ю) | (П) |
| x1 | - | - | (а) | (я) | (А) | (Я) |
| x2 | - | - | (б) | (р) | (Б) | (Р) |
| x3 | - | - | (ц) | (с) | (Ц) | (С) |
| x4 | - | - | (д) | (т) | (Д) | (Т) |
| x5 | - | - | (е) | (у) | (Е) | (У) |
| x6 | - | - | (ф) | (ж) | (Ф) | (Ж) |
| x7 | - | - | (г) | (в) | (Г) | (В) |
| x8 | - | - | (х) | (ь) | (Х) | (Ь) |
| x9 | - | - | (и) | (ы) | (И) | (Ы) |
| xA | - | - | (й) | (з) | (Й) | (З) |
| xB | - | - | (к) | (ш) | (К) | (Ш) |
| xC | - | - | (л) | (э) | (Л) | (Э) |
| xD | - | - | (м) | (щ) | (М) | (Щ) |
| xE | - | - | (н) | (ч) | (Н) | (Ч) |
| xF | - | - | (о) | (ъ) | (О) |  |

### ISO Latin-1 supplemental, `ESC - A`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 | . | ° | À | Ð | à | ð |
| x1 | ¡ | ± | Á | Ñ | á | ñ |
| x2 | ¢ | ² | Â | Ò | â | ò |
| x3 | £ | ³ | Ã | Ó | ã | ó |
| x4 | ¤ | ´ | Ä | Ô | ä | ô |
| x5 | ¥ | µ | Å | Õ | å | õ |
| x6 | ¦ | ¶ | Æ | Ö | æ | ö |
| x7 | § | · | Ç | × | ç | ÷ |
| x8 | ¨ | ¸ | È | Ø | è | ø |
| x9 | © | ¹ | É | Ù | é | ù |
| xA | ª | º | Ê | Ú | ê | ú |
| xB | « | » | Ë | Û | ë | û |
| xC | ¬ | ¼ | Ì | Ü | ì | ü |
| xD | SHY | ½ | Í | Ý | í | ý |
| xE | ® | ¾ | Î | Þ | î | þ |
| xF | ¯ | ¿ | Ï | ß | ï | ÿ |

### ISO Latin-2 supplemental, `ESC - B`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 | . | ° | Ŕ | Đ | ŕ | đ |
| x1 | Ą | ą | Á | Ń | á | ń |
| x2 | ˘ | ˛ | Â | Ň | â | ň |
| x3 | Ł | ł | Ă | Ó | ă | ó |
| x4 | ¤ | ´ | Ä | Ô | ä | ô |
| x5 | Ľ | ľ | Ĺ | Ő | ĺ | ő |
| x6 | Ś | ś | Ć | Ö | ć | ö |
| x7 | § | ˇ | Ç | × | ç | ÷ |
| x8 | ¨ | ¸ | Č | Ř | č | ř |
| x9 | Š | š | É | Ů | é | ů |
| xA | Ş | ş | Ę | Ú | ę | ú |
| xB | Ť | ť | Ë | Ű | ë | ű |
| xC | Ź | ź | Ě | Ü | ě | ü |
| xD | SHY | ˝ | Í | Ý | í | ý |
| xE | Ž | ž | Î | Ţ | î | ţ |
| xF | Ż | ż | Ď | ß | ď | ˙ |

### ISO Greek supplemental, `ESC - F`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 | . | ° | ΐ | Π | ΰ | π |
| x1 | ‘ | ± | Α | Ρ | α | ρ |
| x2 | ’ | ² | Β | - | β | ς |
| x3 | £ | ³ | Γ | Σ | γ | σ |
| x4 | - | ΄ | Δ | Τ | δ | τ |
| x5 | - | ΅ | Ε | Υ | ε | υ |
| x6 | ¦ | Ά | Ζ | Φ | ζ | φ |
| x7 | § | · | Η | Χ | η | χ |
| x8 | ¨ | Έ | Θ | Ψ | θ | ψ |
| x9 | © | Ή | Ι | Ω | ι | ω |
| xA | - | Ί | Κ | Ϊ | κ | ϊ |
| xB | « | » | Λ | Ϋ | λ | ϋ |
| xC | ¬ | Ό | Μ | ά | μ | ό |
| xD | SHY | ½ | Ν | έ | ν | ύ |
| xE | - | Ύ | Ξ | ή | ξ | ώ |
| xF | ― | Ώ | Ο | ί | ο | - |

### ISO Hebrew supplemental, `ESC - H`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 | . | ° | - | - | א | נ |
| x1 | - | ± | - | - | ב | ס |
| x2 | ¢ | ² | - | - | ג | ע |
| x3 | £ | ³ | - | - | ד | ף |
| x4 | ¤ | ´ | - | - | ה | פ |
| x5 | ¥ | µ | - | - | ו | ץ |
| x6 | ¦ | ¶ | - | - | ז | צ |
| x7 | § | · | - | - | ח | ק |
| x8 | ¨ | ¸ | - | - | ט | ר |
| x9 | © | ¹ | - | - | י | ש |
| xA | × | ÷ | - | - | ך | ת |
| xB | « | » | - | - | כ | - |
| xC | ¬ | ¼ | - | - | ל | - |
| xD | SHY | ½ | - | - | ם | - |
| xE | ® | ¾ | - | - | מ | - |
| xF | ¯ | - | - | ‗ | ן | - |

### ISO Cyrillic supplemental, `ESC - L`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 | . | А | Р | а | р | № |
| x1 | Ё | Б | С | б | с | ё |
| x2 | Ђ | В | Т | в | т | ђ |
| x3 | Ѓ | Г | У | г | у | ѓ |
| x4 | Є | Д | Ф | д | ф | є |
| x5 | Ѕ | Е | Х | е | х | ѕ |
| x6 | І | Ж | Ц | ж | ц | і |
| x7 | Ї | З | Ч | з | ч | ї |
| x8 | Ј | И | Ш | и | ш | ј |
| x9 | Љ | Й | Щ | й | щ | љ |
| xA | Њ | К | Ъ | к | ъ | њ |
| xB | Ћ | Л | Ы | л | ы | ћ |
| xC | Ќ | М | Ь | м | ь | ќ |
| xD | SHY | Н | Э | н | э | § |
| xE | Ў | О | Ю | о | ю | ў |
| xF | Џ | П | Я | п | я | џ |

### ISO Latin-5 supplemental, `ESC - M`

| | 2x | 3x | 4x | 5x | 6x | 7x |
|---|---|---|---|---|---|---|
| x0 | . | ° | À | Ğ | à | ğ |
| x1 | ¡ | ± | Á | Ñ | á | ñ |
| x2 | ¢ | ² | Â | Ò | â | ò |
| x3 | £ | ³ | Ã | Ó | ã | ó |
| x4 | ¤ | ´ | Ä | Ô | ä | ô |
| x5 | ¥ | µ | Å | Õ | å | õ |
| x6 | ¦ | ¶ | Æ | Ö | æ | ö |
| x7 | § | · | Ç | × | ç | ÷ |
| x8 | ¨ | ¸ | È | Ø | è | ø |
| x9 | © | ¹ | É | Ù | é | ù |
| xA | ª | º | Ê | Ú | ê | ú |
| xB | « | » | Ë | Û | ë | û |
| xC | ¬ | ¼ | Ì | Ü | ì | ü |
| xD | SHY | ½ | Í | İ | í | ı |
| xE | ® | ¾ | Î | Ş | î | ş |
| xF | ¯ | ¿ | Ï | ß | ï | ÿ |

### PCTerm set 0 (and 2, 8-31): code page 437

| | 0x | 1x | 2x | 3x | 4x | 5x | 6x | 7x | 8x | 9x | Ax | Bx | Cx | Dx | Ex | Fx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x0 |  | ► | . | 0 | @ | P | \` | p | Ç | É | á | (▒) | └ | ╨ | α | ≡ |
| x1 | ☺ |  | ! | 1 | A | Q | a | q | ü | æ | í | ▒ | ┴ | ╤ | (β) | ± |
| x2 | ☻ | ↕ | " | 2 | B | R | b | r | é | Æ | ó | ▓ | ┬ | ╥ | Γ | ≥ |
| x3 | ♥ |  | \# | 3 | C | S | c | s | â | ô | ú | │ | ├ | ╙ | π | ≤ |
| x4 | ♦ | ¶ | $ | 4 | D | T | d | t | ä | ö | ñ | ┤ | ─ | ╘ | Σ | ⌠ |
| x5 |  | § | % | 5 | E | U | e | u | à | ò | Ñ | ╡ | ┼ | ╒ | σ | ⌡ |
| x6 | ♠ | ▬ | & | 6 | F | V | f | v | å | û | ª | ╢ | ╞ | ╓ | (μ) | ÷ |
| x7 |  | ↨ | ' | 7 | G | W | g | w | ç | ù | º | ╖ | ╟ | ╫ | τ | ≈ |
| x8 |  |  | ( | 8 | H | X | h | x | ê | ÿ | ¿ | ╕ | ╚ | ╪ | Φ | ° |
| x9 |  | ↓ | ) | 9 | I | Y | i | y | ë | Ö | ⌐ | ╣ | ╔ | ┘ | Θ | (·) |
| xA |  |  | \* | : | J | Z | j | z | è | Ü | ¬ | ║ | ╩ | ┌ | Ω | · |
| xB |  |  | + | ; | K | \[ | k | { | ï | ¢ | ½ | ╗ | ╦ | █ | δ | (⎷) |
| xC |  | ∟ | , | \< | L | \\ | l | \| | î | £ | ¼ | ╝ | ╠ | ▄ | ∞ | ⁿ |
| xD |  | ↔ | - | = | M | \] | m | } | ì | ¥ | ¡ | ╜ | ═ | ▌ | φ | ² |
| xE |  | ▲ | . | \> | N | ^ | n | \~ | Ä | ₧ | « | ╛ | ╬ | ▐ | ε | ■ |
| xF |  | ▼ | / | ? | O | \_ | o |  | Å | ƒ | » | ┐ | ╧ | ▀ | ∩ | (.) |

### PCTerm set 1: code page 850

| | 0x | 1x | 2x | 3x | 4x | 5x | 6x | 7x | 8x | 9x | Ax | Bx | Cx | Dx | Ex | Fx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x0 |  | ► | . | 0 | @ | P | \` | p | Ç | É | á | (▒) | └ | ð | Ó | SHY |
| x1 | ☺ |  | ! | 1 | A | Q | a | q | ü | æ | í | ▒ | ┴ | Ð | ß | ± |
| x2 | ☻ | ↕ | " | 2 | B | R | b | r | é | Æ | ó | ▓ | ┬ | Ê | Ô | (=) |
| x3 | ♥ |  | \# | 3 | C | S | c | s | â | ô | ú | │ | ├ | Ë | Ò | ¾ |
| x4 | ♦ | ¶ | $ | 4 | D | T | d | t | ä | ö | ñ | ┤ | ─ | È | õ | ¶ |
| x5 |  | § | % | 5 | E | U | e | u | à | ò | Ñ | Á | ┼ | ı | Õ | § |
| x6 | ♠ | ▬ | & | 6 | F | V | f | v | å | û | ª | Â | ã | Í | µ | ÷ |
| x7 |  | ↨ | ' | 7 | G | W | g | w | ç | ù | º | À | Ã | Î | þ | ¸ |
| x8 |  |  | ( | 8 | H | X | h | x | ê | ÿ | ¿ | © | ╚ | Ï | Þ | ° |
| x9 |  | ↓ | ) | 9 | I | Y | i | y | ë | Ö | ® | ╣ | ╔ | ┘ | Ú | ¨ |
| xA |  |  | \* | : | J | Z | j | z | è | Ü | ¬ | ║ | ╩ | ┌ | Û | · |
| xB |  |  | + | ; | K | \[ | k | { | ï | ø | ½ | ╗ | ╦ | █ | Ù | ¹ |
| xC |  | ∟ | , | \< | L | \\ | l | \| | î | £ | ¼ | ╝ | ╠ | ▄ | ý | ³ |
| xD |  | ↔ | - | = | M | \] | m | } | ì | Ø | ¡ | ¢ | ═ | ¦ | Ý | ² |
| xE |  | ▲ | . | \> | N | ^ | n | \~ | Ä | × | « | ¥ | ╬ | Ì | ¯ | ■ |
| xF |  | ▼ | / | ? | O | \_ | o |  | Å | ƒ | » | ┐ | ¤ | ▀ | ´ | (.) |

### PCTerm set 3: code page 865

| | 0x | 1x | 2x | 3x | 4x | 5x | 6x | 7x | 8x | 9x | Ax | Bx | Cx | Dx | Ex | Fx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x0 |  | ► | . | 0 | @ | P | \` | p | Ç | É | á | (▒) | └ | ╨ | α | ≡ |
| x1 | ☺ |  | ! | 1 | A | Q | a | q | ü | æ | í | ▒ | ┴ | ╤ | (β) | ± |
| x2 | ☻ | ↕ | " | 2 | B | R | b | r | é | Æ | ó | ▓ | ┬ | ╥ | Γ | ≥ |
| x3 | ♥ |  | \# | 3 | C | S | c | s | â | ô | ú | │ | ├ | ╙ | π | ≤ |
| x4 | ♦ | ¶ | $ | 4 | D | T | d | t | ä | ö | ñ | ┤ | ─ | ╘ | Σ | ⌠ |
| x5 |  | § | % | 5 | E | U | e | u | à | ò | Ñ | ╡ | ┼ | ╒ | σ | ⌡ |
| x6 | ♠ | ▬ | & | 6 | F | V | f | v | å | û | ª | ╢ | ╞ | ╓ | (μ) | ÷ |
| x7 |  | ↨ | ' | 7 | G | W | g | w | ç | ù | º | ╖ | ╟ | ╫ | τ | ≈ |
| x8 |  |  | ( | 8 | H | X | h | x | ê | ÿ | ¿ | ╕ | ╚ | ╪ | Φ | ° |
| x9 |  | ↓ | ) | 9 | I | Y | i | y | ë | Ö | ⌐ | ╣ | ╔ | ┘ | Θ | (·) |
| xA |  |  | \* | : | J | Z | j | z | è | Ü | ¬ | ║ | ╩ | ┌ | Ω | · |
| xB |  |  | + | ; | K | \[ | k | { | ï | ø | ½ | ╗ | ╦ | █ | δ | (⎷) |
| xC |  | ∟ | , | \< | L | \\ | l | \| | î | £ | ¼ | ╝ | ╠ | ▄ | ∞ | ⁿ |
| xD |  | ↔ | - | = | M | \] | m | } | ì | Ø | ¡ | ╜ | ═ | ▌ | φ | ² |
| xE |  | ▲ | . | \> | N | ^ | n | \~ | Ä | ₧ | « | ╛ | ╬ | ▐ | ε | ■ |
| xF |  | ▼ | / | ? | O | \_ | o |  | Å | ƒ | ¤ | ┐ | ╧ | ▀ | ∩ | (.) |

### PCTerm set 4: code page 437 with Spanish and Catalan capitals

| | 0x | 1x | 2x | 3x | 4x | 5x | 6x | 7x | 8x | 9x | Ax | Bx | Cx | Dx | Ex | Fx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x0 |  | (►) | (.) | (0) | (@) | (P) | (\`) | (p) | (Ç) | (É) | (á) | (▒) | (└) | (╨) | (α) | (≡) |
| x1 | (☺) |  | (!) | (1) | (A) | (Q) | (a) | (q) | (ü) | (Í) | (í) | (▒) | (┴) | (╤) | (β) | (±) |
| x2 | (☻) | (↕) | (") | (2) | (B) | (R) | (b) | (r) | (é) | (Ó) | (ó) | (▓) | (┬) | (╥) | (Γ) | (≥) |
| x3 | (♥) |  | (\#) | (3) | (C) | (S) | (c) | (s) | (â) | (ô) | (ú) | (│) | (├) | (╙) | (π) | (≤) |
| x4 | (♦) | (¶) | ($) | (4) | (D) | (T) | (d) | (t) | (ä) | (ö) | (ñ) | (┤) | (─) | (╘) | (Σ) | (⌠) |
| x5 |  | (§) | (%) | (5) | (E) | (U) | (e) | (u) | (à) | (ò) | (Ñ) | (╡) | (┼) | (╒) | (σ) | (⌡) |
| x6 | (♠) | (▬) | (&) | (6) | (F) | (V) | (f) | (v) | (À) | (û) | (ª) | (╢) | (╞) | (╓) | (μ) | (÷) |
| x7 |  | (↨) | (') | (7) | (G) | (W) | (g) | (w) | (ç) | (ù) | (º) | (╖) | (╟) | (╫) | (τ) | (≈) |
| x8 |  |  | (() | (8) | (H) | (X) | (h) | (x) | (ê) | (Á) | (¿) | (╕) | (╚) | (╪) | (Φ) | (°) |
| x9 |  | (↓) | ()) | (9) | (I) | (Y) | (i) | (y) | (ë) | (Ö) | 2.A2 | (╣) | (╔) | (┘) | (Θ) | (·) |
| xA |  |  | (\*) | (:) | (J) | (Z) | (j) | (z) | (è) | (Ü) | 2.A3 | (║) | (╩) | (┌) | (Ω) | (·) |
| xB |  |  | (+) | (;) | (K) | (\[) | (k) | ({) | (ï) | (Ò) | (½) | (╗) | (╦) | (█) | (δ) | (⎷) |
| xC |  | (∟) | (,) | (\<) | (L) | (\\) | (l) | (\|) | (î) | (£) | (¼) | (╝) | (╠) | (▄) | (∞) | (ⁿ) |
| xD |  | (↔) | (-) | (=) | (M) | (\]) | (m) | (}) | (ì) | (Ú) | (¡) | (╜) | (═) | (▌) | (φ) | (²) |
| xE |  | (▲) | (.) | (\>) | (N) | (^) | (n) | (\~) | (Ä) | (₧) | («) | (╛) | (╬) | (▐) | (ε) | (■) |
| xF |  | (▼) | (/) | (?) | (O) | (\_) | (o) |  | (È) | (Ï) | (») | (┐) | (╧) | (▀) | (∩) | (.) |

### PCTerm set 5: code page 860

| | 0x | 1x | 2x | 3x | 4x | 5x | 6x | 7x | 8x | 9x | Ax | Bx | Cx | Dx | Ex | Fx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x0 |  | ► | . | 0 | @ | P | \` | p | Ç | É | á | (▒) | └ | ╨ | α | ≡ |
| x1 | ☺ |  | ! | 1 | A | Q | a | q | ü | À | í | ▒ | ┴ | ╤ | (β) | ± |
| x2 | ☻ | ↕ | " | 2 | B | R | b | r | é | È | ó | ▓ | ┬ | ╥ | Γ | ≥ |
| x3 | ♥ |  | \# | 3 | C | S | c | s | â | ô | ú | │ | ├ | ╙ | π | ≤ |
| x4 | ♦ | ¶ | $ | 4 | D | T | d | t | (ä) | õ | ñ | ┤ | ─ | ╘ | Σ | ⌠ |
| x5 |  | § | % | 5 | E | U | e | u | à | ò | Ñ | ╡ | ┼ | ╒ | σ | ⌡ |
| x6 | ♠ | ▬ | & | 6 | F | V | f | v | Á | Ú | ª | ╢ | ╞ | ╓ | (μ) | ÷ |
| x7 |  | ↨ | ' | 7 | G | W | g | w | ç | ù | º | ╖ | ╟ | ╫ | τ | ≈ |
| x8 |  |  | ( | 8 | H | X | h | x | ê | Ì | ¿ | ╕ | ╚ | ╪ | Φ | ° |
| x9 |  | ↓ | ) | 9 | I | Y | i | y | Ê | Õ | Ò | ╣ | ╔ | ┘ | Θ | (·) |
| xA |  |  | \* | : | J | Z | j | z | è | Ü | ¬ | ║ | ╩ | ┌ | Ω | · |
| xB |  |  | + | ; | K | \[ | k | { | Í | ¢ | ½ | ╗ | ╦ | █ | δ | (⎷) |
| xC |  | ∟ | , | \< | L | \\ | l | \| | Ô | £ | ¼ | ╝ | ╠ | ▄ | ∞ | ⁿ |
| xD |  | ↔ | - | = | M | \] | m | } | ì | Ù | ¡ | ╜ | ═ | ▌ | φ | ² |
| xE |  | ▲ | . | \> | N | ^ | n | \~ | Ã | ₧ | « | ╛ | ╬ | ▐ | ε | ■ |
| xF |  | ▼ | / | ? | O | \_ | o |  | Â | Ó | » | ┐ | ╧ | ▀ | ∩ | (.) |

