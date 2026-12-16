#!/bin/sh
# Instruction trace from MAME's vt525 driver, in the format tracecmp.py wants.
# usage: mametrace.sh rompath start end out.log   (rompath holds vt525/23-011ed-00.e23)
rompath=$(cd "$1" && pwd); out=$4
top=$(cd "$(dirname "$0")/.." && pwd)
rm -f "$out"
cd "$top/run" && TRACE="$2,$3,$out" \
    TRACEFMT='"T %X %04X %02X %02X %02X %04X %02X %02X %02X\n",(p1>>4)&7,pc,a,psw,sp,dptr,b,r0,r1' \
    DUMP_AFTER=$(echo "$3 + 0.2" | bc) DUMP_FILE=/dev/null SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
    ../mame/vt5xx vt525 -rompath "$rompath" -video none -sound none -nothrottle -skip_gameinfo -str 200 \
    -autoboot_script ../re/scripts/mame_dump.lua -debug -debugger none >/dev/null 2>&1
