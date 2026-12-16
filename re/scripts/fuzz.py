#!/usr/bin/env python3
"""Send hostile sequences to the emulated VT525 over Comm1 and report which ones upset the firmware.

fuzz.py CASEFILE [name-substring ...]

CASEFILE is a Python file defining CASES = [(name, bytes), ...]. After each case the harness sends
CAN, ST and a DSR (ESC[5n) and waits for ESC[0n. Verdicts:
  ok       answered
  reboot   an XON arrived that no XOFF preceded (the firmware sends XON when it starts up)
  malf     the DSR answer was 3 (malfunction) instead of 0
  hang     no answer; the emulator is restarted before the next case
XON/XOFF from the terminal is honoured. MAME runs unthrottled.
"""
import os, re, select, shutil, socket, subprocess, sys, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
PROBE = b'\x18\x1b\\\x1b[5n'
DSR = rb'(\x1b\[|\x9b)[03]n'
WAIT = float(os.environ.get('WAIT', '4'))       # wall seconds to wait for the probe answer


class Term:
    def __init__(self):
        srv = socket.socket()
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(('127.0.0.1', 0))
        srv.listen(1)
        env = dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
        nv = os.environ.get('NVRAM_DIR', '/tmp/claude-1000/s/415451981073/scratchpad/fuzznv')
        shutil.rmtree(nv, ignore_errors=True)     # every start is a factory-default terminal
        self.proc = subprocess.Popen(
            [os.path.join(root, 'mame', 'vt5xx'), 'vt525', '-rompath', os.path.join(root, 'roms'), '-video', 'none',
             '-sound', 'none', '-skip_gameinfo', '-nothrottle', '-nvram_directory', nv,
             '-comm1', 'null_modem', '-bitb', 'socket.127.0.0.1:%d' % srv.getsockname()[1]],
            cwd=os.path.join(root, 'run'), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        srv.settimeout(20)
        self.conn, _ = srv.accept()
        srv.close()
        self.xoff = False
        self.rx = bytearray()
        self.stray_xon = False
        # wait for the firmware to come up: it ignores input until its ports are configured
        t0 = time.time()
        while time.time() - t0 < 30:
            self.conn.sendall(b'\0\x1b[5n')
            if self.wait_for(DSR, 0.3):
                break
        else:
            raise RuntimeError('terminal never answered')
        time.sleep(0.3)
        self.pump(0.2)
        self.rx.clear()
        self.stray_xon = False

    def pump(self, timeout):
        r, _, _ = select.select([self.conn], [], [], timeout)
        if not r:
            return False
        d = self.conn.recv(4096)
        for b in d:
            if b == 0x13:
                self.xoff = True
            elif b == 0x11:
                if not self.xoff:
                    self.stray_xon = True
                self.xoff = False
            else:
                self.rx.append(b)
        return bool(d)

    def wait_for(self, what, timeout):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if re.search(what, self.rx):
                return True
            self.pump(0.02)
        return bool(re.search(what, self.rx))

    def send(self, data):
        for i in range(0, len(data), 64):
            t0 = time.time()
            while self.xoff and time.time() - t0 < WAIT:
                self.pump(0.05)
            self.conn.sendall(data[i:i + 64])
            self.pump(0.005)

    def close(self):
        self.proc.kill()
        self.proc.wait()
        self.conn.close()


def main():
    ns = {}
    exec(open(sys.argv[1]).read(), ns)
    cases = [c for c in ns['CASES'] if not sys.argv[2:] or any(s in c[0] for s in sys.argv[2:])]
    term = None
    bad = 0
    for name, data in cases:
        if term is None:
            term = Term()
        term.rx.clear()
        term.stray_xon = False
        term.send(data)
        term.send(PROBE)
        answered = term.wait_for(DSR, WAIT)
        reply = re.sub(rb'(\x1b\[|\x9b)0n', b'', bytes(term.rx))
        if answered and re.search(rb'(\x1b\[|\x9b)3n', reply):
            verdict = 'malf'    # DSR answers "malfunction"
        elif answered and not term.stray_xon:
            verdict = 'ok'
        elif term.stray_xon:
            verdict = 'reboot'
        else:
            verdict = 'hang'
        if verdict != 'ok':
            bad += 1
            # give a rebooting terminal time to come back, then start clean either way
            term.close()
            term = None
        print('%-7s %-40s %5d bytes  %s' % (verdict, name, len(data), repr(reply[:60]) if reply else ''), flush=True)
    if term:
        term.close()
    print('%d of %d cases not ok' % (bad, len(cases)))


main()
