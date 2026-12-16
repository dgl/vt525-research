#!/bin/sh
# Build the patched MAME vt5xx binary on macOS (Sonoma or later, Xcode 16.2 or later).
# Needs SDL 3, libpcap and pkg-config: either  brew install sdl3 pkg-config  (plus xcode-select --install)
# or  nix-shell -p sdl3 pkg-config git python3 gnumake libpcap
# After changing compiler (e.g. a different nix-shell), delete the stale precompiled header:
#   find BUILD_DIR/build -name "*.gch" -delete
# Usage: re/scripts/build-macos.sh [BUILD_DIR]     (default: ./mame-macos next to re/)
set -eu
pkg-config --exists sdl3 || { echo 'pkg-config cannot find sdl3 (see the top of this script)' >&2; exit 1; }
top=$(cd "$(dirname "$0")/../.." && pwd)
dir=${1:-$top/mame-macos}
base=701cae983fdc844788fb9f6b2a2a85100128d927

if [ ! -d "$dir/.git" ]; then
	git init -q "$dir"
	git -C "$dir" remote add origin https://github.com/mamedev/mame.git
fi
cd "$dir"
if ! git cat-file -e "$base^{commit}" 2>/dev/null; then
	git fetch --depth 1 origin "$base"
fi
git checkout -q -f "$base"
git clean -q -fd src scripts
git apply --index "$top/re/mame-vt525.patch"

# MAME's project generator is built first and its makefile asks for gcc by name
make -C 3rdparty/genie/build/gmake.darwin -f genie.make CC=clang CXX=clang++

make SUBTARGET=vt5xx SOURCES=src/mame/dec/vt520.cpp USE_LIBSDL=1 REGENIE=1 \
	OVERRIDE_CC=clang OVERRIDE_CXX=clang++ OVERRIDE_LD=clang++ -j"$(sysctl -n hw.ncpu)"

echo
echo "Built $dir/vt5xx. Run it with:"
echo "  cd $dir && ./vt5xx vt525 -rompath $top/roms -window"
echo "Serial on a socket: add  -comm1 null_modem -bitb socket.127.0.0.1:2323"
