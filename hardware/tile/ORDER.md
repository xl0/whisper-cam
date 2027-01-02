# Ordering the test board

Nothing is ordered. The board is routed and reviewed (94 x 155.5 mm, 4 layers, 1.0 mm, 1037 vias, 46 holes not plated); the files below were made once
as a trial and looked at. Stock and prices: jlcpcb.com on 2026-12-31, in US dollars. **[E]** estimated.

## Files

In `hardware/tile`, with the board open or after `kc start`:

```
kc export gerbers pos bom -o OUT --fields 'Reference,Value,Footprint,LCSC,${QUANTITY}'
python3 ../lib-tools/fab.py OUT tile.kicad_pcb
```

To the fab: `OUT/tile-gerbers.zip`, `OUT/tile-jlc-bom.csv` (71 numbers), `OUT/tile-cpl.csv` (324 parts, all on top).
Not KiCad's own position file: the fab lays parts by the middles and angles of its own library. `fab.py` has these where they could be read.

## To decide

- [x] **How many: 2 assembled**, the fewest the fab does; of bare boards five come anyway. Each carries both types of microphone and both sound holes, so they
      need not be compared with further boards.
- [ ] **Economic or Standard assembly.** Economic is $25 cheaper and wants no edge rails; Standard wants rails. Whether Economic takes 1.0 mm with ENIG, the
      order page says. Take it if offered.

## Before

- [ ] **The fab's stack** for 4 layers at 1.0 mm, on the order page: outer prepreg 0.0994 mm (3313), er 4.1; core 0.7 mm; inner copper 0.0152 mm. These
      are assumed: the public pages list only 1.6 mm. Another prepreg: `kp calc impedance`, and the widths of clocks and pairs again.
- [ ] Stock again, on the day of the order: `kb check --boards 2 --live-all` asks for today's stock of every number. (Without `--live-all` it goes by a list
      months old, which missed two parts that had run out: replaced, 35.7 k by C2075580, U41 by C2877863.)

| Thin in stock | Needed | There |
|---|---|---|
| **U27 TLV75725 C2872563** (falls fast: 599 earlier) | 2 | 179 |
| U26 LD39100PU33RY C155574 (another LDO in this land: none looked for) | 2 | 752 |
| **U20 LFE5U-25F-7BG256I C1550762** ($24; the cheaper -6BG256C, C1521614, has none) | 2 | 658 |
| Y1 C295524; U41 C2877863; U28 C2876308 | 2 each | 1161; 1188; 1213 |
| **Microphones SPH0655LM4H-1 C22376158** | 32 | 2200 |
| **Microphones SPH0641LU4H-1 C2879853** | 32 | 7579 |

## Settings, board

| | |
|---|---|
| Layers, thickness | 4, **1.0 mm**; order L1 F_Cu, L2 In1_Cu, L3 In2_Cu, L4 B_Cu |
| Copper | outer 1 oz, inner 0.5 oz |
| Impedance control | yes, +-10 %, the stack above |
| Finish | **ENIG** (tin is uneven, the rings must seal) |
| Vias | **plugged with solder mask** (0.25 mm holes, 0.45 mm pads; closed in the mask on both sides). Filled and capped is not needed: none lies in a small pad; U26 has 6 under its solder |
| Holes in the microphones' rings: 16 of 0.6, 16 of 0.8 mm | **two sizes and none plated, on purpose**; ring 1.2 mm inside, 0.2 mm from the larger hole: not to be trimmed, **no mask ink in the holes** |
| Outline | routed: disc with a tab, and the camera hole of 20 mm inside |
| Order number | on the side with the parts, not on the sound side |
| Colour | any; one that Economic takes: green, black, blue |

## Settings, assembly

| | |
|---|---|
| Side, number | **top only**; 2 of the 5 |
| Not fitted | J2 (jack), J3 (terminal): not in the list, on purpose. J4 is an SMD pin row (C32713286) and is fitted |
| Remark | "Bottom-port microphones: **no washing, no ultrasonic cleaning, no compressed air at the holes**, at most 3 reflows. J1 and J6 stand over the board's edge." |
| Edge rails | if asked for: at the round end and beside the tab, clear of J1 and J6; to be removed by the fab, the board must lie flat |
| Confirm placement | yes: look at the picture before they solder |

## In the fab's preview

