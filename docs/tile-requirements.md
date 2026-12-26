# Tile: requirements for the 32-microphone test board

Why each is here: [`test-plan.md`](test-plan.md). Drawn and routed: `hardware/tile/`; not reviewed, not ordered. **[S]**
sourced, **[C]** calculated, **[E]** estimated or our choice.

## Board

- A disc of 66 mm round the patch with a tab 47 mm wide for the header, 77 mm over all; 4 layers, solid ground plane. **Same Gerbers at 1.0 and 1.6 mm.**
- **Sound side bare and flat**: no parts; the header's pins stand out 2 mm, on the tab only. Everything SMT on the other side,
  which is the front (F.Cu) in KiCad. "Front" below is the sound side.
- Quantity: **5 at 1.0 mm and 2 at 1.6 mm, all assembled** (224 microphones).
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
- **Supply**: VMIC from a low-noise LDO (candidate: TPS7A9001, C840111) fed by the header's 5 V, **3.3 V with the i5** (see below),
  R20 3.57k with R21 1.15k [S]; for 1.8 V R20 becomes 1.43k [C]. 250 mA or more, under 30 uVrms 10 Hz-100 kHz [E]; load is
  32 x 2 mA max [S] plus buffers [E]. LDO and its capacitors at the board edge. A link at its output
  for measuring current or feeding an outside supply. No switcher on the tile.
  It must rise by **0.1 V/ms or more**, or the clock buffers may not start [S][lmk] "VDD ramp rate": 1 uF at
  NR/SS with SS_CTRL at the input gives 0.27-0.62 V/ms [C]; with SS_CTRL at ground it would be 0.026.
- **Fault isolation**: 0 ohm in the VMIC feed of each clock net's four microphones.
- **Test points**, each with a ground pad beside it: VMIC, 5 V, 3V3; the 8 clock nets; both buffer
  inputs; DATA of lines 0, 7, 8, 15 at the microphone.

## FPGA board and connection

**Colorlight i5 v7.0 with its extension board**: LFE5U-25F-6BG381C, two Broadcom B50612D gigabit
PHYs [S][cl]. About $24-55 with the extension board [S][ali], seen in a search summary; **stock not
verified**. The i9 v7.2 (45F) has the same headers but one pin, if the 25F is too small.

| Point | Finding |
|---|---|
| Header voltage | 3.3 V, not adjustable [S][cl] pinout |
| 1.8 V data into it | **Not supported**: with VCCIO 3.3 V the ECP5 takes 1.2, 2.5 and 3.3 V inputs, not 1.8 V [S][tn] Table 4.2 (LVCMOS18 high needs 0.65 VCCIO = 2.15 V, FPGA-DS-02012 Table 3.12). nextpnr and ecppack accept it all the same: they do not check |
| So | **the tile's microphones run at 3.3 V** (VMIC = 3.3 V), LVCMOS33 both ways, no translators. Keep the resistor for 1.8 V: LVCMOS12 inputs (allowed in a 3.3 V bank) might read it, little low-level margin, untried |
| 32 microphones | 16 data in, 2 clocks out; 153.6 Mbit/s raw at 4.8 MHz, 122.9 as 16 bit 240 kS/s [C] |
| Ethernet | **no magnetics or jack** on module or extension board [S][eth]: an adapter on header P1, e.g. [colorlight-eth][eth]. Not on the tile |

One 2 x 15 box header with a key, 2.54 mm, through-hole (C383599; the like of
it C5157638 had none in stock), wired pin for pin like the extension board's P3, so a
straight ribbon of **10 cm or less** connects them (P3's own header soldered on top of that board). Take pin numbers from the
[extension schematic][sch]. There pins 1-15 go along one row and 16-30 back along the other; the
tile's are numbered odd and even: theirs 1-15 are 2n - 1, 16-30 are 2 (31 - n). **Not checked on a
real board: find 5 V and ground with a meter before the ribbon goes in.**

| Signal | FPGA ball |
|---|---|
| Data lines 0-7 (header P3) | E2 D2 B1 A3 C3 C4 D1 C1 |
| Data lines 8-15 (header P3) | C2 E3 B4 D3 A18 A19 B19 C17 |
| Clock, buffer 0 / buffer 1 (header P3) | D20 / F20, pins 3 and 28, beside ground |
| 3V3 / 5 V / GND | pins 1 10 21 30 / 23 only / 2 8 11 20 29 [S][sch] |

## Numbers for the checks of the layout

For `kicad-physics` (impedance, voltage drop). At VMIC = 3.3 V.

| Number | Value |
|---|---|
| Clock nets, target | 50 ohm single-ended, 10 % [E]: the buffer's output is 50 ohm at 3.3 V, 60 at 1.8 V [S][lmk] |
| Clock edge at the buffer | 0.35 ns typical, 0.7 maximum, 20-80 % into 5 pF [S][lmk]; no minimum given. Slower with four microphones on the net. Check with 0.35 |
| Data lines | no target: short, slow; check the plane under them and coupling from the clocks |
| Load per microphone | 2 mA [S], 64 mA for all |
| Load per clock buffer | about 4 mA at 4.8 MHz [C, from 33 mA at 100 MHz and 30 pF a net]; the datasheet's 40 mA is for 100 MHz |
| Source of VMIC | the LDO's output pad; drop counted to each microphone's VDD |
| Stack | **open**: take the fab's own, 1.0 and 1.6 mm, when quoting. With the same prepreg in both, the same track width fits both |

## Mechanics

- 4 x M2.5 at 29.5 mm from the patch centre, at 60, 150, 240 and 330 degrees **seen from the
  sound side** (30, 120, 210, 300 from the parts), for plate, gasket and jig; 6.5 mm free of copper on
  both outer layers under each head; 2 x 2.0 mm dowel holes at
  (+-30, 0). The jig has a frame flush with the sound side round the
  disc, so that the board's edge is none for the sound. Keep screw heads and copper clear of the
  holes.
- Header on the parts' side, 14 mm or more from the ports; LDO's class 2 capacitors 10 mm or more.
- Plates and gaskets (printed or cut, not on this order): 0.5 mm gasket with a hole per microphone;
  1 mm plate, 2 mm holes; 2 mm plate, countersunk.

## Cost

About **$750** for seven boards, the i5 and what goes with them: list in `first-order.md` 1.

## Gateware

`gateware/` supports this board, in simulation and place and route: 32 microphones, raw capture at
4.8 MHz, a top for the i5 (`build.py --board i5`), and the 2.4 MHz start-up clock that the
SPH0641LU4H needs before its ultrasonic clock. Microphone data is LVCMOS33: see "1.8 V data into it"
above.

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
