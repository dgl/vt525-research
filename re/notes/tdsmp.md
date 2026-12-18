# Sessions and TD/SMP (SSU) on the VT520/VT525

The terminal has four sessions (S1-S4). F4 switches between the ones that are on. How a
session reaches its host is set in Set-Up, Communication, Port select:

- one session per comm port (factory default: S1 = comm1, S2 = comm2, S3 and S4 off), or
- several sessions on the same port. The terminal then multiplexes them over that one line
  with DEC's TD/SMP protocol (Terminal Device/Session Management Protocol; DEC's host program
  for it was SSU). DEC terminal servers spoke it; nothing current does.

`tools/ssumux.py` is a host side for it: it runs a command on a pty for each session.

## Using it

1. Set-Up (F3), Communication, Port select...: in each session's column choose the same port
   (move with the arrow keys, Return selects, Down to OK). Save settings to keep it.
2. Emulator: start the multiplexer first, then MAME (MAME connects to it):

       tools/ssumux.py --listen 2323 -n 4
       ./vt5xx vt525 -rompath roms -window -comm1 null_modem -bitb socket.127.0.0.1:2323

   Real terminal: `tools/ssumux.py --device /dev/ttyUSB0 --baud 9600 -n 4` (untested).
3. F4 cycles through the sessions. `-v` logs the protocol commands.

Speed: three settings have to agree, and a change to one alone leaves the screen frozen or
full of garbage (the firmware keeps running: Set-Up still opens).

- the terminal: Set-Up, Communication, Transmit speed (Receive speed follows it);
- MAME's null modem: Tab menu, Machine Configuration, RX Baud and TX Baud of comm1 (saved in
  `cfg/vt525.cfg`, so it stays changed);
- `ssumux.py --baud`, which only paces output.

*seen* in MAME: all three at 115200, 3000 lines on a session without loss.

### Throughput

*seen* in MAME at real-time speed, everything at 115200, ten full-screen repaints (18.6 KB)
with cursor addressing and no scrolling:

| set-up | characters/s |
|---|---|
| one session, no TD/SMP (`--plain`), XON/XOFF | about 3600 |
| TD/SMP, Transmit rate limit and Fkey rate limit = None | about 2640 |
| TD/SMP, factory rate limits (150 cps) | about 1500 |

Real VT520 (V2.1, 115200, OpenBSD host on the line, 2026-12-16), `ls -l /` (scrolling):
about 330 characters/s with the factory rate limits (grants exactly 200 ms apart, 53-87
bytes), about 2500 with both set to None (grants every 20 ms, 45-60 bytes). The emulator now
gives the same pattern with the limits off: 55-60 bytes every 14-27 ms.

How it works (3:BF20, 3:C919, both run from the main loop on the 50 Hz tick):

- Each session has an input buffer (0A00, fill count 0AFD). On a tick the port's receive
  ring is emptied into the buffer of the selected session until that holds 80 bytes.
- Then credits are granted: if buffer fill + credits still out < 160, the terminal grants
  200 minus that sum. So the host never has more than 200, and in a steady stream gets what
  the parser used in the last tick.
- A host that sends without credits gets "Data overrun occurred on Session" on the status
  line, `0x` (zero credits) and a new start-up. So the host cannot speed this up.
- The credit commands go through the keyboard transmit path and obey that session's rate
  limits (Set-Up, Communication, Transmit rate limit and Fkey rate limit; 150 cps = one
  byte per timer interrupt: 1:2332-2378, 1:24B0, flag 26h.4 from the table at 0:2DD3, limit
  bits in 2C02). The limits are per session; set them to None in every session used.
- Lines that scroll are slower than repaints in place.

Until 2026-12-16 the emulator's tick was three times too slow (see `asic-registers.md`,
Interrupts) and these figures were 1430 and 700.

Interrupt key: Linux leaves about 4 KB of program output in the pty after ^C, and the
multiplexer held more. It now reads little ahead (256 bytes a session) and on an interrupt,
quit or suspend key (when the pty has ISIG set) drops the output from before the key except
its last 512 bytes.

