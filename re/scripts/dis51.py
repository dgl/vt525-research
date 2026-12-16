#!/usr/bin/env python3
"""Minimal 8051 disassembler for banked ROM analysis.

Usage: dis51.py ROM BANK START [COUNT]     linear disassembly of COUNT instructions
Importable: decode(mem, pc) -> (length, text, kind, target)
  kind: '' | 'jmp' | 'call' | 'cond' | 'ret' | 'ijmp'
"""
import sys

SFR = {0x80: 'P0', 0x81: 'SP', 0x82: 'DPL', 0x83: 'DPH', 0x87: 'PCON', 0x88: 'TCON',
       0x89: 'TMOD', 0x8A: 'TL0', 0x8B: 'TL1', 0x8C: 'TH0', 0x8D: 'TH1', 0x90: 'P1',
       0x98: 'SCON', 0x99: 'SBUF', 0xA0: 'P2', 0xA8: 'IE', 0xB0: 'P3', 0xB8: 'IP',
       0xC8: 'T2CON', 0xCA: 'RCAP2L', 0xCB: 'RCAP2H', 0xCC: 'TL2', 0xCD: 'TH2',
       0xD0: 'PSW', 0xE0: 'ACC', 0xF0: 'B'}


def d(a):
    return SFR.get(a, '%02Xh' % a)


def bit(b):
    if b < 0x80:
        return '%02Xh.%d' % (0x20 + (b >> 3), b & 7)
    return '%s.%d' % (d(b & 0xF8), b & 7)


def rel(pc, off):
    return (pc + (off - 256 if off & 0x80 else off)) & 0xFFFF


# (mnemonic, low-nibble-0..5 operand forms) for the regular ALU columns
ALU = {0x2: 'ADD', 0x3: 'ADDC', 0x4: 'ORL', 0x5: 'ANL', 0x6: 'XRL', 0x9: 'SUBB'}


