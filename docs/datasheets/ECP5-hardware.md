# ECP5 LFE5U-25F: balls, decoupling, configuration pins

For the array board (`../boards/array.md` 3, 4). Read on 2026-12-24 from Lattice's public copies
(`https://www.latticesemi.com/api/document/download?id=N`):

| Document | id | Local file | sha256 |
|---|---|---|---|
| FPGA-TN-02038-2.1, ECP5 hardware checklist | 50482 | `FPGA-TN-02038.pdf` | 7b32b411d44a9b585972ea43583c9000fdb596f5322e4c9c5f3182591c44feae |
| FPGA-TN-02039-2.6, sysCONFIG | 50462 | `FPGA-TN-02039.pdf` | ec48c3ab291485b229460abd70983ed8d6734577f61edb1d63c96876d2723a2e |
| FPGA-TN-02032-1.4, sysI/O | 50464 | `FPGA-TN-02032.pdf` | 47830ffc0c7a879c8458431a1861c82a7656d0015092826337a317a6b08ee5cc |
| FPGA-SC-02033-2.0, ECP5U-25 pinout (CSV) | 50485 | `ECP5U-25-pinout.csv` | b7ed83dc233a8c340d1e65ed75edff375467a4255ad34b403114d0695287730c |

## caBGA256 balls (pinout CSV)

- CCLK/MCLK N9, PROGRAMN R9, INITN T9, DONE P9, CFG0 N10, CFG1 P10, CFG2 R10.
- TDO M10, TCK T10, TDI R11, TMS T11. D0/MOSI T8, D1/MISO T7, IO2 M7, IO3 N7, CSSPIN N8, SN R8.
- VCC G6 G7 G9 L8 L9 L10; VCCAUX G11 L7; VCCIO0 F6 F7; 1 F10 F11; 2 H11 J11; 3 K11 L11; 6 J6 J7;
  7 H6 H7; 8 L6.
- GND (27): A1 A16 D2 D15 F8 F9 G8 G10 H1 H8 H9 H10 H16 J8 J9 J10 K6 K7 K8 K9 K10 N2 N15 T1 T5 T12 T16.
- LFE5U has no separate PLL supply pins.

## Checklist (TN-02038)

- VCC 3 x 10 uF + 100 nF per pin; VCCAUX through a 120 ohm bead, 10 uF + 100 nF per pin; each VCCIO
  10 uF + 100 nF per pin (unused: 1 uF, tied to a rail). X5R/X7R. Regulators within 3 %.
- VCCIO8 up before or with VCC and VCCAUX.
- TDI, TMS, TDO 4.7 k to VCCIO8, TCK 4.7 k down. PROGRAMN, INITN 4.7 k up; DONE 4.7 k up. MCLK 510
  ohm-1 k up, 22-80 ohm in series near the driver. CSSPIN 4.7-10 k up. CFG pins 1-10 k up or 0 ohm
  to ground.

## Configuration (TN-02039)

- CFG[2:0] = 010: master SPI. JTAG works in every mode.
- LFE5-25 uncompressed bitstream at most 5.42 Mbit; 8 Mbit flash, 16 for dual boot.

## I/O (TN-02032)

- Top and bottom banks can be hot-socketed; left and right (2, 3, 6, 7) cannot: clamp always on.
- Default `PULLMODE` is DOWN.

## Not checked

- The state of the balls of a blank device (assumed tri-state with a weak pull-down).
