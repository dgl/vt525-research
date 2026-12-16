#!/usr/bin/env python3
"""Run the MAME vt525 driver headless with Comm1 on a socket, send bytes, show the reply and screen.

serial_test.py SECONDS DUMPFILE 'python-bytes-literal' [send-at-seconds] [extra mame args...]
e.g. serial_test.py 40 /tmp/x.bin 'b"Hello\\r\\n\\x1b[c"' 3

The literal may also be a list of (seconds, bytes) pairs. Times are emulated seconds; the machine runs at
SPEED times real time (default 5). The first byte the terminal receives only dismisses the self-test
message and makes it repaint, so a NUL is sent one second before the first payload.
"""
import ast, os, socket, subprocess, sys, threading, time

secs, dump, payload = sys.argv[1], sys.argv[2], ast.literal_eval(sys.argv[3])
delay = float(sys.argv[4]) if len(sys.argv) > 4 else 3.0
speed = float(os.environ.get('SPEED', '5'))
if isinstance(payload, bytes):
    payload = [(delay, payload)]
sends = sorted([(payload[0][0] - 1.0, b'\0')] + list(payload))
extra = sys.argv[5:]
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))

srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(('127.0.0.1', 0))
srv.listen(1)
port = srv.getsockname()[1]
got = bytearray()

def serve():
    conn, _ = srv.accept()
    print("connected", file=sys.stderr)
    conn.settimeout(0.02)
    t0 = time.time()
    while True:
        while sends and (time.time() - t0) * speed >= sends[0][0]:
            conn.sendall(sends.pop(0)[1])
        try:
            d = conn.recv(4096)
            if not d:
                break
            got.extend(d)
        except socket.timeout:
            pass
        except OSError:
            break

threading.Thread(target=serve, daemon=True).start()
env = dict(os.environ, DUMP_AFTER=secs, DUMP_FILE=dump, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
cmd = [os.path.join(root, 'mame', 'vt5xx'), 'vt525', '-rompath', os.path.join(root, 'roms'), '-video', 'none', '-sound', 'none',
       '-skip_gameinfo', '-speed', str(speed), '-autoboot_script', os.path.join(here, 'mame_dump.lua'),
       '-comm1', 'null_modem', '-bitb', 'socket.127.0.0.1:%d' % port] + extra
subprocess.run(cmd, cwd=os.path.join(root, 'run'), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.3)
print('received from terminal:', bytes(got))
