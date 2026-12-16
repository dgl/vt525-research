# Second sweep: the groups that failed in the first, one sequence per case.
E = b'\x1b'
CSI = E + b'['
DCS = E + b'P'
ST = E + b'\\'
CASES = []
for i in range(0, 120):
    CASES.append(('decset ?%d' % i, CSI + b'?%dh' % i))
for i in range(0, 41):
    CASES.append(('sm %d' % i, CSI + b'%dh' % i))
for n in (0, 9, 99, 255, 999):
    for f in range(0x40, 0x7f):
        CASES.append(('csi %d sp %c' % (n, f), CSI + b'%d ' % n + bytes([f])))
for m in (b'>', b'=', b'<'):
    for n in (0, 99, 999):
        for f in range(0x40, 0x7f):
            CASES.append(('csi %s %d %c' % (m.decode(), n, f), CSI + m + b'%d;%d' % (n, n) + bytes([f])))
for n in (0, 9, 999):
    for i in (b'', b'$', b'!', b'"', b'+'):
        for f in range(0x40, 0x7f):
            CASES.append(('dcs %d %s %c' % (n, i.decode(), f), DCS + b'%d;%d' % (n, n) + i + bytes([f]) + b'41/42;43' + ST))
for i in (b'', b' ', b'#', b'%'):
    for f in range(0x30, 0x7f):
        if not (i == b'' and f in (0x50, 0x58, 0x5b, 0x5d, 0x5e, 0x5f)):
            CASES.append(('esc %s %c' % (i.decode(), f), E + i + bytes([f])))
