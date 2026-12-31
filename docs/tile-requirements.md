# Tile: requirements for the 32-microphone test board

Why each is here: [`test-plan.md`](test-plan.md). Schematic: `hardware/tile/`, checked by `lib-tools/check_tile.py`;
the board there is still the older one, without FPGA. **[S]**
sourced, **[C]** calculated, **[E]** estimated or our choice.

## Changed on 2026-12-31: goes before what is said below, which is to be brought in line when the board is drawn
- **It is a small camera now, not only a test board.** A hole of 20 mm in the middle for a camera (a phone's lens or the USB camera), no part or track
  within 1 mm of it, nothing higher than 2 mm within 5 mm.
- **Microphones on a circle of 80 mm** round it, nearest port 14.5 mm from the centre, 6.5 mm or more apart: spot 13 / 7 degrees at 20 / 40 kHz, worst ghost -9 to -10
  dB [C, random search]. New positions by `agent-loop/array/optimise.py`, in pairs that can share a data line; written to `docs/array-32.csv`.
- **All 32 of one type, SPH0655LM4H-1, holes 0.8 mm** as on the array: two types or holes on one board would blur the picture. The other type
  (SPH0641LU4H-1, same footprint) goes on one of the five boards, for comparison.
- FPGA: LFE5U-25F-**6**BG256C (C1521614, about $15, 153 in stock) if the timing holds at speed 6 with 32 microphones, network and USB; else the array's -7.
- Screw places so that a plate, a phone holder or the camera's front fits; the sound side stays flat.

## Board

- A disc of 66 mm round the patch with a tab for the electronics; 4 layers, solid ground plane, 1.0 mm.
- **Sound side bare and flat**: no parts; the pins of jack, terminal and USB-C stand out, at the tab's far end only. Everything SMT on the other side,
  which is the front (F.Cu) in KiCad. "Front" below is the sound side.
- Quantity: 5, all assembled (160 microphones).
- No board wash, no ultrasonic cleaning; at most 3 reflows [S] datasheets.

## Microphones and positions

- 16 SPH0655LM4H-1 (LCSC C22376158) and 16 SPH0641LU4H-1 (C2879853: not at LCSC, 593 at
  JLCPCB on 2026-12-26), one footprint. Its origin is the port, so KiCad's own
  position file is 0.71 mm off for the fab: use `hardware/lib-tools/fab.py`.
- Port holes: 16 x 0.6 mm, 16 x 0.8 mm, non-plated [E]. **Ground ring inner diameter opened to 1.2
  mm on all 32** (Knowles: 1.025 [S]), so only the hole differs. Check the fab's hole-to-copper rule.
- Positions: 16 whole pairs of `array-208.csv`, the patch 46 mm across around (5, 4) mm of the array,
  moved to the board's centre; minimum spacing 6.05 mm. Coordinates are port holes, **seen from the
  front**, mm from the patch centre. Both parts of a pair share type and hole.
- Line i carries mic 2i (SELECT = VMIC, position A) and 2i+1 (SELECT = GND, position B).

| Line | Clock net | CSV pair | A: x, y | B: x, y | Part, hole |
|---|---|---|---|---|---|
| 0 | 1 | 15 | -11.07, 3.95 | -5.40, 6.08 | SPH 0.6 |
| 1 | 1 | 56 | -13.14, 9.64 | -18.94, 7.87 | SPH 0.6 |
| 2 | 2 | 29 | 0.42, 4.40 | 5.59, 1.24 | SPH 0.8 |
| 3 | 2 | 67 | 4.97, -4.79 | 2.54, -10.73 | LU4H 0.8 |
| 4 | 3 | 62 | -16.10, 0.56 | -20.97, -3.05 | SPH 0.8 |
| 5 | 3 | 75 | -14.63, -6.70 | -21.08, -9.21 | LU4H 0.6 |
| 6 | 4 | 49 | -7.62, -13.65 | -3.30, -18.22 | SPH 0.6 |
| 7 | 4 | 69 | -13.60, -12.67 | -10.01, -19.22 | LU4H 0.8 |
| 8 | 5 | 53 | 3.22, 9.78 | -1.46, 13.63 | LU4H 0.6 |
| 9 | 5 | 80 | 10.14, 5.56 | 7.74, 13.81 | LU4H 0.6 |
| 10 | 6 | 24 | 10.75, -6.59 | 13.76, -1.30 | LU4H 0.8 |
| 11 | 6 | 43 | 19.46, -3.38 | 15.75, -10.01 | SPH 0.6 |
| 12 | 7 | 64 | 5.66, -16.53 | 4.48, -22.56 | LU4H 0.6 |
| 13 | 7 | 91 | 10.29, -12.63 | 15.22, -16.15 | SPH 0.8 |
| 14 | 8 | 23 | -9.33, 14.36 | -12.26, 19.66 | LU4H 0.8 |
| 15 | 8 | 85 | 12.56, 17.71 | 16.60, 13.08 | SPH 0.8 |

## Circuit

- **Per microphone**: 100 nF C0G at VDD, 1206 (none smaller is stocked), about 1 mm away. No class 2 ceramic within 10 mm of any
  microphone [S] datasheet.
- **Clock**: 2 x LMK1C1104 at VMIC (3.3 V tolerant input at any supply [S][lmk]), one per 8 lines:
  buffer 0 drives nets 1-4, buffer 1 nets 5-8, four microphones per net. An 0402 in series at each
  output, **0 ohm fitted, as on the array** (15 to try); 33 ohm in series in each
  line from the FPGA (R17, R18), at the FPGA. Enable tied on.
- **Data**: one trace per pair, short, straight to its ball as on the array: no series resistor, no pull. The line must hold its level
  between drivers; the ball's own weak pull can be switched on in the gateware.
- **Supply**: VMIC, 1.8 V, from a low-noise LDO (TPS7A9001, C840111) fed by `2V2` through a ferrite; R20 1.43k, R21 1.15k [C]. It feeds the
  FPGA's 1.8 V banks too, through a ferrite (`1V8_LOG`): microphones and banks rise together. Under 30 uVrms 10 Hz-100 kHz [E]. R19 at its
  output is the link for a meter or an outside supply.
  It must rise by **0.1 V/ms or more**, or the clock buffers may not start [S][lmk] "VDD ramp rate": 1 uF at
  NR/SS with SS_CTRL at the input gives 0.27-0.62 V/ms [C]; with SS_CTRL at ground it would be 0.026.
- **Border**: data, the two clocks and VMIC (pin `1V8`) are all that crosses the edge of the sheet Microphones, ground aside: a connector could take
  its place.
- **Fault isolation**: 0 ohm in the VMIC feed of each clock net's four microphones.
- **Test points**, each with a ground pad beside it: `VIN` and every rail; the 8 clock nets; both buffer
  inputs; DATA of lines 0, 7, 8, 15 at the microphone.

## FPGA, network and USB on the board

One USB-C cable for power and programming, one network cable to a PC: the board streams by itself. Its electronics are the array's
(same chips, same circuits, same FPGA balls), so that it is also the rehearsal for the array: **where nothing is said here,
`array-board.md` 3 to 7 holds and the array's sheets are taken over as they are.**

| Block | What |
|---|---|
| FPGA, flash, 24 MHz, LED | the array's sheets; LFE5U-25F-7BG256I. Thermometer: as on the array if the cable's I2C is to be the same, else left out and said |
| Network | the array's `ethernet` sheet (RTL8211FD) - transformer G2406S (C507595, as on the carrier) - and on its cable side, a few mm apart, a plain RJ45 jack without magnetics **and** the flat cable's pairs; only one is ever plugged. As `array-board.md` 11a: the same circuit on both boards, tried here first |
| Flat cable to the carrier | the array's J1, same plug, pins and side (`array-link.md`): the small board can stand in for the array in the camera. `5V` and `2V2` come from the carrier then, the board's own `2V2` converter is off; JTAG through the '125 with `nJTAG_EN` as on the array, sharing the lines with the CH347F |
| USB "Program" | HRO TYPE-C-31-M-12 (C165948), 5.1 k at each CC, TPD4E05U06; CH347F (C18221627), 8 MHz: JTAG by `openFPGALoader -c ch347f_jtag`, UART0. The chip is without power when this port is empty |
| USB "Data" | the same socket and protection; USB3320C-EZK (C132156), a USB 2.0 transceiver with ULPI to the FPGA: 8 data, `CLK` 60 MHz, `DIR`, `NXT`, `STP`, `RESETB`. The USB device itself is logic in the FPGA (LUNA is proven on the ECP5 with ULPI): bulk transfer, 32 microphones need 123 of some 300 Mbit/s |
| Two ports, one supply | either port, or both at once, feeds the board, neither the other: a power switch chip or two eFuses that block backwards |
| Supply | JP1 takes 5 V from USB-C (1-2) or from J3 (2-3), a screw terminal; J3 stands reversal and 12 V. Then TPS259470A: off above 5.4-5.6 V, limit 1.34 A (1.14-1.54), 0.6 V/ms |
| Rails | `2V2` (set to 2.28 V: 100 k / 35.7 k, parts that are on the board anyway) by TPS62A02A; the rest as on the array, one microphone LDO in place of two. Core waits for 3.3 V |
| Links, 0 ohm 0805 | 5V R906, 2V2 R909, VMIC R19, 3V3 R776, 1V1 R777 |
| Debug | J4, 2 x 6 pins, 2.54 mm, SMD: 1 `3V3` (100 ohm), 3 `TCK`, 4 `TMS`, 5 `TDI`, 6 `TDO`, 7 `UART_TX` (from the FPGA), 8 `UART_RX`, 9 `DBG0`, 10 `DBG1`, 2, 11, 12 ground |

**Balls** that the array has not, or has for other lines; all others are the array's. The FPGA lies with row A towards the microphones and the
parts seen from their side: left to right `FCLK1` B14, `PDM15` A14, `PDM11` A13, `PDM10` B12, `PDM9` A12, `PDM13` B11, `PDM2` A11, `PDM3` A10,
`PDM12` B9, `PDM8` A9, `FCLK0` A8, `PDM6` A7, `PDM0` A6, `PDM7` B5, `PDM5` A5, `PDM14` A4, `PDM4` A3, `PDM1` A2. All in banks 0 and 1 and
the outer two rows. The order is that of straight lines from the patch to the FPGA [C]; not routed yet. `UART_TX` R12, `UART_RX` T13: bank 3, beside the JTAG balls.

| Rail | Typical / peak, A [E: the array's numbers, too high for 32 microphones] | Limit, A |
|---|---|---|
| VMIC with `1V8_LOG` | 0.08 / 0.09 | 0.5 |
| 1V1 | 0.25 / 0.40 | 0.5 |
| 2V5, from 3V3 | 0.07 / 0.15 | 1 |
| 3V3, with 2V5 and the CH347F | 0.33 / 0.52 | 1; its LDO burns 0.6 / 0.9 W: copper and vias under it |
| 2V2 | 0.33 / 0.49 | 2 |
| **5V** | **0.51 / 0.79**: 2.6 / 3.9 W | eFuse, 1.14 at least |

A USB-C port of 1.5 A is enough, one of 0.9 A too; an old USB 2.0 port (0.5 A) is not. Switched on it draws some 40 mA for the 5V
capacitors; only 1.1 uF lie straight on VBUS.

**At a phone** the network chip is of no use: the FPGA holds it in power-down while data goes over USB, so that the board stays near 0.4 A [E]; a
phone gives 0.5 to 0.9 A at best. Else a power bank at J3. USB's rhythm of 8 kHz lies in the band heard: compare the noise with USB and with the network.

**One plug alone feeds nothing back**: JP1 parts USB from the terminal, the eFuse blocks backwards, the network has its transformer. Without
VBUS the CH347F is held in reset (Q801, Q802), so it does not pull D+ up into a PC that is off [E: that reset frees D+ and the JTAG pins is not in
the data sheet: measure]. Its outputs go through 330 ohm: an adapter at J4 wins. Never drive J4 with the board off.

- **Quiet end, loud end**: USB, network, converter, CH347F at the tab's far end, FPGA between; the nearest switching part or class 2 capacitor
  25 mm or more from a port, ground whole under all lines from the patch to the FPGA. For measurements: laboratory supply, USB out.
- The tab grows as it needs, about 60 mm wide and 90 long; all parts on the parts' side; only the pins of jack, terminal and USB-C stand out on
  the sound side. One thickness, **1.0 mm**, the array's stack.
- Quantity **5**, all assembled.

## Numbers for the checks of the layout

For `kicad-physics` (impedance, voltage drop). At VMIC = 1.8 V.

| Number | Value |
|---|---|
| Clock nets, target | 50 ohm single-ended, 10 % [E]: the buffer's output is 50 ohm at 3.3 V, 60 at 1.8 V [S][lmk] |
| Clock edge at the buffer | 0.35 ns typical, 0.7 maximum, 20-80 % into 5 pF [S][lmk]; no minimum given. Slower with four microphones on the net. Check with 0.35 |
| Data lines | no target: short, slow; check the plane under them and coupling from the clocks |
| Load per microphone | 2 mA [S], 64 mA for all |
| Load per clock buffer | about 4 mA at 4.8 MHz [C, from 33 mA at 100 MHz and 30 pF a net]; the datasheet's 40 mA is for 100 MHz |
| Source of VMIC | the LDO's output pad; drop counted to each microphone's VDD |
| Stack | the array's, 1.0 mm |

## Mechanics

- 4 x M2.5 at 29.5 mm from the patch centre, at 60, 150, 240 and 330 degrees **seen from the
  sound side** (30, 120, 210, 300 from the parts), for plate, gasket and jig; 6.5 mm free of copper on
  both outer layers under each head; 2 x 2.0 mm dowel holes at
  (+-30, 0). The jig has a frame flush with the sound side round the
  disc, so that the board's edge is none for the sound. Keep screw heads and copper clear of the
  holes.
- LDO's class 2 capacitors 10 mm or more.
- Plates and gaskets (printed or cut, not on this order): 0.5 mm gasket with a hole per microphone;
  1 mm plate, 2 mm holes; 2 mm plate, countersunk.

## Cost

About $650 [E] for five boards ready to plug in; list to be made anew from the finished board.

## Gateware

The array's top with 32 microphones and this board's balls (`--board tile`), to be added; the 2.4 MHz start-up clock that the
SPH0641LU4H needs before its ultrasonic clock exists. The Colorlight i5 top stays in `gateware/` but no board uses it.

## Left out

Camera, screen, battery, analog or reference microphones, IM72D128 or other footprints,
SELECT jumpers, translators, on-board temperature sensor, the 6 mm-pitch
full array.

[lmk]: https://www.ti.com/lit/ds/symlink/lmk1c1104.pdf
[cl]: https://github.com/wuxx/Colorlight-FPGA-Projects
[ali]: https://www.aliexpress.com/item/1005007788475037.html
[tn]: https://github.com/wuxx/Colorlight-FPGA-Projects/blob/master/doc/FPGA-TN-02032-1-3-ECP5-ECP5G-sysIO-Usage-Guide.pdf
[eth]: https://github.com/DaveBerkeley/colorlight-eth
[sch]: https://github.com/wuxx/Colorlight-FPGA-Projects/blob/master/schematic/i5-i9-extboard.pdf
