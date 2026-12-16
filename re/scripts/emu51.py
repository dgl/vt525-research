#!/usr/bin/env python3
"""Small 8032 interpreter for tracing VT5xx firmware. Not fast, but fully scriptable.

Subclass Cpu and override xr/xw (XDATA), pin_r (port pins), port_w, sbuf_w.
ROM is banked by P1.4-6 as on the VT525 board.
"""

CYC = [int(c) for c in (
    "1221111111111111" "2221111111111111" "2221111111111111" "2221111111111111"
    "2212111111111111" "2212111111111111" "2212111111111111" "2222121111111111"
    "2222422222222222" "2222111111111111" "2212412222222222" "2211222222222222"
    "2211111111111111" "2211121122222222" "2222111111111111" "2222111111111111")]

P0, SP, DPL, DPH, PCON, TCON, TMOD, TL0, TL1, TH0, TH1 = 0x80, 0x81, 0x82, 0x83, 0x87, 0x88, 0x89, 0x8A, 0x8B, 0x8C, 0x8D
P1, SCON, SBUF, P2, IE, P3, IP = 0x90, 0x98, 0x99, 0xA0, 0xA8, 0xB0, 0xB8
T2CON, RCAP2L, RCAP2H, TL2, TH2, PSW, ACC, B = 0xC8, 0xCA, 0xCB, 0xCC, 0xCD, 0xD0, 0xE0, 0xF0
PORTS = (P0, P1, P2, P3)


