#!/usr/bin/env python3
"""Ask the terminal for every character of every character set it has.

usage: charsets.py vtrun rom > charsets.tsv

Each set is designated in turn, its characters are displayed, and the font
and glyph of each is read back from display memory.  The output has a line
for each character: set, code, font, glyph (all hex but the set's name).

Sets are named by how they are reached:
    ascii       what is there at power on (code 20-7E)
    94:F        ESC ( F, a set of 94 characters (code 21-7E)
    96:F        ESC - F, a set of 96 characters (code 20-7F, shown in A0-FF)
    pc:N        PCTerm mode with character set N, CSI ? 1 ; N r (code 01-FF)
"""
import subprocess
import sys
import tempfile

SETS94 = ('0', '>', '<', '%5', '%0', '"?', '"4', '&4')
SETS96 = ('A', 'B', 'F', 'H', 'L', 'M')
PCSETS = range(0, 32)
# in PCTerm mode these still act rather than display
PC_CONTROLS = (0x00, 0x05, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x11, 0x13, 0x18, 0x1a, 0x1b, 0x7f)


def esc(s):
    return ''.join('\\x%02x' % ord(c) if ord(c) < 0x21 or ord(c) > 0x7e or c == '\\' else c for c in s)


def show(vtrun, rom, setup, codes, before='', after=''):
    """Display the codes, 32 to a line; returns {code: (font, glyph)}."""
    codes = list(codes)
    text = '\x1b[2J\x1b[H'
    for at in range(0, len(codes), 32):
        # the bar keeps a glyph 0 at the end from being taken for a blank
        text += before + ''.join(chr(c) for c in codes[at:at + 32]) + after + '|\r\n'
    with tempfile.NamedTemporaryFile(mode='r', suffix='.txt') as cells:
        subprocess.run([vtrun, '-a', '-c', cells.name, '-i', '12:x' + esc(setup), '-i', '13:' + esc(text),
                        rom, '14.5'], check=True, stdout=subprocess.DEVNULL)
        rows = [l[6:].split() for l in cells.read().split('\n') if l.startswith('     |')][2:]
    out = {}
    for n, code in enumerate(codes):
        row = rows[n // 32] if n // 32 < len(rows) else []
        if n % 32 < len(row):
            glyph, attr = (int(x, 16) for x in row[n % 32].split('.')[:2])
            out[code] = (attr & 3, glyph)
        else:
            out[code] = (0, 0)      # blank to the end of the line
    return out


def main():
    vtrun, rom = sys.argv[1:3]
    print('# set\tcode\tfont\tglyph')

    def emit(name, got, shift=0):
        for code in sorted(got):
            print('%s\t%02x\t%d\t%02x' % (name, code - shift, got[code][0], got[code][1]))

    emit('ascii', show(vtrun, rom, '', range(0x20, 0x7f)))
    for f in SETS94:
        emit('94:' + f, show(vtrun, rom, '', range(0x21, 0x7f), '\x1b(' + f, '\x1b(B'))
    for f in SETS96:
        emit('96:' + f, show(vtrun, rom, '', range(0xa0, 0x100), '\x1b-' + f + '\x1b~'), 0x80)
    seen = {}
    for n in PCSETS:
        got = show(vtrun, rom, '\x1b[?1;%dr' % n, [c for c in range(1, 0x100) if c not in PC_CONTROLS])
        key = tuple(sorted(got.items()))
        if not any(g != (0, 0) for g in got.values()):
            print('# pc:%d shows nothing' % n)
        elif key in seen:
            print('# pc:%d is the same as pc:%d' % (n, seen[key]))
        else:
            seen[key] = n
            emit('pc:%d' % n, got)


if __name__ == '__main__':
    main()
