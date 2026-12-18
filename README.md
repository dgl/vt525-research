This is mostly Claude generated research into the behaviour of the DEC VT525
terminal.

Reverse engineering:
* [hardware.md](re/notes/hardware.md)
* [asic-registers.md](re/notes/asic-registers.md)
* [firmware-audit.md](re/notes/firmware-audit.md) -- the CPU is a Intel 8032, so code execution generally isn't possible, but there's still some places where state can be overwritten unexpectedly. But the flexibility of the escape sequences supported by the VT525 is more of a problem in a modern environment.
* [charsets.md](re/notes/charsets.md)
* [tdsmp.md](re/notes/tdsmp.md) -- TD/SMP protocol (SSU), with much input from https://github.com/mmastrac/blaze/blob/main/architecture/SSU.md

Running VT525:
* MAME support: [mame-vt525.patch](re/mame-vt525.patch) -- to be upstreamed, but needs more work and a lot of understanding.
* [XVT525](frontends/x11) (to be split into its own repo), a semi-faithful emulation of a VT525, running on X11 (supports more than the MAME patch)

Tools:
* [vtaltkeys](tools/vtaltkeys) -- set alt + key to send ESC + key
* [ssumux.py](tools/ssumux.py) -- SSU multiplexer, tested on a real VT520

Credits:
* This VCFef thread: https://forum.vcfed.org/index.php?threads/vt-525-information.1253533/
* https://github.com/mmastrac/blaze