class Cpu:
    def __init__(self, rom):
        self.rom = rom
        self.ram = bytearray(256)       # internal RAM 00-FF (indirect)
        self.sfr = bytearray(256)       # index by direct address 80-FF
        self.reset()

    def reset(self):
        self.pc = 0
        self.cycles = 0
        self.insn = 0
        for i in range(128, 256):
            self.sfr[i] = 0
        for p in PORTS:
            self.sfr[p] = 0xFF
        self.sfr[SP] = 7
        self.in_service = []            # stack of priority levels being serviced
        self.rxbuf = None
        self.code = memoryview(self.rom)[self.bank() << 16:]

    # ---- hooks -------------------------------------------------------
    def xr(self, a): return 0xFF
    def xw(self, a, v): pass
    def pin_r(self, port): return 0xFF  # external pin levels, ANDed with latch
    def port_w(self, port, v): pass
    def sbuf_w(self, v): pass

    # ---- memory ------------------------------------------------------
    def bank(self):
        return (self.sfr[P1] >> 4) & 7

    def fetch(self):
        v = self.code[self.pc]
        self.pc = (self.pc + 1) & 0xFFFF
        return v

    def rd(self, a, rmw=False):
        if a < 0x80:
            return self.ram[a]
        if a in PORTS and not rmw:
            return self.sfr[a] & self.pin_r(a)
        if a == PSW:
            p = bin(self.sfr[ACC]).count('1') & 1
            return (self.sfr[PSW] & 0xFE) | p
        if a == SBUF:
            v = self.rxbuf if self.rxbuf is not None else 0
            return v
        return self.sfr[a]

    def wr(self, a, v):
        if a < 0x80:
            self.ram[a] = v
            return
        self.sfr[a] = v
        if a == P1:
            self.code = memoryview(self.rom)[((v >> 4) & 7) << 16:]
            self.port_w(a, v)
        elif a in PORTS:
            self.port_w(a, v)
        elif a == SBUF:
            self.sbuf_w(v)
            self.sfr[SCON] |= 2        # TI immediately

    def bit_r(self, b, rmw=False):
        a = (0x20 + (b >> 3)) if b < 0x80 else (b & 0xF8)
        return (self.rd(a, rmw) >> (b & 7)) & 1

    def bit_w(self, b, v):
        a = (0x20 + (b >> 3)) if b < 0x80 else (b & 0xF8)
        x = self.rd(a, True)
        m = 1 << (b & 7)
        self.wr(a, (x | m) if v else (x & ~m & 0xFF))

    def reg(self, n):
        return self.ram[(self.sfr[PSW] & 0x18) | n]

    def setreg(self, n, v):
        self.ram[(self.sfr[PSW] & 0x18) | n] = v

    @property
    def a(self): return self.sfr[ACC]
    @a.setter
    def a(self, v): self.sfr[ACC] = v & 0xFF

    @property
    def c(self): return self.sfr[PSW] >> 7
    @c.setter
    def c(self, v): self.sfr[PSW] = (self.sfr[PSW] & 0x7F) | (0x80 if v else 0)

    @property
    def dptr(self): return (self.sfr[DPH] << 8) | self.sfr[DPL]
    @dptr.setter
    def dptr(self, v):
        self.sfr[DPH] = (v >> 8) & 0xFF
        self.sfr[DPL] = v & 0xFF

    def push(self, v):
        s = (self.sfr[SP] + 1) & 0xFF
        self.sfr[SP] = s
        self.ram[s] = v

    def pop(self):
        s = self.sfr[SP]
        self.sfr[SP] = (s - 1) & 0xFF
        return self.ram[s]

    # ---- ALU ---------------------------------------------------------
    def add(self, v, cin):
        a = self.a
        r = a + v + cin
        psw = self.sfr[PSW] & 0x3B
        if r > 0xFF: psw |= 0x80
        if (a & 15) + (v & 15) + cin > 15: psw |= 0x40
        if (~(a ^ v) & (a ^ r)) & 0x80: psw |= 0x04
        self.sfr[PSW] = psw
        self.a = r

    def sub(self, v, cin):
        a = self.a
        r = a - v - cin
        psw = self.sfr[PSW] & 0x3B
        if r < 0: psw |= 0x80
        if (a & 15) - (v & 15) - cin < 0: psw |= 0x40
        if ((a ^ v) & (a ^ r)) & 0x80: psw |= 0x04
        self.sfr[PSW] = psw
        self.a = r

    def operand(self, lo):
        """Source operand for low nibble 4..F (imm, direct, @Ri, Rn)."""
        if lo == 4: return self.fetch()
        if lo == 5: return self.rd(self.fetch())
        if lo < 8: return self.ram[self.reg(lo - 6)]
        return self.reg(lo - 8)

    def relj(self, off):
        self.pc = (self.pc + (off - 256 if off & 0x80 else off)) & 0xFFFF

    # ---- execution ---------------------------------------------------
    def step(self):
        self.check_irq()
        op = self.fetch()
        hi, lo = op >> 4, op & 15
        n = CYC[op]
        self.insn += 1

        if lo == 1:                                     # AJMP / ACALL
            b1 = self.fetch()
            t = (self.pc & 0xF800) | ((op >> 5) << 8) | b1
            if hi & 1:
                self.push(self.pc & 0xFF); self.push(self.pc >> 8)
            self.pc = t
        elif lo >= 4 and hi in (2, 3, 4, 5, 6, 9):      # ALU A,src
            v = self.operand(lo)
            if hi == 2: self.add(v, 0)
            elif hi == 3: self.add(v, self.c)
            elif hi == 4: self.a = self.a | v
            elif hi == 5: self.a = self.a & v
            elif hi == 6: self.a = self.a ^ v
            else: self.sub(v, self.c)
        elif lo >= 6:
            self.reg_ops(hi, lo)
        else:
            self.misc(op)

        self.tick(n)

    def reg_ops(self, hi, lo):
        ind = lo < 8
        r = lo - 6 if ind else lo - 8

        def get():
            return self.ram[self.reg(r)] if ind else self.reg(r)

        def put(v):
            v &= 0xFF
            if ind: self.ram[self.reg(r)] = v
            else: self.setreg(r, v)

        if hi == 0: put(get() + 1)
        elif hi == 1: put(get() - 1)
        elif hi == 7: put(self.fetch())
        elif hi == 8: self.wr(self.fetch(), get())
        elif hi == 0xA: put(self.rd(self.fetch()))
        elif hi == 0xB:
            v = self.fetch(); off = self.fetch(); x = get()
            self.c = x < v
            if x != v: self.relj(off)
        elif hi == 0xC:
            x = get(); put(self.a); self.a = x
        elif hi == 0xD:
            if ind:
                x = get(); a = self.a
                put((x & 0xF0) | (a & 15)); self.a = (a & 0xF0) | (x & 15)
            else:
                off = self.fetch(); x = (get() - 1) & 0xFF
                put(x)
                if x: self.relj(off)
        elif hi == 0xE: self.a = get()
        elif hi == 0xF: put(self.a)
        else: raise AssertionError

    def misc(self, op):
        f = self.fetch
        if op == 0x00: pass
        elif op == 0x02: h = f(); self.pc = (h << 8) | f()
        elif op == 0x12:
            h = f(); l = f()
            self.push(self.pc & 0xFF); self.push(self.pc >> 8)
            self.pc = (h << 8) | l
        elif op == 0x22:
            h = self.pop(); self.pc = (h << 8) | self.pop()
        elif op == 0x32:
            h = self.pop(); self.pc = (h << 8) | self.pop()
            if self.in_service: self.in_service.pop()
        elif op == 0x03: a = self.a; self.a = (a >> 1) | ((a & 1) << 7)
        elif op == 0x13: a = self.a; c = self.c; self.c = a & 1; self.a = (a >> 1) | (c << 7)
        elif op == 0x23: a = self.a; self.a = (a << 1) | (a >> 7)
        elif op == 0x33: a = self.a; c = self.c; self.c = a >> 7; self.a = (a << 1) | c
        elif op == 0x04: self.a = self.a + 1
        elif op == 0x14: self.a = self.a - 1
        elif op == 0x05: d = f(); self.wr(d, (self.rd(d, True) + 1) & 0xFF)
        elif op == 0x15: d = f(); self.wr(d, (self.rd(d, True) - 1) & 0xFF)
        elif op == 0x10:
            b = f(); off = f()
            if self.bit_r(b, True): self.bit_w(b, 0); self.relj(off)
        elif op == 0x20:
            b = f(); off = f()
            if self.bit_r(b): self.relj(off)
        elif op == 0x30:
            b = f(); off = f()
            if not self.bit_r(b): self.relj(off)
        elif op == 0x40:
            off = f()
            if self.c: self.relj(off)
        elif op == 0x50:
            off = f()
            if not self.c: self.relj(off)
        elif op == 0x60:
            off = f()
            if self.a == 0: self.relj(off)
        elif op == 0x70:
            off = f()
            if self.a != 0: self.relj(off)
        elif op == 0x80: off = f(); self.relj(off)
        elif op in (0x42, 0x52, 0x62):
            d = f(); x = self.rd(d, True); a = self.a
            self.wr(d, (x | a) if op == 0x42 else (x & a) if op == 0x52 else (x ^ a))
        elif op in (0x43, 0x53, 0x63):
            d = f(); v = f(); x = self.rd(d, True)
            self.wr(d, (x | v) if op == 0x43 else (x & v) if op == 0x53 else (x ^ v))
        elif op == 0x72: self.c = self.c | self.bit_r(f())
        elif op == 0x82: self.c = self.c & self.bit_r(f())
        elif op == 0xA0: self.c = self.c | (1 - self.bit_r(f()))
        elif op == 0xB0: self.c = self.c & (1 - self.bit_r(f()))
        elif op == 0x92: self.bit_w(f(), self.c)
        elif op == 0xA2: self.c = self.bit_r(f())
        elif op == 0xB2: b = f(); self.bit_w(b, 1 - self.bit_r(b, True))
        elif op == 0xC2: self.bit_w(f(), 0)
        elif op == 0xD2: self.bit_w(f(), 1)
        elif op == 0xB3: self.c = 1 - self.c
        elif op == 0xC3: self.c = 0
        elif op == 0xD3: self.c = 1
        elif op == 0x73: self.pc = (self.a + self.dptr) & 0xFFFF
        elif op == 0x74: self.a = f()
        elif op == 0x75: d = f(); self.wr(d, f())
        elif op == 0x85: s = f(); d = f(); self.wr(d, self.rd(s))
        elif op == 0x90: h = f(); self.dptr = (h << 8) | f()
        elif op == 0x83: self.a = self.code[(self.a + self.pc) & 0xFFFF]
        elif op == 0x93: self.a = self.code[(self.a + self.dptr) & 0xFFFF]
        elif op == 0x84:
            a, b = self.a, self.sfr[B]
            psw = self.sfr[PSW] & 0x7B
            if b == 0: psw |= 4
            else: self.a = a // b; self.sfr[B] = a % b
            self.sfr[PSW] = psw
        elif op == 0xA4:
            r = self.a * self.sfr[B]
            self.a = r; self.sfr[B] = r >> 8
            self.sfr[PSW] = (self.sfr[PSW] & 0x7B) | (4 if r > 0xFF else 0)
        elif op == 0xA3: self.dptr = (self.dptr + 1) & 0xFFFF
        elif op == 0xB4 or op == 0xB5:
            v = f() if op == 0xB4 else self.rd(f())
            off = f(); a = self.a
            self.c = a < v
            if a != v: self.relj(off)
        elif op == 0xC0: self.push(self.rd(f()))
        elif op == 0xD0: self.wr(f(), self.pop())
        elif op == 0xC4: a = self.a; self.a = (a << 4) | (a >> 4)
        elif op == 0xC5: d = f(); x = self.rd(d, True); self.wr(d, self.a); self.a = x
        elif op == 0xD4:
            a = self.a; c = self.c
            if (a & 15) > 9 or (self.sfr[PSW] & 0x40): a += 6
            if a > 0xFF: c = 1
            if ((a >> 4) & 15) > 9 or c: a += 0x60
            if a > 0xFF: c = 1
            self.a = a; self.c = c
        elif op == 0xD5:
            d = f(); off = f(); x = (self.rd(d, True) - 1) & 0xFF
            self.wr(d, x)
            if x: self.relj(off)
        elif op == 0xE0: self.a = self.xr(self.dptr)
        elif op == 0xF0: self.xw(self.dptr, self.a)
        elif op in (0xE2, 0xE3): self.a = self.xr((self.sfr[P2] << 8) | self.reg(op & 1))
        elif op in (0xF2, 0xF3): self.xw((self.sfr[P2] << 8) | self.reg(op & 1), self.a)
        elif op == 0xE4: self.a = 0
        elif op == 0xF4: self.a = self.a ^ 0xFF
        elif op == 0xE5: self.a = self.rd(f())
        elif op == 0xF5: self.wr(f(), self.a)
        else: raise AssertionError('op %02X at %04X' % (op, self.pc - 1))

    # ---- timers and interrupts ----------------------------------------
    def tick(self, n):
        self.cycles += n
        s = self.sfr
        tcon = s[TCON]
        if tcon & 0x10:                                 # TR0
            mode = s[TMOD] & 3
            if mode == 1 or mode == 0:
                v = ((s[TH0] << 8) | s[TL0]) + n
                if v > 0xFFFF: v &= 0xFFFF; s[TCON] |= 0x20
                s[TH0] = v >> 8; s[TL0] = v & 0xFF
            elif mode == 2:
                v = s[TL0] + n
                if v > 0xFF: v = s[TH0] + (v & 0xFF); s[TCON] |= 0x20
                s[TL0] = v & 0xFF
        if tcon & 0x40:                                 # TR1
            mode = (s[TMOD] >> 4) & 3
            if mode == 1 or mode == 0:
                v = ((s[TH1] << 8) | s[TL1]) + n
                if v > 0xFFFF: v &= 0xFFFF; s[TCON] |= 0x80
                s[TH1] = v >> 8; s[TL1] = v & 0xFF
            elif mode == 2:
                v = s[TL1] + n
                if v > 0xFF: v = s[TH1] + (v & 0xFF); s[TCON] |= 0x80
                s[TL1] = v & 0xFF
        if s[T2CON] & 0x04:                             # TR2, auto-reload only
            v = ((s[TH2] << 8) | s[TL2]) + n
            if v > 0xFFFF:
                v = ((s[RCAP2H] << 8) | s[RCAP2L]) + (v & 0xFFFF)
                if not (s[T2CON] & 0x30): s[T2CON] |= 0x80
            s[TH2] = (v >> 8) & 0xFF; s[TL2] = v & 0xFF

    def irq_sources(self):
        """Yield (ie_bit, vector, clear_fn) for pending sources in natural priority order."""
        s = self.sfr
        pins = self.pin_r(P3) & s[P3]
        tcon = s[TCON]
        # level-triggered externals follow the pin; edge-triggered latch IE flag via set_int()
        ie0 = (tcon & 2) if (tcon & 1) else not (pins & 4)
        ie1 = (tcon & 8) if (tcon & 4) else not (pins & 8)
        return ((0, 0x03, ie0, 0xFD if tcon & 1 else 0xFF),
                (1, 0x0B, tcon & 0x20, 0xDF),
                (2, 0x13, ie1, 0xF7 if tcon & 4 else 0xFF),
                (3, 0x1B, tcon & 0x80, 0x7F),
                (4, 0x23, s[SCON] & 3, None),
                (5, 0x2B, s[T2CON] & 0xC0, None))

    def set_int(self, n):
        """Falling edge on INTn."""
        self.sfr[TCON] |= 2 if n == 0 else 8

    def check_irq(self):
        ie = self.sfr[IE]
        if not ie & 0x80:
            return
        cur = self.in_service[-1] if self.in_service else -1
        if cur >= 1:
            return
        ip = self.sfr[IP]
        best = None
        for bit, vec, pend, clr in self.irq_sources():
            if pend and (ie >> bit) & 1:
                pri = (ip >> bit) & 1
                if pri > cur and (best is None or pri > best[0]):
                    best = (pri, vec, clr)
        if best is None:
            return
        pri, vec, clr = best
        if clr is not None:
            self.sfr[TCON] &= clr
        self.in_service.append(pri)
        self.push(self.pc & 0xFF); self.push(self.pc >> 8)
        self.pc = vec
        self.tick(2)
