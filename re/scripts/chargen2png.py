#!/usr/bin/env python3
"""Render VT525 character-generator RAM (linear 10000-1FFFF) from a RAM dump.

Layout (from the loader at 6:1600, confirmed by eye): 16K sets, each 8 blocks of 2K. A block
is 16 scanlines x 128 bytes. In each scanline, bytes 00-4F hold the left 8 pixels (bit 0 =
leftmost) of 80 glyphs and bytes 50-77 hold 2 more pixels per glyph, one nibble each (even
glyph = low nibble). Glyph number n within a set: block = n & 7, column = n >> 3.
Usage: chargen2png.py DUMP OUT.png [first_set] [sets] [scale]      one image row per 64 glyphs
"""
import sys, zlib, struct

def png(path, w, h, rows):
    raw = b''.join(b'\x00' + bytes(r) for r in rows)
    ch = lambda t, x: struct.pack('>I', len(x)) + t + x + struct.pack('>I', zlib.crc32(t + x))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0))
                           + ch(b'IDAT', zlib.compress(raw)) + ch(b'IEND', b''))

def glyph_row(d, set_base, n, r):
    """10 pixels of scanline r of glyph n, leftmost pixel in bit 0."""
    a = set_base + (n & 7) * 0x800 + r * 128
    c = n >> 3
    ext = d[a + 0x50 + c // 2]
    ext = (ext >> 4) if c & 1 else ext
    return d[a + c] | ((ext & 3) << 8)

def main():
    d = open(sys.argv[1], 'rb').read()
    first = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    nset = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    sc = int(sys.argv[5]) if len(sys.argv) > 5 else 2
    gw, gh, per = 11, 17, 64
    W, H = per * gw * sc, nset * 10 * gh * sc
    img = [bytearray([50]) * W for _ in range(H)]
    for s in range(nset):
        base = 0x10000 + (first + s) * 0x4000
        for n in range(640):
            gx, gy = n % per, s * 10 + n // per
            for r in range(16):
                v = glyph_row(d, base, n, r)
                for k in range(10):
                    col = 255 if (v >> k) & 1 else 0
                    for sy in range(sc):
                        for sx in range(sc):
                            img[(gy * gh + r) * sc + sy][(gx * gw + k) * sc + sx] = col
    png(sys.argv[2], W, H, img)

if __name__ == '__main__':
    main()
