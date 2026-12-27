# Tile: requirements for the 32-microphone test board

Why each is here: [`test-plan.md`](test-plan.md). Drawn in `hardware/tile/` as a bare board with a header; being changed to the state described here. **[S]**
sourced, **[C]** calculated, **[E]** estimated or our choice.

## Board

- A disc of 66 mm round the patch with a tab for the electronics; 4 layers, solid ground plane, 1.0 mm.
- **Sound side bare and flat**: no parts; the header's pins stand out 2 mm, on the tab only. Everything SMT on the other side,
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
  output, **0 ohm fitted, as on the array** (15 to try); 33 ohm footprint in series at each buffer
  input. Enable tied on.
- **Data**: one trace per pair, short; 0 ohm in series at the connector (room for 22-47 ohm);
  unfitted pull-down footprint. No pull fitted: the line must hold its level between drivers.
- **Supply**: VMIC, 1.8 V, from a low-noise LDO (TPS7A9001, C840111) fed by `2V2` as on the array; R20 1.43k, R21 1.15k [C]. 250 mA or more, under 30 uVrms 10 Hz-100 kHz [E]; load is
  32 x 2 mA max [S] plus buffers [E]. LDO and its capacitors at the board edge. A link at its output
  for measuring current or feeding an outside supply. 
  It must rise by **0.1 V/ms or more**, or the clock buffers may not start [S][lmk] "VDD ramp rate": 1 uF at
  NR/SS with SS_CTRL at the input gives 0.27-0.62 V/ms [C]; with SS_CTRL at ground it would be 0.026.
- **Fault isolation**: 0 ohm in the VMIC feed of each clock net's four microphones.
- **Test points**, each with a ground pad beside it: VMIC, 5 V, 3V3; the 8 clock nets; both buffer
  inputs; DATA of lines 0, 7, 8, 15 at the microphone.

## FPGA, network and USB on the board

One USB-C cable for power and programming, one network cable to a PC: the board streams by itself. Its electronics are the array's
(same chips, same circuits, same FPGA balls), so that it is also the rehearsal for the array: **where nothing is said here,
`array-board.md` 3 to 7 holds and the array's sheets are taken over as they are.**

| Block | What |
|---|---|
| FPGA, flash, 24 MHz, LED | the array's `fpga` and `config` sheets; LFE5U-25F-7BG256I. The '125 and `nJTAG_EN` go: JTAG comes from the CH347F straight |
| Microphone lines | 16 of the array's 104 data balls and 2 of its 13 clock balls, chosen for short ways without crossings; 1.8 V bank, `VMIC` = **1.8 V** as on the array (R20 1.43k) |
| Network | the array's `ethernet` sheet (RTL8211FD); its four pairs, 100 ohm, to an RJ45 jack with magnetics, HR911130C (C50933), each centre tap 100 nF to ground |
| Supply | USB-C, 5 V (5.1 k at each CC), **or** a two-way screw terminal for a quiet laboratory supply; a jumper chooses; then the carrier's 5 V eFuse circuit (TPS259470A). Need: about 2 W [E], a PC's port is enough |
| Rails | `2V2` by TPS62A02A as on the carrier (there U204); the rest as on the array's `power` sheet, one microphone LDO in place of two |
| USB | CH347F (C18221627) on the same USB-C, high speed: JTAG (openFPGALoader), UART on two spare FPGA balls |
| Debug | `DBG0`, `DBG1`, UART and JTAG on one 2.54 mm pin row; test points on every rail with a ground pad; links in 5V, 2V2 and VMIC for a meter |

- **Quiet end, loud end**: USB, network, converter, CH347F at the tab's far end, FPGA between; the nearest switching part or class 2 capacitor
  25 mm or more from a port, ground whole under all lines from the patch to the FPGA. For measurements: laboratory supply, USB out.
- The tab grows as it needs, about 60 mm wide and 90 long; all parts on the parts' side; only the jack's and terminal's pins stand out on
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

FPGA, PHY, camera, screen, battery, analog or reference microphones, IM72D128 or other footprints,
SELECT jumpers, translators, on-board temperature sensor, switching regulators, the 6 mm-pitch
full array.

[lmk]: https://www.ti.com/lit/ds/symlink/lmk1c1104.pdf
[cl]: https://github.com/wuxx/Colorlight-FPGA-Projects
[ali]: https://www.aliexpress.com/item/1005007788475037.html
[tn]: https://github.com/wuxx/Colorlight-FPGA-Projects/blob/master/doc/FPGA-TN-02032-1-3-ECP5-ECP5G-sysIO-Usage-Guide.pdf
[eth]: https://github.com/DaveBerkeley/colorlight-eth
[sch]: https://github.com/wuxx/Colorlight-FPGA-Projects/blob/master/schematic/i5-i9-extboard.pdf
