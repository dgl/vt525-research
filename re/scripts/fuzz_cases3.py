# DECRSTS (restore terminal state): the report from DECRQTSR is 169 bytes, two characters each (low nibble first),
# last byte = checksum (55h + sum of the first 336 characters + checksum == 0). The firmware checks only the length
# and checksum, then copies the bytes into its settings. Corrupt one byte at a time and exercise the screen.
import os
E = b'\x1b'; CSI = E + b'['; DCS = E + b'P'; ST = E + b'\\'
S = os.environ.get('SCRATCH', '/tmp/claude-1000/s/415451981073/scratchpad')
raw = open(os.path.join(S, 'tsr.bin'), 'rb').read()
state = bytearray((raw[i] & 15) | ((raw[i + 1] & 15) << 4) for i in range(0, 336, 2))

def blob(b):
    chars = b''.join(bytes([0x40 | (x & 15), 0x40 | (x >> 4)]) for x in b)
    ck = (-(0x55 + sum(chars))) & 0xff
    return DCS + b'1$p' + chars + bytes([0x40 | (ck & 15), 0x40 | (ck >> 4)]) + ST

EXERCISE = (CSI + b'H' + b'A' * 200 + CSI + b'999;999H' + b'B' * 20 + b'\n' * 40 + CSI + b'5;5H' + CSI + b'20@' + CSI + b'20P'
            + CSI + b'3L' + CSI + b'3M' + b'\t\t\t' + E + b'7' + CSI + b'J' + CSI + b'1J' + E + b'8' + E + b'#6' + b'C' * 100 + E + b'#5'
            + CSI + b'?3h' + b'D' * 300 + CSI + b'?3l' + CSI + b'2J' + CSI + b'1;31;44mE' + CSI + b'0m' + E + b'M' * 3 + CSI + b'1 P' + CSI + b'U' + CSI + b'V')

CASES = [('valid blob', blob(state) + EXERCISE)]
for i in range(len(state)):
    for v in (0xff, 0x80, 0x7f, state[i] ^ 0x01):
        if v == state[i]:
            continue
        b = bytearray(state); b[i] = v
        CASES.append(('byte %3d %02X->%02X' % (i, state[i], v), blob(b) + EXERCISE + blob(state)))
for name, b in (('all FF', b'\xff' * 168), ('all 00', bytes(168)), ('all 7F', b'\x7f' * 168), ('all AA', b'\xaa' * 168)):
    CASES.append((name, blob(b) + EXERCISE + blob(state)))
