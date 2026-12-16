#!/usr/bin/env python3
"""Print the character set tables of re/notes/charsets.md.

usage: charsets_md.py charsets-unicode.tsv

One table for each set: rows are the low four bits of the code, columns
the high.  A character in brackets is known only from its glyph being the
same as one in another set; a dot is a blank, a dash the terminal's sign
for no character, and font.glyph numbers stand for glyphs with no name.
"""
import collections
import sys

TITLES = collections.OrderedDict((
    ('94:0', 'DEC Special Graphics, `ESC ( 0`'),
    ('94:>', 'DEC Technical, `ESC ( >`'),
    ('94:%5', 'DEC Supplemental (Multinational), `ESC ( % 5`'),
    ('94:<', 'User-preferred supplemental as shipped, `ESC ( <`'),
    ('94:%0', 'DEC Turkish, `ESC ( % 0`'),
    ('94:"?', 'DEC Greek, `ESC ( " ?`'),
    ('94:"4', 'DEC Hebrew, `ESC ( " 4`'),
    ('94:&4', 'DEC Cyrillic, `ESC ( & 4`'),
    ('96:A', 'ISO Latin-1 supplemental, `ESC - A`'),
    ('96:B', 'ISO Latin-2 supplemental, `ESC - B`'),
    ('96:F', 'ISO Greek supplemental, `ESC - F`'),
    ('96:H', 'ISO Hebrew supplemental, `ESC - H`'),
    ('96:L', 'ISO Cyrillic supplemental, `ESC - L`'),
    ('96:M', 'ISO Latin-5 supplemental, `ESC - M`'),
    ('pc:0', 'PCTerm set 0 (and 2, 8-31): code page 437'),
    ('pc:1', 'PCTerm set 1: code page 850'),
    ('pc:3', 'PCTerm set 3: code page 865'),
    ('pc:4', 'PCTerm set 4: code page 437 with Spanish and Catalan capitals'),
    ('pc:5', 'PCTerm set 5: code page 860'),
))


def main():
    sets = collections.OrderedDict()
    for l in open(sys.argv[1]):
        if l.startswith('#'):
            continue
        name, code, font, glyph, uni, how = l.rstrip('\n').split('\t')
        sets.setdefault(name, {})[int(code, 16)] = (int(font), int(glyph, 16), uni, how)
    for name, title in TITLES.items():
        codes = sets[name]
        cols = sorted(set(c >> 4 for c in codes))
        print('### %s' % title)
        print()
        print('| | ' + ' | '.join('%Xx' % c for c in cols) + ' |')
        print('|---|' + '---|' * len(cols))
        for low in range(16):
            cells = []
            for c in cols:
                e = codes.get((c << 4) | low)
                if e is None:
                    cells.append('')
                elif (e[0], e[1]) == (1, 0x1a):
                    cells.append('-')
                elif e[2] == '-':
                    cells.append('%d.%02X' % (e[0], e[1]))
                else:
                    ch = chr(int(e[2], 16))
                    if ch == ' ' or ch == '\xa0':
                        ch = '.'
                    elif ch in '|`*_\\<>[]~#':
                        ch = '\\' + ch
                    elif ch == '\xad':
                        ch = 'SHY'
                    cells.append('(%s)' % ch if e[3] == 'glyph' else ch)
            print('| x%X | ' % low + ' | '.join(cells) + ' |')
        print()


if __name__ == '__main__':
    main()
