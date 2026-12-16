#!/usr/bin/env python3
"""Look for stores that reach further when a sequence is oversized.

tapdiff.py [name-substring ...]

For each (name, benign, hostile) pair below, run the emulated VT525 twice with per-instruction RAM write
profiling (TAPS in mame_dump.lua) and print the store instructions whose written address range grew.
Every line is a lead to check against the buffer's real size, not a finding by itself.
"""
import os, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
S = os.environ.get('SCRATCH', '/tmp/claude-1000/s/415451981073/scratchpad')
E = b'\x1b'; CSI = E + b'['; DCS = E + b'P'; OSC = E + b']'; ST = E + b'\\'
def hexs(b): return b''.join(b'%02X' % c for c in b)

PAIRS = [
    ('csi params', CSI + b'1;2;3m', CSI + b';'.join(b'%d' % (i % 9) for i in range(300)) + b'm'),
    ('csi intermediates', CSI + b'1$x', CSI + b'1' + b'$' * 60 + b'x'),
    ('csi big numbers', CSI + b'5;5H', CSI + b'9' * 60 + b';' + b'9' * 60 + b'H'),
    ('dcs params', DCS + b'1;1|' + ST, DCS + b';'.join([b'7'] * 300) + b'|' + ST),
    ('answerback', DCS + b'1v' + hexs(b'A' * 10) + ST, DCS + b'1v' + hexs(b'A' * 300) + ST),
    ('decstui', DCS + b'!{1234ABCD' + ST, DCS + b'!{' + b'F' * 300 + ST),
    ('decswt', OSC + b'21;title' + ST, OSC + b'21;' + b'W' * 600 + ST),
    ('decsin', OSC + b'2L;icon' + ST, OSC + b'2L;' + b'I' * 600 + ST),
    ('banner', DCS + b'1rhello' + ST, DCS + b'1r' + b'B' * 600 + ST),
    ('decaupss', DCS + b'0!u%5' + ST, DCS + b'0!u' + b'%' * 200 + b'5' + ST),
    ('scs intermediates', E + b'(%5', E + b'(' + b'%' * 200 + b'5'),
    ('decrqss', DCS + b'$qr' + ST, DCS + b'$q' + b'"' * 300 + b'p' + ST),
    ('udk one key', DCS + b'0;1|17/' + hexs(b'K' * 10) + ST, DCS + b'0;1|17/' + hexs(b'K' * 1500) + ST),
    ('udk all keys', DCS + b'0;1|17/4142;18/4344' + ST, DCS + b'0;1|' + b';'.join(b'%d/' % k + hexs(b'U' * 250) for k in (17, 18, 19, 20, 21, 23, 24, 25, 26, 28, 29, 31, 32, 33, 34)) + ST),
    ('udk key numbers', DCS + b'0;1|17/41' + ST, DCS + b'0;1|0/41;1/41;16/41;35/41;36/41;99/41;255/41;256/41;999/41;65535/41' + ST),
    ('decpfk', DCS + b'"x17/1/4142' + ST, DCS + b'"x' + b';'.join(b'%d/%d/' % (k, m) + hexs(b'F' * 300) for k in (0, 1, 17, 99, 255, 999) for m in (0, 1, 9, 255)) + ST),
    ('decpak', DCS + b'"y1/1/4142' + ST, DCS + b'"y' + b';'.join(b'%d/%d/' % (k, m) + hexs(b'G' * 300) for k in (0, 1, 50, 255, 999) for m in (0, 1, 9, 255)) + ST),
    ('decdld chars', DCS + b'1;1;1;10;1;2;16;0{ @~~~~~~~~/~~~~~~~~;????????/????????' + ST, DCS + b'1;1;1;10;1;2;16;0{ @' + b';'.join([b'~~~~~~~~/~~~~~~~~'] * 200) + ST),
    ('decdld row', DCS + b'1;1;1;10;1;2;16;0{ @~~~~~~~~/~~~~~~~~' + ST, DCS + b'1;1;1;10;1;2;16;0{ @' + b'~' * 600 + b'/' + b'~' * 600 + b'/' * 40 + b'~' * 100 + ST),
    ('decdld start', DCS + b'1;1;1;10;1;2;16;0{ @~~~~~~~~/~~~~~~~~' + ST, DCS + b'1;94;1;10;1;2;16;0{ @' + b';'.join([b'~~~~~~~~/~~~~~~~~'] * 20) + ST + DCS + b'1;255;1;15;1;2;16;1{ @' + b';'.join([b'~~~~~~~~/~~~~~~~~'] * 20) + ST),
    ('decdld sizes', DCS + b'1;1;1;10;1;2;16;0{ @~~~~~~~~/~~~~~~~~' + ST, b''.join(DCS + b'1;1;1;%d;%d;%d;%d;%d{ @' % t + b'~' * 40 + b'/' + b'~' * 40 + b';' + b'~' * 40 + b'/' + b'~' * 40 + ST for t in ((15, 2, 3, 20, 1), (99, 9, 9, 99, 9), (255, 255, 255, 255, 255), (16, 0, 2, 32, 1)))),
    ('decdmac text', DCS + b'1;0;0!zhello' + ST, DCS + b'1;0;0!z' + b'M' * 3000 + ST),
    ('decdmac hex', DCS + b'1;0;1!z4142' + ST, DCS + b'2;0;1!z' + b'!999;41424344;' * 30 + ST),
    ('decdmac many', DCS + b'1;0;0!zhello' + ST, b''.join(DCS + b'%d;0;0!z' % i + b'F' * 500 + ST for i in range(0, 64, 3))),
    ('decdmac ids', DCS + b'1;0;0!zhello' + ST, b''.join(DCS + b'%d;0;0!zXYZXYZ' % i + ST for i in (62, 63, 64, 65, 127, 128, 255, 256, 999))),
    ('decdmac invoke', DCS + b'1;0;0!zhello' + ST + CSI + b'1*z', DCS + b'1;0;0!zhello' + ST + b''.join(CSI + b'%d*z' % i for i in (62, 63, 64, 65, 127, 128, 255, 256, 999))),
    ('decdmac recursion', DCS + b'1;0;0!zhello' + ST + CSI + b'1*z', DCS + b'5;0;0!zQ' + CSI + b'5*z' + ST + CSI + b'5*z'),
    ('decrsps tabs', DCS + b'2$t9/17/25' + ST, DCS + b'2$t' + b'/'.join(b'%d' % n for n in list(range(1, 300, 2)) + [999, 65535, 0, 255, 256]) + ST),
    ('decrsps cursor', DCS + b'1$t1;1;1;@;@;@;0;2;@;BBBB' + ST, DCS + b'1$t999;999;99;\x7f;\x7f;\x7f;255;255;\x7f;' + b'%5' * 60 + ST),
    ('decrsts', DCS + b'1$p' + ST, DCS + b'1$p' + bytes((0x40 + (i * 7) % 0x3f) for i in range(2000)) + ST),
    ('decctr', DCS + b'2$p1;2;80;14;14' + ST, DCS + b'2$p' + b'/'.join(b'%d;2;10;10;10' % i for i in (0, 15, 16, 17, 31, 32, 64, 127, 128, 255, 256, 999)) + ST),
    ('decac/decatc', CSI + b'1;7;0,|' + CSI + b'0;7;0,}', b''.join(CSI + b'%d;%d;%d,|' % (a, b, b) + CSI + b'%d;%d;%d,}' % (a, b, b) for a in (0, 1, 2, 3, 15, 16, 17, 255, 999) for b in (15, 16, 255, 999))),
    ('tab stops', E + b'H', CSI + b'?3h' + b''.join(CSI + b'%dG' % c + E + b'H' for c in (1, 80, 131, 132, 133, 255, 256, 999)) + CSI + b'3g'),
    ('long line', b'A' * 10, CSI + b'?3h' + b'A' * 500 + CSI + b'?7l' + b'B' * 500),
    ('status line', CSI + b'2$~' + CSI + b'1$}hi' + CSI + b'0$}', CSI + b'2$~' + CSI + b'1$}' + b'S' * 500 + CSI + b'99;999H' + b'T' * 300 + CSI + b'0$}'),
    ('vt52 cursor', CSI + b'?2l' + E + b'Y  ' + E + b'<', CSI + b'?2l' + E + b'Y\x7f\x7f' + b'x' + E + b'Y\xff\xff' + b'x' + E + b'Y\x1f\x1f' + b'x' + E + b'<'),
    ('select session/page', CSI + b'1 P', b''.join(CSI + b'%d' % n + f for n in (2, 9, 255, 999) for f in (b' P', b'U', b'V', b' Q', b' R')) + b'ZZZ'),
    ('decsnls/decslpp/decscpp', CSI + b'24t', b''.join(CSI + b'%d' % n + f for n in (1, 72, 144, 145, 255, 999) for f in (b't', b'*|', b'$|')) + b'ZZZ' + b'\n' * 150 + b'ZZZ'),
    ('keyboard prog', CSI + b'1;1 }', b''.join(CSI + b'%d;%d' % (n, m) + f for n in (0, 9, 40, 255, 999) for m in (0, 9, 255, 999) for f in (b' }', b'+r', b'+z', b'*}', b'+q', b' r', b'*r', b'+w', b'$s', b'*u', b'"v', b'-p'))),
]

