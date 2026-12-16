# VT525 hardware facts

Evidence key: **[VCF]** = gslick's thread "VT-525 Information", VCF forums, Jun 2025 (PDF kept
in the project root; board photos, IC list, counter measurements). **[ROM]** = seen in the
firmware image. **[DOC]** = DEC/Boundless manuals. **[INF]** = our inference, not confirmed.

## Board

Logic board 54-23446-01, PCB etch 5023445-01. [VCF]

| Ref | Part | Role |
|---|---|---|
| E1 | Philips P80C32IBPN | CPU (ROMless 8032, 256 bytes IRAM, 3 timers) |
| E2, E5 | SN74F373 | E2: address latch (P0 -> ROM A0-7). E5: latches P1.4-6 -> ROM A16-18. Both LE = ALE |
| E3, E24 | 74F244 | buffers |
| E4 | Toshiba TC160G41AF | gate array: video, and [INF] UARTs, keyboard, parallel (no other chip does these) |
| E6 | unpopulated DIP-32 | [INF] alternate ROM/flash footprint |
| E7, E9, E22 | M5M44256BJ-7 | 3 x 256K x 4 DRAM = 12 bits x 256K (VT520 has only 2) |
| E8 | Atmel 24C164 | 16 Kbit two-wire (I2C) EEPROM = NVRAM |
| E10, E15 | uA9636AC | EIA-423 drivers (Comm2/3 MMJ) |
| E11 | MC1488 | EIA-232 driver (Comm1) |
| E12, E21 | SN75146 | differential receivers |
| E13, E14 | DS1489 | EIA-232 receivers |
| E16 | 74HCT14 | Schmitt inverters |
| E17 | DM7406 | open-collector inverters ([INF] PS/2 clock/data and/or parallel) |
| E19 | 74F245 | bus transceiver |
| E23 | DEC 23-011ED-00 | 512K mask ROM, label "(C)DEC94 23-011ED-00 9634 D" |
| E26 | SN74F32 | OR gates |
| E29 | Brooktree Bt481AKPJ110 | 256-entry palette RAMDAC |

## ROM banking [VCF, ROM]

P1.4 -> ROM A16, P1.5 -> A17, P1.6 -> A18, through E5 latched on ALE. Eight 64K banks.
P1 resets to 0xFF, so execution starts in **bank 7** (matches MAME stub using the top 64K).
Every bank has an `LJMP` at 0x0000 and identical interrupt-vector stubs from 0x0003. [ROM]

## Clocks and video timing [VCF, measured with frequency counter]

- Y2 = 39.629 MHz into gate array pin 56. This is the dot clock.
- CPU XTAL1 = Y2 / 2 = 19.8145 MHz (divider inside the gate array).
- Horizontal total 1045 pixels -> 37.922 kHz.
- Vertical total 520 lines -> 72.928 Hz.
- Sync widths and porches not measured.
- Visible 802 x 480. [DOC]

MAME's stub uses 20 MHz and 50 Hz; both wrong for the VT525. Whether the VT520 uses the same
crystal is unknown (MAME's comment mentions a 43.320 MHz crystal "near by").

## ROM image

`roms/vt525/VT-525_E23_23-011ED-00_V2.1.BIN`, 524288 bytes, CRC32 `5410d3f3`,
SHA1 `ccb77356fd198255970fca2e14560d449f597175`. Dumped by gslick, posted to VCF 2025-06-30.
Firmware reports V2.1 (string "V2.10" in ROM; Set-Up status line shows "VT525 V2.1").

## Other [DOC]

PS/2 keyboard; Comm1 EIA-232 (DB25 x2), Comm2/3 EIA-423 MMJ, to 115.2K; Centronics parallel;
16 colours from 4096; self-test error codes 1-11 (NVR, Comm1-3 data/controls, keyboard,
parallel, ROM cartridge, parallel test module) [ROM strings].
