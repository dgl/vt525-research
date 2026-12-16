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
  factory port assignment the probe bytes are ignored.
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

Not exercised: session names, restore after a reconnect (`;` `<` `>`), break (`:`), disable
(`/`), query (`?`), DECRPSS/DSR `CSI ? 85 n` session reports, two windows on screen.

## Display

There is one display memory. A session that is not on screen is only updated in page memory;
when F4 brings it up the firmware repaints the screen from it. *seen*: text typed in S1 is
gone from display memory after F4 and back after a second F4; no gate array register follows
the session on screen. *inferred*: routine 3:57AB, called through 0:10C4, is the test the
drawing code uses for "is this session displayed" (0:C049 returns early when it says no). An earlier
model with one display memory per session was wrong: it blanked the screen whenever the
firmware paged in another session's settings, as Port select does.