def decode(m, pc):
    op = m[pc]
    b1 = m[(pc + 1) & 0xFFFF]
    b2 = m[(pc + 2) & 0xFFFF]
    hi, lo = op >> 4, op & 15

    if lo == 1:
        t = ((pc + 2) & 0xF800) | ((op >> 5) << 8) | b1
        if hi & 1:
            return 2, 'ACALL %04X' % t, 'call', t
        return 2, 'AJMP  %04X' % t, 'jmp', t

    def rn():
        if lo >= 8:
            return 'R%d' % (lo - 8)
        return '@R%d' % (lo - 6)

    if lo >= 6:
        r = rn()
        if hi == 0: return 1, 'INC   ' + r, '', None
        if hi == 1: return 1, 'DEC   ' + r, '', None
        if hi in ALU: return 1, '%-5s A,%s' % (ALU[hi], r), '', None
        if hi == 7: return 2, 'MOV   %s,#%02Xh' % (r, b1), '', None
        if hi == 8: return 2, 'MOV   %s,%s' % (d(b1), r), '', None
        if hi == 0xA: return 2, 'MOV   %s,%s' % (r, d(b1)), '', None
        if hi == 0xB:
            t = rel(pc + 3, b2)
            return 3, 'CJNE  %s,#%02Xh,%04X' % (r, b1, t), 'cond', t
        if hi == 0xC: return 1, 'XCH   A,' + r, '', None
        if hi == 0xD:
            if lo >= 8:
                t = rel(pc + 2, b1)
                return 2, 'DJNZ  %s,%04X' % (r, t), 'cond', t
            return 1, 'XCHD  A,' + r, '', None
        if hi == 0xE: return 1, 'MOV   A,' + r, '', None
        if hi == 0xF: return 1, 'MOV   %s,A' % r, '', None

    a16 = (b1 << 8) | b2
    T = {
        0x00: (1, 'NOP'), 0x03: (1, 'RR    A'), 0x04: (1, 'INC   A'), 0x13: (1, 'RRC   A'),
        0x14: (1, 'DEC   A'), 0x23: (1, 'RL    A'), 0x33: (1, 'RLC   A'),
        0x83: (1, 'MOVC  A,@A+PC'), 0x84: (1, 'DIV   AB'), 0x93: (1, 'MOVC  A,@A+DPTR'),
        0xA3: (1, 'INC   DPTR'), 0xA4: (1, 'MUL   AB'), 0xA5: (1, 'DB    A5h'),
        0xB3: (1, 'CPL   C'), 0xC3: (1, 'CLR   C'), 0xC4: (1, 'SWAP  A'), 0xD3: (1, 'SETB  C'),
        0xD4: (1, 'DA    A'), 0xE0: (1, 'MOVX  A,@DPTR'), 0xE2: (1, 'MOVX  A,@R0'),
        0xE3: (1, 'MOVX  A,@R1'), 0xE4: (1, 'CLR   A'), 0xF0: (1, 'MOVX  @DPTR,A'),
        0xF2: (1, 'MOVX  @R0,A'), 0xF3: (1, 'MOVX  @R1,A'), 0xF4: (1, 'CPL   A'),
    }
    if op in T:
        return T[op][0], T[op][1], '', None
    if op == 0x02: return 3, 'LJMP  %04X' % a16, 'jmp', a16
    if op == 0x12: return 3, 'LCALL %04X' % a16, 'call', a16
    if op == 0x22: return 1, 'RET', 'ret', None
    if op == 0x32: return 1, 'RETI', 'ret', None
    if op == 0x73: return 1, 'JMP   @A+DPTR', 'ijmp', None
    if op == 0x80:
        t = rel(pc + 2, b1)
        return 2, 'SJMP  %04X' % t, 'jmp', t
    if op in (0x10, 0x20, 0x30):
        t = rel(pc + 3, b2)
        return 3, '%-5s %s,%04X' % ({0x10: 'JBC', 0x20: 'JB', 0x30: 'JNB'}[op], bit(b1), t), 'cond', t
    if op in (0x40, 0x50, 0x60, 0x70):
        t = rel(pc + 2, b1)
        return 2, '%-5s %04X' % ({0x40: 'JC', 0x50: 'JNC', 0x60: 'JZ', 0x70: 'JNZ'}[op], t), 'cond', t
    if op == 0x05: return 2, 'INC   ' + d(b1), '', None
    if op == 0x15: return 2, 'DEC   ' + d(b1), '', None
    if lo == 4 and hi in ALU: return 2, '%-5s A,#%02Xh' % (ALU[hi], b1), '', None
    if lo == 5 and hi in ALU: return 2, '%-5s A,%s' % (ALU[hi], d(b1)), '', None
    if lo == 2 and hi in (4, 5, 6): return 2, '%-5s %s,A' % (ALU[hi], d(b1)), '', None
    if lo == 3 and hi in (4, 5, 6): return 3, '%-5s %s,#%02Xh' % (ALU[hi], d(b1), b2), '', None
    if op == 0x72: return 2, 'ORL   C,' + bit(b1), '', None
    if op == 0x82: return 2, 'ANL   C,' + bit(b1), '', None
    if op == 0xA0: return 2, 'ORL   C,/' + bit(b1), '', None
    if op == 0xB0: return 2, 'ANL   C,/' + bit(b1), '', None
    if op == 0x92: return 2, 'MOV   %s,C' % bit(b1), '', None
    if op == 0xA2: return 2, 'MOV   C,' + bit(b1), '', None
    if op == 0xB2: return 2, 'CPL   ' + bit(b1), '', None
    if op == 0xC2: return 2, 'CLR   ' + bit(b1), '', None
    if op == 0xD2: return 2, 'SETB  ' + bit(b1), '', None
    if op == 0x74: return 2, 'MOV   A,#%02Xh' % b1, '', None
    if op == 0x75: return 3, 'MOV   %s,#%02Xh' % (d(b1), b2), '', None
    if op == 0x85: return 3, 'MOV   %s,%s' % (d(b2), d(b1)), '', None
    if op == 0x90: return 3, 'MOV   DPTR,#%04Xh' % a16, '', None
    if op == 0xB4:
        t = rel(pc + 3, b2)
        return 3, 'CJNE  A,#%02Xh,%04X' % (b1, t), 'cond', t
    if op == 0xB5:
        t = rel(pc + 3, b2)
        return 3, 'CJNE  A,%s,%04X' % (d(b1), t), 'cond', t
    if op == 0xC0: return 2, 'PUSH  ' + d(b1), '', None
    if op == 0xD0: return 2, 'POP   ' + d(b1), '', None
    if op == 0xC5: return 2, 'XCH   A,' + d(b1), '', None
    if op == 0xD5:
        t = rel(pc + 3, b2)
        return 3, 'DJNZ  %s,%04X' % (d(b1), t), 'cond', t
    if op == 0xE5: return 2, 'MOV   A,' + d(b1), '', None
    if op == 0xF5: return 2, 'MOV   %s,A' % d(b1), '', None
    raise AssertionError('undecoded %02X' % op)


def bank(rom, n):
    return rom[n * 0x10000:(n + 1) * 0x10000]


def main():
    rom = open(sys.argv[1], 'rb').read()
    m = bank(rom, int(sys.argv[2]))
    pc = int(sys.argv[3], 16)
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 40
    for _ in range(n):
        ln, txt, kind, _t = decode(m, pc)
        print('%04X  %-9s %s' % (pc, m[pc:pc + ln].hex(), txt))
        pc += ln
        if kind in ('ret',) or txt.startswith(('LJMP', 'SJMP', 'AJMP', 'JMP')):
            print()


if __name__ == '__main__':
    main()
