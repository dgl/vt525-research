#!/usr/bin/env python3
"""Run the VT525 model for N instructions, then dump state for offline analysis.

Usage: rundump.py ROM N OUTDIR      writes mem.bin (2 MB linear RAM), regs.bin (7Fxx last
written), iram.bin, wlog.txt (per-register write history), summary.txt
"""
import sys, os, io, collections, contextlib
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import vt525

rom = open(sys.argv[1], 'rb').read()
n = int(sys.argv[2])
out = sys.argv[3]
os.makedirs(out, exist_ok=True)
cpu = vt525.Vt525(rom)
pcs = collections.Counter()
try:
    while cpu.insn < n:
        if cpu.insn > n - 20000:
            pcs[(cpu.bank(), cpu.pc)] += 1
        cpu.step()
except Exception as e:
    print('STOP', repr(e), cpu.here())
open(out + '/mem.bin', 'wb').write(cpu.mem)
open(out + '/regs.bin', 'wb').write(cpu.regs)
open(out + '/iram.bin', 'wb').write(cpu.ram)
with open(out + '/wlog.txt', 'w') as f:
    for r in sorted(cpu.wlog):
        f.write('%02X: %s\n' % (r, ' '.join('%02X' % v for v in cpu.wlog[r])))
with open(out + '/summary.txt', 'w') as f, contextlib.redirect_stdout(f):
    vt525.summary(cpu, rom, pcs)
    print('page=%02X dac=%s' % (cpu.page, cpu.dac.pal[:16]))
