#!/usr/bin/env python3
"""Make a ROM of random 8051 instructions for comparing CPU cores.

usage: fuzzrom.py seed out.bin

Every opcode is used except jumps that leave the straight line, MOVX and
the undefined A5h.  Direct and bit operands stay in internal RAM, ACC, B,
PSW, DPL and DPH, so that no peripheral or port is touched.  Relative
jumps go a few bytes forward, landing on an instruction boundary or not;
either way both cores must agree.
"""
import random
import sys

SKIP = {0x02, 0x12, 0x22, 0x32, 0x73, 0xa5, 0xe0, 0xf0, 0xe2, 0xe3, 0xf2, 0xf3}
SFRS = [0xe0, 0xf0, 0xd0, 0x82, 0x83]


def direct(r):
    return r.choice(SFRS) if r.random() < 0.25 else r.randrange(0x80)


def bit(r):
    return r.choice([0xe0, 0xf0, 0xd0]) + r.randrange(8) if r.random() < 0.25 else r.randrange(0x80)


def rel(r):
    return r.randrange(0, 6)


def insn(r):
    while True:
        op = r.randrange(256)
        if op in SKIP or (op & 0x1f) in (0x01, 0x11):
            continue
        break
    lo, hi = op & 0x0f, op >> 4
    if lo >= 6:
        if hi == 0x7:
            return [op, r.randrange(256)]
        if hi in (0x8, 0xa):
            return [op, direct(r)]
        if hi == 0xb:
            return [op, r.randrange(256), rel(r)]
        if hi == 0xd and lo >= 8:
            return [op, rel(r)]
        return [op]
    if lo == 5:
        if hi == 0x7:
            return [op, direct(r), r.randrange(256)]
        if hi == 0x8:
            return [op, direct(r), direct(r)]
        if hi in (0xb, 0xd):
            return [op, direct(r), rel(r)]
        return [op, direct(r)]
    if lo == 4:
        if hi in (0x2, 0x3, 0x4, 0x5, 0x6, 0x7, 0x9):
            return [op, r.randrange(256)]
        if hi == 0xb:
            return [op, r.randrange(256), rel(r)]
        return [op]
    if lo == 0:
        if hi in (0x1, 0x2, 0x3):
            return [op, bit(r), rel(r)]
        if hi in (0x4, 0x5, 0x6, 0x7, 0x8):
            return [op, rel(r)]
        if hi == 0x9:
            return [op, r.randrange(256), r.randrange(256)]
        if hi in (0xa, 0xb):
            return [op, bit(r)]
        if hi in (0xc, 0xd):
            return [op, direct(r)]
        return [op]
    if lo == 2:
        if hi in (0x4, 0x5, 0x6):
            return [op, direct(r)]
        return [op, bit(r)]
    if lo == 3:
        if hi in (0x4, 0x5, 0x6):
            return [op, direct(r), r.randrange(256)]
        return [op]
    raise AssertionError(op)


def main():
    r = random.Random(int(sys.argv[1]))
    bank = bytearray()
    while len(bank) < 0xfff0:
        bank += bytes(insn(r))
    bank += bytes(0x10000 - len(bank))      # NOPs, then round again from 0000
    open(sys.argv[2], 'wb').write(bytes(bank) * 8)


if __name__ == '__main__':
    main()