Saving: "Save settings" alone does not survive a restart in the emulator; see
`firmware.md`, Settings in the EEPROM. Use Session, Save settings for all.

`--utf8` translates for programs that write UTF-8 (the terminal has 8-bit sets only): Latin-1
characters become their Latin-1 byte, line drawing becomes DEC Special Graphics sent as
`ESC + 0` (G3 = Special Graphics) then `ESC O c` (single shift 3) per character, other
characters become a look-alike of the same width or `?`, double-width ones `??`. Keyboard
bytes A0-FF are sent to the program as UTF-8. *seen* in MAME: accented letters, a box with
tees and a cross, and the fallbacks draw correctly. Without the option bytes pass unchanged.

The multiplexer probes every two seconds until the terminal answers, so the order of steps 1
and 2 does not matter.

## Protocol

The description in mmastrac's `SSU.md` (github.com/mmastrac/blaze, architecture/SSU.md, taken
from a VT420; a copy of the facts used is in `ssumux.py`) holds for the VT525 V2.1 firmware as
far as it was exercised. Commands are `DC4 opcode parameters FS`; a parameter is its value
plus 40h; session ids are A-D. A literal DC4, XON or XOFF for a session is sent as `DC4 T`,
`DC4 Q`, `DC4 S`.

*seen* in MAME (vt525, V2.1), `->` host to terminal:

    -> !@AD        probe: host disabled, variant 1, 4 sessions
    <- !AAD        terminal enabled, variant 1, 4 sessions
    -> =!a@        report: ok
    -> "A@  "B@ ...  open sessions 1.. (no name)
    <- ="A@ ...    report for each (status line shows "Session opened")
    <- +A&H        200 credits for session 1 (and one per session)
    -> +A" @       credits for the terminal
    -> #A          select session 1; plain data follows
    <- =#A@
    <- #B  data    the terminal selects the session the keyboard is on before sending keys

Differences and details found:

- The terminal does not answer a probe unless at least two sessions share the port. With the
  factory port assignment DC4 and FS are ignored and the rest is text: `!@AD` on the screen
  (*seen* in the emulator; an earlier note here said the bytes were ignored). The X frontend
  therefore probes only while two or more sessions are on comm1, which it reads from the
  sessions' data: +0Bh, low four bits 1 = comm1, 2 = comm2, 0 = none (11h, 12h, 10h, 10h with
  factory settings).
- The terminal does not send a probe by itself when the port assignment is changed; the host
  has to start. It does send `!@AD` repeatedly after it has given up on the link (seen after
  the host overran it), and then expects the whole start-up again.
- XON and XOFF from the terminal can arrive in the middle of a command (`+B XOFF &H`). They
  are link level and must be taken out before the command is parsed.
- Credits: the first grant is 200 per session; later grants come as the terminal works through
  its input (`+D"[` = 91 and so on). A host that sends more than it was granted gets
  `0x` (zero credits) and then the probe again.
- The report for an open request can go missing when several are sent back to back (`="C@`
  was not seen for the third of four). The credits for that session still arrive, so a host
  should take a credit grant as proof that the session is open.
- A burst of 3000 lines on each of four sessions went through without loss with the host
  pacing its output to the line speed.

- Host restart: a terminal that still has sessions from an earlier host answers the probe
  with `!BAD` and refuses open requests with result `c` (`="Ac`; *seen* on a real VT520,
  V2.1). The host has to ask for a restore instead. *seen* in MAME:

      -> !@AB   <- !BAD   -> =!a@   -> ;   <- =;a@
      <- <      -> =<a@
      <- "A@ US US   -> ="A@   (one per session; then credits both ways as usual)
      <- >      -> =>a@

Not exercised: session names, break (`:`), disable
(`/`), query (`?`), DECRPSS/DSR `CSI ? 85 n` session reports, two windows on screen.

## A fault in the firmware: credits written over a session's port settings (2026-12-17)

