#!/usr/bin/env python3
"""Print the text held in the gate array display cells: cells.py DUMP.cells [-a]  (from mame_dump.lua)

Each cell is 8 bytes: character, C1, CD (rendition), CF (colours), CE (line size), half, 0, 0.
-a also prints the rendition/colour/size bytes of the non-blank cells.
"""
import sys
c = open(sys.argv[1], 'rb').read()
N = 8
for ctx in range(4):
    for row in range(256):
        cells = c[(ctx * 256 + row) * 256 * N:(ctx * 256 + row + 1) * 256 * N]
        txt = ''.join(chr(cells[i * N]) if 32 <= cells[i * N] < 127 else (' ' if cells[i * N] == 0 else '?') for i in range(132)).rstrip()
        if txt:
            print('ctx %d row %02X: %s' % (ctx, row, txt))
            if '-a' in sys.argv:
                print('    ' + ' '.join('%02x/%02x/%02x/%02x' % (cells[i * N + 2], cells[i * N + 3], cells[i * N + 4], cells[i * N + 5])
                                        for i in range(132) if cells[i * N] not in (0, 32)))
