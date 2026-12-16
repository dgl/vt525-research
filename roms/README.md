# ROM images (not committed)

Place firmware images here. Everything in this directory except this file is gitignored.

| File | Expected | Notes |
|---|---|---|
| `vt520/23-010ed-00.e20` | 524288 bytes, CRC32 `2502cc22`, SHA1 `0437c3107412f69e09d050fef003f2a81d8a3163` | MAME `vt520` set, dumped from a VT520-A4 |
| `vt525/<name>` | unknown | VT525 image; record chip label, board location and provenance here once known |

MAME looks for sets under `-rompath`, so run it with `-rompath /home/dgl/term/roms`.