*seen* in the X frontend with two sessions on Comm1, both rate limits None, session 1 being
sent `CSI ? 3 h` / `CSI ? 3 l` and a clear every second while session 2 had the screen: the
byte at session 1's port data + 2 (CPU 1402h with 7FBF = 5, linear 22C02h) went from 04h to
66h, 6Bh, 86h, 8Ah, A9h ... in different runs. That byte holds the Fkey rate limit (bits
7-6), the word size (bit 5, set = 7 bits) and the transmit rate limit (bits 4-3). Set-Up
then showed Word size 7 bits; "Save settings" would keep it, and at 7 bits the protocol's
commands no longer get through. It happens the same with `-A`, so it is not the frontend
running the terminal fast.

The write is at 3:C9A9, in the routine that gives a session credits (3:C951):

    C977  MOV DPTR,#08D3h ; MOVX A,@DPTR      credits the session has out
    ...
    C989  JC C9A5                             (less than 3Ch in hand: straight to the grant)
    C98D  MOV A,7Eh ; ADD A,#69h ; MOV R1,A ; MOV A,@R1
    C993  JNB ACC.0,C9A3
    C996  MOV DPTR,#1402h ; MOVX A,@DPTR      the port settings
    C99C  ANL A,#18h ; JZ C9A3                transmit rate limit: none?
    C9A0  POP ACC ; RET
    C9A3  POP ACC
    C9A5  CLR C ; MOV A,#C8h ; SUBB A,R3
    C9A9  MOVX @DPTR,A                        200 - what is in the buffer, to ... DPTR

At C9A9 DPTR is 08D3h on every path but the one through C996, where it is 1402h. *inferred*:
the store is meant for 08D3h, and with no transmit rate limit and bit 0 of 69h + session
set it goes to the settings. It goes on doing so until the number stored happens to have
bit 3 or 4 set, which reads as a rate limit and takes the return at C9A0: every value seen
left behind has one of them. What sets bit 0 of 69h + session was not found; the session was
not the one on the screen each time. Not tried on the real VT520, which has the same code.

The core redirects that one store to 08D3h (`vt525_mend()`, V2.1 only), and xvt525 asks for
it unless given `-A`. *seen*: three runs of the above with it, the byte stayed 04h; two with
`-A`, it was written over both times.

The settings byte itself: the frontend read the Fkey rate limit from session + 1502h, which
is a second copy that is cleared when Set-Up is left and filled when it is next entered
(*seen*: 04h -> 00h on leaving, real copy at + 1402h unchanged). It read as None after any
visit to Set-Up. `FW_LIMITS` is now 1402h.

## Display

There is one display memory. A session that is not on screen is only updated in page memory;
when F4 brings it up the firmware repaints the screen from it. *seen*: text typed in S1 is
gone from display memory after F4 and back after a second F4; no gate array register follows
the session on screen. *inferred*: routine 3:57AB, called through 0:10C4, is the test the
drawing code uses for "is this session displayed" (0:C049 returns early when it says no). An earlier
model with one display memory per session was wrong: it blanked the screen whenever the
firmware paged in another session's settings, as Port select does.

## In the X frontend

`xvt525 -m n` is the host side as well (`frontends/x11/mux.c`, a port of `ssumux.py`): n
pseudo-terminals, opened before the process gives up the right to open anything. It probes
every two seconds; until the terminal answers, session 1's program has the line to itself
and a DC4 from the terminal is taken as a command only if `!` follows. *seen*: with
sessions 1 and 2 on comm1, two shells, each on its own pseudo-terminal, F4 going from one
to the other and back with each screen as it was left. Not tried: three or four sessions,
a program ending, the terminal dropping out of the protocol.

Sessions' offsets in memory hold for session 2 as for session 1 (rate limits at 24502h).

Padding: OpenBSD's ksh pads its clear-screen with NULs counted from the speed of the
pseudo-terminal, 640 at 115200. Through the credits, at 2500 characters a second, those took
about 0.3 s (*seen*: prompt back 380 ms after ^L, against under 100 ms with one session). With
`-m` the pseudo-terminals are therefore told 19200 at most; the prompt is then back in about
60 ms.

A session with output waiting and no credits (one the terminal never opened, as with `-m 3`
and two sessions on comm1) must not be polled for reading: that was a busy loop.