def run(tag, payload):
    taps = os.path.join(S, 'tap-%s.txt' % tag)
    if os.path.exists(taps):
        os.remove(taps)
    secs = 15.5 + len(payload) / 900.0
    env = dict(os.environ, TAPS=taps, TAP_AFTER='13.5', SPEED='4')
    subprocess.run(['timeout', '-s', 'KILL', '300', sys.executable, os.path.join(here, 'serial_test.py'), '%.1f' % secs,
                    os.path.join(S, 'tap.bin'), repr(payload), '14.5'], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = {}
    for line in open(taps):
        pc, lo, hi, n = line.split()
        out[pc] = (int(lo, 16), int(hi, 16), int(n))
    return out

for name, benign, hostile in PAIRS:
    if sys.argv[1:] and not any(s in name for s in sys.argv[1:]):
        continue
    a, b = run('a', benign), run('b', hostile)
    leads = []
    for pc, (lo, hi, n) in sorted(b.items()):
        if pc in a:
            alo, ahi, an = a[pc]
            if hi > ahi + 1 or lo < alo - 1:
                leads.append('  %s  benign %06X-%06X (%d)  hostile %06X-%06X (%d)  span %d' % (pc, alo, ahi, an, lo, hi, n, hi - lo + 1))
        elif hi - lo >= 4:
            leads.append('  %s  new                          hostile %06X-%06X (%d)  span %d' % (pc, lo, hi, n, hi - lo + 1))
    print('== %s: %d leads' % (name, len(leads)), flush=True)
    for l in leads:
        print(l)
