#!/usr/bin/env python3
"""Compact range disassembly: disr.py ROM BANK START END  (hex addresses), one line, ' | ' separated."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dis51 import decode
rom = open(sys.argv[1], 'rb').read()
b, a, e = int(sys.argv[2]), int(sys.argv[3], 16), int(sys.argv[4], 16)
m = rom[b << 16:(b + 1) << 16]
out = []
while a < e:
    ln, txt, k, t = decode(m, a)
    out.append('%04X %s' % (a, ' '.join(txt.split())))
    a += ln
print(' | '.join(out))
