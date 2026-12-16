# First sweep: lengths, counts and out-of-range numbers in the places a parser usually trusts.
E = b'\x1b'
CSI = E + b'['
DCS = E + b'P'
OSC = E + b']'
ST = E + b'\\'

def hexs(b):
    return b''.join(b'%02X' % c for c in b)

CASES = [
    ('baseline text', b'hello\r\n'),
    # --- CSI parser ---
    ('csi 40 params', CSI + b';'.join([b'1'] * 40) + b'm'),
    ('csi 300 params', CSI + b';'.join([b'1'] * 300) + b'm'),
    ('csi 300 empty params', CSI + b';' * 300 + b'H'),
    ('csi huge number', CSI + b'9' * 40 + b';' + b'9' * 40 + b'H'),
    ('csi 65535/65536 params', CSI + b'65535;65536H' + CSI + b'32767;32768H' + CSI + b'255;256H'),
    ('csi 50 intermediates', CSI + b'1' + b'$' * 50 + b'x'),
    ('csi 300 private markers', CSI + b'?' * 300 + b'h'),
    ('esc 300 intermediates', E + b'(' * 300 + b'B'),
    ('sgr 300 distinct', CSI + b';'.join(b'%d' % (i % 108) for i in range(300)) + b'm' + CSI + b'0m'),
    ('modes 0-300 set', b''.join(CSI + b'?%dh' % i for i in (list(range(0, 120)) ) ) + CSI + b'!p'),
    ('modes ansi 0-40 set', b''.join(CSI + b'%dh' % i for i in range(0, 41) if i not in (2, 12)) + CSI + b'!p' + CSI + b'12h'),
    # --- cursor and margins ---
    ('cup out of range', CSI + b'999;999H' + b'X' * 10 + CSI + b'0;0H' + CSI + b'255;255H' + CSI + b'256;256HX'),
    ('cuu/cud/cuf/cub 9999', CSI + b'9999A' + CSI + b'9999B' + CSI + b'9999C' + CSI + b'9999DX'),
    ('decstbm odd', CSI + b'999;1r' + CSI + b'24;24r' + CSI + b'0;999r' + b'\n' * 30 + CSI + b'r'),
    ('decslrm odd', CSI + b'?69h' + CSI + b'999;1s' + CSI + b'80;80s' + CSI + b'200;255s' + b'A' * 300 + CSI + b'?69l'),
    ('ich/dch/il/dl/ech 9999', CSI + b'5;5H' + b''.join(CSI + b'9999' + c for c in (b'@', b'P', b'L', b'M', b'X', b'b', b'S', b'T'))),
    ('il/dl with margins', CSI + b'?69h' + CSI + b'10;20s' + CSI + b'5;10r' + CSI + b'7;15H' + CSI + b'300L' + CSI + b'300M' + CSI + b"300'}" + CSI + b"300'~" + CSI + b'?69l' + CSI + b'r'),
    ('rep 65535', b'A' + CSI + b'65535b'),
    ('tabs', CSI + b'3g' + b'\t' * 300 + E + b'H' * 200 + CSI + b'999I' + CSI + b'999Z'),
    # --- pages / sizes ---
    ('decscpp odd', b''.join(CSI + b'%d$|' % n for n in (0, 1, 79, 81, 133, 255, 256, 999, 80))),
    ('decslpp odd', b''.join(CSI + b'%dt' % n for n in (0, 1, 23, 25, 37, 73, 144, 145, 255, 999, 24))),
    ('decsnls odd', b''.join(CSI + b'%d*|' % n for n in (0, 1, 23, 37, 49, 53, 255, 999, 26))),
    ('page moves', b''.join(CSI + b'%d' % n + f for n in (0, 2, 9, 255, 999) for f in (b'U', b'V', b' P', b' Q', b' R')) + CSI + b'1 P'),
    ('big page then draw', CSI + b'144t' + CSI + b'144;80H' + b'Z' * 200 + b'\n' * 200 + CSI + b'24t'),
    ('132 col + wide ops', CSI + b'?3h' + CSI + b'1;132H' + b'W' * 300 + CSI + b'999@' + CSI + b'?3l'),
    # --- rectangles ---
    ('deccra odd', b''.join(CSI + p + b'$v' for p in (b'1;1;24;80;1;1;1;1', b'1;1;999;999;1;999;999;1', b'24;80;1;1;1;1;1;1', b'1;1;24;80;9;1;1;9', b'1;1;24;80;255;24;80;255', b'0;0;0;0;0;0;0;0'))),
    ('decfra/decera odd', CSI + b'65;1;1;999;999$x' + CSI + b'0;999;999;1;1$x' + CSI + b'255;1;1;24;80$x' + CSI + b'999;999;1;1$z' + CSI + b'1;1;999;999${'),
    ('deccara/decrara odd', CSI + b'1;1;999;999;1;4;5;7;0;99;255$r' + CSI + b'1;1;999;999;1;4;5;7;0;99$t' + CSI + b'2*x' + CSI + b'999;1;1;999;7$r' + CSI + b'0*x'),
    ('decrqcra odd', CSI + b'1;999;1;1;999;999*y' + CSI + b'65535;0;999;999;1;1*y'),
    # --- colours ---
    ('decac odd', b''.join(CSI + b'%d;%d;%d,|' % t for t in ((0, 0, 0), (1, 16, 16), (2, 255, 255), (3, 1, 1), (255, 7, 0), (1, 999, 999), (1, 7, 0)))),
    ('decatc odd', b''.join(CSI + b'%d;%d;%d,}' % t for t in ((0, 7, 0), (15, 15, 15), (16, 1, 1), (255, 255, 255), (999, 999, 999), (0, 7, 0)))),
    ('decctr index 16..', DCS + b'2$p16;2;100;0;0/255;2;0;100;0/999;2;1;1;1/65535;2;5;5;5' + ST),
    ('decctr values big', DCS + b'2$p1;2;999;999;999/2;1;999;999;999/3;3;1;1;1/4;0;0;0;0' + ST + DCS + b'2$p1;2;80;14;14' + ST),
    ('decctr 300 entries', DCS + b'2$p' + b'/'.join(b'%d;2;10;10;10' % (i % 16) for i in range(300)) + ST),
    ('decstglt/decscs odd', CSI + b'9){' + CSI + b'255){' + CSI + b'0){'),
    # --- strings ---
    ('osc long', OSC + b'2;' + b'T' * 2000 + ST),
    ('decswt long', OSC + b'21;' + b'W' * 500 + ST),
    ('decsin long', OSC + b'2L;' + b'I' * 500 + ST),
    ('apc/pm/sos long', E + b'_' + b'a' * 1500 + ST + E + b'^' + b'p' * 1500 + ST + E + b'X' + b's' * 1500 + ST),
    ('dcs unknown long', DCS + b'9;9;9zz' + b'q' * 3000 + ST),
    ('dcs 300 params', DCS + b';'.join([b'1'] * 300) + b'|' + ST),
    ('answerback long', DCS + b'1v' + hexs(b'A' * 200) + ST),
    ('decstui long', DCS + b'!{' + b'F' * 300 + ST),
    ('decaupss long', DCS + b'0!u' + b'%' * 100 + b'5' + ST + DCS + b'1!u' + b'A' * 100 + ST + DCS + b'0!u%5' + ST),
    ('decban long', DCS + b'1r' + b'B' * 600 + ST + DCS + b'0r' + ST),
    ('decrqss long/odd', DCS + b'$q' + b'r' * 300 + ST + DCS + b'$q' + b'"' * 50 + b'p' + ST + DCS + b'$qm' + ST),
    # --- UDK ---
    ('decudk fill', DCS + b'0;1|' + b';'.join(b'%d/' % k + hexs(b'U' * 200) for k in (17, 18, 19, 20, 21, 23, 24, 25, 26, 28, 29, 31, 32, 33, 34)) + ST),
    ('decudk one huge', DCS + b'0;1|17/' + hexs(b'K' * 1500) + ST),
    ('decudk bad keys', DCS + b'0;1|0/41;1/41;16/41;35/41;99/41;255/41;999/41;65535/41' + ST),
    ('decudk odd hex', DCS + b'0;1|17/4' + ST + DCS + b'0;1|17/GGZZ41' + ST + DCS + b'1;1|' + b'/' * 300 + ST),
    ('decpfk/decpak', DCS + b'"x' + b';'.join(b'%d/1/' % k + hexs(b'F' * 100) for k in (0, 1, 50, 99, 255, 999)) + ST + DCS + b'"y' + b';'.join(b'%d/1/' % k + hexs(b'G' * 100) for k in (0, 1, 50, 255, 999)) + ST),
    ('deccKd', DCS + b'"z' + b';'.join(b'%d/%d' % (a, b) for a in (0, 1, 99, 255, 999) for b in (0, 1, 99, 255, 999)) + ST),
    # --- soft font ---
    ('decdld many chars', DCS + b'1;1;1;10;1;2;16;0{ @' + b';'.join([b'~~~~~~~~/~~~~~~~~'] * 200) + ST),
    ('decdld long sixel row', DCS + b'1;1;1;10;1;2;16;0{ @' + b'~' * 600 + b'/' + b'~' * 600 + ST),
    ('decdld many slashes', DCS + b'1;1;1;10;1;2;16;0{ @' + b'~/' * 400 + ST),
    ('decdld start 95+', DCS + b'1;95;1;10;1;2;16;0{ @' + b';'.join([b'????????/????????'] * 40) + ST + DCS + b'1;255;1;15;1;2;16;1{ @~~;~~;~~;~~' + ST),
    ('decdld odd sizes', b''.join(DCS + b'1;1;1;%d;%d;%d;%d;%d{ @~~~~~~~~~~~~~~~~/~~~~~~~~~~~~~~~~;~~~~~~~~~~~~~~~~/~~~~~~~~~~~~~~~~' % t + ST for t in ((0, 0, 0, 0, 0), (15, 2, 3, 20, 1), (99, 9, 9, 99, 9), (255, 255, 255, 255, 255), (5, 0, 1, 6, 0), (2, 1, 2, 8, 0)))),
    ('decdld erase', DCS + b'1;1;0;10;1;2;16;0{ @' + ST + DCS + b'1;1;2;10;1;2;16;0{ @' + ST + DCS + b'3;1;1;10;1;2;16;0{ @~~' + ST),
    # --- restore sequences ---
    ('decrsps cursor odd', DCS + b'1$t999;999;99;@;@;@;15;15;@;BBBB' + ST + DCS + b'1$t0;0;0;\x7f;\x7f;\x7f;255;255;\x7f;' + b'%5' * 40 + ST + DCS + b'1$t1;1;1;@;@;@;0;2;@;BB%5B' + ST),
    ('decrsps tabs odd', DCS + b'2$t' + b'/'.join(b'%d' % n for n in list(range(1, 400, 3)) + [999, 65535, 0, 255, 256]) + ST),
    ('decrsts garbage', DCS + b'1$p' + bytes((0x40 + (i * 7) % 0x3f) for i in range(1500)) + ST),
    ('decrsts short', DCS + b'1$p@@@@' + ST + DCS + b'1$p' + ST + DCS + b'0$p~~~~' + ST + DCS + b'3$p1;1' + ST),
    # --- macros ---
    ('decdmac text', DCS + b'1;0;0!z' + b'M' * 3000 + ST + CSI + b'1*z'),
    ('decdmac hex repeat', DCS + b'2;0;1!z' + b'!9999;4142;' * 20 + ST + CSI + b'2*z'),
    ('decdmac nested repeat', DCS + b'3;0;1!z!255;!255;!255;41;;;' + ST),
    ('decdmac ids odd', b''.join(DCS + b'%d;%d;%d!zXYZ' % t + ST + CSI + b'%d*z' % t[0] for t in ((63, 0, 0), (64, 0, 0), (255, 0, 0), (999, 1, 0), (0, 9, 9)))),
    ('decdmac self-invoke', DCS + b'5;0;0!zQ' + CSI + b'5*z' + ST + CSI + b'5*z'),
    ('decdmac mutual invoke', DCS + b'6;0;0!z' + CSI + b'7*z' + ST + DCS + b'7;0;0!z' + CSI + b'6*z' + ST + CSI + b'6*z'),
    ('decdmac redefine in macro', DCS + b'8;0;0!z' + DCS + b'8;0;0!zAAAA' + E + b'\\' + ST + CSI + b'8*z'),
    ('decdmac fill space', b''.join(DCS + b'%d;0;0!z' % i + b'F' * 700 + ST for i in range(10, 30)) + CSI + b'?62n'),
    # --- status line / sessions ---
    ('status line writes', CSI + b'2$~' + CSI + b'1$}' + b'S' * 400 + CSI + b'999;999H' + CSI + b'9999@' + b'\n' * 50 + CSI + b'0$}' + CSI + b'1$~'),
    ('decsasd/decssdt odd', b''.join(CSI + b'%d' % n + f for n in (2, 3, 9, 255, 999) for f in (b'$}', b'$~')) + CSI + b'0$}' + CSI + b'1$~'),
    # --- misc table selectors ---
    ('sweep csi sp finals', b''.join(CSI + b'%d ' % n + bytes([f]) for n in (0, 9, 99, 255, 999) for f in range(0x40, 0x7f) if f not in (0x50, 0x51, 0x52))),
    ('sweep csi $ finals', b''.join(CSI + b'%d;%d$' % (n, n) + bytes([f]) for n in (0, 9, 99, 255, 999) for f in range(0x40, 0x7f) if f not in (0x7c,)) + CSI + b'80$|'),
    ('sweep csi * finals', b''.join(CSI + b'%d;%d*' % (n, n) + bytes([f]) for n in (0, 9, 99, 255, 999) for f in range(0x40, 0x7f) if f not in (0x7c, 0x72))),
    ('sweep csi + finals', b''.join(CSI + b'%d;%d+' % (n, n) + bytes([f]) for n in (0, 9, 99, 255, 999) for f in range(0x40, 0x7f) if f not in (0x70, 0x77))),
    ('sweep csi , finals', b''.join(CSI + b'%d;%d;%d,' % (n, n, n) + bytes([f]) for n in (0, 9, 99, 255, 999) for f in range(0x40, 0x7f))),
    ('sweep csi - finals', b''.join(CSI + b'%d;%d-' % (n, n) + bytes([f]) for n in (0, 9, 99, 255, 999) for f in range(0x40, 0x7f))),
    ("sweep csi ' finals", b''.join(CSI + b"%d;%d'" % (n, n) + bytes([f]) for n in (0, 9, 99, 255, 999) for f in range(0x40, 0x7f))),
    ('sweep csi " finals', b''.join(CSI + b'%d;%d"' % (n, n) + bytes([f]) for n in (0, 9, 99, 255, 999) for f in range(0x40, 0x7f) if f not in (0x70,))),
    ('sweep csi ) finals', b''.join(CSI + b'%d;%d)' % (n, n) + bytes([f]) for n in (0, 9, 99, 255, 999) for f in range(0x40, 0x7f))),
    ('sweep csi ? finals', b''.join(CSI + b'?%d;%d' % (n, n) + bytes([f]) for n in (0, 9, 99, 255, 999) for f in range(0x40, 0x7f) if f not in (0x68, 0x6c, 0x69))),
    ('sweep csi plain finals', b''.join(CSI + b'%d;%d' % (n, n) + bytes([f]) for n in (0, 9, 99, 255, 999) for f in range(0x40, 0x7f) if f not in (0x69, 0x68, 0x6c, 0x70, 0x74))),
    ('sweep csi > = < finals', b''.join(CSI + m + b'%d;%d' % (n, n) + bytes([f]) for m in (b'>', b'=', b'<') for n in (0, 99, 999) for f in range(0x40, 0x7f))),
    ('sweep dcs finals', b''.join(DCS + b'%d;%d' % (n, n) + i + bytes([f]) + b'41/42;43' + ST for n in (0, 9, 999) for i in (b'', b'$', b'!', b'"', b'+') for f in range(0x40, 0x7f))),
    ('sweep esc finals', b''.join(E + i + bytes([f]) for i in (b'', b' ', b'#', b'%') for f in range(0x30, 0x7f) if not (i == b'' and f in (0x50, 0x58, 0x5b, 0x5d, 0x5e, 0x5f, 0x63)))),
    ('scs odd', b''.join(E + g + d for g in (b'(', b')', b'*', b'+', b'-', b'.', b'/') for d in (b'0', b'%5', b'"?', b'&4', b'%%%%5', b' @', b'!!!!A', b'<', b'>', b'B'))),
    ('vt52 mode', CSI + b'?2l' + E + b'Y\xff\xff' + E + b'Y~~' + b'X' + E + b'Y  ' + E + b'<'),
    ('c1 8-bit controls', b'\x9b' + b'9' * 30 + b'H' + b'\x90' + b'x' * 300 + b'\x9c' + b'\x9d' + b'y' * 300 + b'\x9c'),
    ('baseline again', b'still here\r\n'),
]
