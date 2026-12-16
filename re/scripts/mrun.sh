#!/bin/sh
# Run the vt525 driver headless for $1 emulated seconds and dump RAM to $2 (and $2.iram).
# Extra arguments are passed to MAME.
secs=$1; out=$2; shift 2
cd "$(dirname "$0")/../../run" || exit 1
DUMP_AFTER=$secs DUMP_FILE=$out SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ../mame/vt5xx vt525 -rompath ../roms -video none -sound none -nothrottle -skip_gameinfo \
  -autoboot_script ../re/scripts/mame_dump.lua "$@" 2>&1 | grep -v "ALSA\|doesn't make much sense"