- [ ] **Every microphone's ring over its hole**, each type by itself: the fab's library counts them from different points. If one type is off alike, by 0.33 mm
      (C22376158) or 0.10 mm (C2879853), the fab counts from the body's middle: -0.71 in place of -1.037 or -0.814 in `fab.py`.
- [ ] **Each type at its 16 places**: C2879853 at MK3, 4, 11 to 18, 25, 26, 29 to 32. The parts list names one footprint for each type; the holes come from the drill file.
- [ ] Pin 1. Compared with the fab's library already: microphones, U1-U3, U20 (A1 top left, towards the
      microphones), U21-U23, U27, the SOT-23, D801, D802, J1, J4-J6, T1.
- [ ] Angle **not compared**, most likely a quarter or half turn off: U26, U28, U30, U31, U36, U37, U32, U33, U34, U35, U38, U39, U40, Y1, Y2, Y3. By the names of packages:
      expect 270 more for U33, U34, U40 and 180 more for U32. (U41 taken as U27: same package.)
- [ ] D1: cathode towards ground.
- [ ] J1, J6: contacts on their pads, openings to the outside. J5: opening down.
- [ ] Seen from the parts' side: disc on top, tab below; 8 mounting and dowel holes free.

## By hand, afterwards

- **J2** HC-RJ45-5JA-1-2 (C3000172) and **J3** 1729128 (C7509570): 2 of each from LCSC. Their joints are on the sound side: cover the microphones' holes
  with tape, iron, no-clean flux, no washing, no suction or air near the holes.
- J1, J6: the shells' four pegs get no paste from us; where the fab has not soldered them, do it: they hold the plug.

## First power

Links to put a meter into, 0 ohm 0805: 5V R906, 2V2 R909, VMIC R19, 3V3 R776, 1V1 R777. Never drive J4 with the board off.
The clock outputs of the buffers carry 47 nH coils (R9 to R16, C27151), not 0 ohm: with 0 ohm the simulation shows double clock edges. Try
0 ohm if the measured edges are clean ([small board](../../docs/boards/small-board.md)).

1. Without power: ohms from each test point to its ground: `5V_SW`, `5V`, `2V2`, `VMIC`, `1V8_LOG`, `1V8_USB`, `3V3`, `2V5`, `1V1`,
   `1V0`. Near 0: stop. U20, U23 for bridges.
2. Laboratory supply at J3, both USB ports empty: 5.0 V, limit 0.2 A. + is the lower clamp, towards the jack. Off again at once if it stays in the limit.
3. Volts: `5V_SW` and `5V` 5.0; `2V2` 2.28; `VMIC`, `1V8_LOG` and `1V8_USB` 1.8; `3V3`; `2V5`; `1V1`. `1V0` is made by the network chip and may be missing
   while that is in reset. Then limit 1 A. What gets hot?
   U26 may be warm (0.5 W with the network).
4. Supply off. Port "Program" to a PC: a CH347 appears. `openFPGALoader -c ch347f_jtag --detect` shows the LFE5U-25F.
5. First gateware: light D1, clocks at the test points `MCLK1` to `MCLK8`, `CLKB0`, `CLKB1`; then DATA at `PDM0`, `PDM7`, `PDM8`, `PDM15`; then all 32 by ear or signal.
6. Network, then port "Data". The flat cable to a carrier last, never together with the jack.

## Cost

In US dollars, without customs and tax. The fab assembles 2 boards at least; five bare ones are made either way.

| | 2 assembled | 5 assembled | |
|---|---|---|---|
| Parts without microphones | 117 | 283 | 57 to 58 a board, FPGA 24; most prices 1 to 3 months old |
| 16 SPH0655LM4H-1 a board | 18 | 44 | at 0.55 |
| 16 SPH0641LU4H-1 a board | 80 | 200 | at 2.50 |
| Parts lost by the machines | 10 | 20 | [E] |
| Boards | 65 | 65 | [E] 50 to 80: ENIG, 1.0 mm, impedance; the order page says |
| Assembly, Standard: fixed | 142 | 142 | set-up 25.56, stencil 8.21, 71 kinds at 1.53 |
| Assembly: for each board | 8 | 19 | 1320 joints at 0.0016, X-ray 1.64 |
| Shipping | 40 | 40 | [E] 30 to 50, with LCSC's parcel for J2, J3 |
| **Together** | **about 480** | **about 815** | **240 and 163 a board** |
