#!/usr/bin/env python3
"""Render a region of a RAM dump as glyph tiles to eyeball font layouts.

Usage: bits2png.py DUMP OFFSET LENGTH BYTES_PER_ROW ROWS_PER_GLYPH OUT.png [glyphs_per_line] [msb|lsb]
"""
import sys, zlib, struct

def png(path, w, h, rows):
    raw = b''.join(b'\x00' + bytes(r) for r in rows)
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))

def main():
    d = open(sys.argv[1], 'rb').read()
    off, ln, bpr, rpg = int(sys.argv[2], 0), int(sys.argv[3], 0), int(sys.argv[4]), int(sys.argv[5])
    out = sys.argv[6]
    per = int(sys.argv[7]) if len(sys.argv) > 7 else 32
    msb = (sys.argv[8] if len(sys.argv) > 8 else 'msb') == 'msb'
    gsz = bpr * rpg
    n = ln // gsz
    gw, gh = bpr * 8 + 1, rpg + 1
    W, H = per * gw, ((n + per - 1) // per) * gh
    img = [bytearray([40]) * W for _ in range(H)]
    for g in range(n):
        x0, y0 = (g % per) * gw, (g // per) * gh
        for r in range(rpg):
            for b in range(bpr):
                v = d[off + g * gsz + r * bpr + b]
                for k in range(8):
                    bit = (v >> (7 - k)) & 1 if msb else (v >> k) & 1
                    img[y0 + r][x0 + b * 8 + k] = 255 if bit else 0
    png(out, W, H, img)

main()
