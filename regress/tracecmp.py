#!/usr/bin/env python3
"""Compare an instruction trace from MAME with one from vtrun -t.

usage: tracecmp.py mame.log vtrun.log

The MAME trace is made with regress/mametrace.sh.  It starts some way into
the run, so its first lines are looked for in the other trace.  Each line
is the state before an instruction: bank, PC, A, PSW, SP, DPTR, B, R0, R1.
"""
import sys


def main():
    mame, dis = [], []
    for l in open(sys.argv[1]):
        if l.startswith('T '):
            mame.append(l[2:].rstrip())
        else:
            dis.append(l.rstrip())
    ours = [l.rstrip() for l in open(sys.argv[2])]
    key = mame[:200]
    start = None
    for i, l in enumerate(ours):
        if l == key[0] and ours[i:i + len(key)] == key:
            start = i
            break
    if start is None:
        print('start of the MAME trace not found')
        return 1
    n = min(len(mame), len(ours) - start)
    for i in range(n):
        if mame[i] != ours[start + i]:
            print('first difference after %d instructions (line %d of ours)' % (i, start + i + 1))
            for j in range(max(0, i - 6), min(n, i + 3)):
                mark = '  ' if mame[j] == ours[start + j] else '!='
                print('%s mame %s   ours %s   %s' % (mark, mame[j], ours[start + j], dis[j] if j < len(dis) else ''))
            return 1
    print('%d instructions match (from line %d of ours)' % (n, start + 1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
