# Ordering the array board

Nothing is ordered yet. First the test board (`../tile`) is measured: port, thickness, microphone (`docs/TEST_PLAN.md` 5).
Five boards 1.0 mm thick (145 x 184.5 mm), two of them fitted. One board, two builds: **PC** (USB-C, network jack, own 2.2 V) and **camera** (variant
`camera`, without them, fed over the flat cable). The first ones as PC builds: they run at the carrier too.

## Files

In `hardware/array`, with the board open or after `kc start`:

```
kc export gerbers pos bom -o OUT --variant default --fields 'Reference,Value,Footprint,LCSC,${QUANTITY}'     # PC
python3 ../lib-tools/fab.py OUT array.kicad_pcb 128             # array-128-cpl.csv, array-128-jlc-bom.csv
kc export pos bom -o OUT --variant camera --fields 'Reference,Value,Footprint,LCSC,${QUANTITY}'
python3 ../lib-tools/fab.py OUT array.kicad_pcb 128 camera      # array-128-camera-cpl.csv, array-128-camera-jlc-bom.csv
```

Without the 128: all 208 microphones. 96 and 64 work too. The gerbers are the same for every build. Not KiCad's own
position file: it gives the microphones by their sound hole, 0.71 mm off.

## Before

- [ ] The fab's stack for 4 layers at 1.0 mm: thickness and er of the outer prepreg. Assumed 0.0994 mm, 4.1
      (JLC04101H-3313). Another one: `kp calc impedance`, widths of the classes CLOCK, RGMII and MDI.
- [ ] **Links R906, R909, R914 never beside U38, U39** on one board: in the PC lists the switches, in the camera lists the links. Check both lists for it.
- [ ] Stock: `kb check --boards 2 --live`, above all the microphone, the FPGA (C1550762) and U28 (C2876308).

## Settings

| | |
|---|---|
| Finish | ENIG (tin is uneven, the rings must seal) |
| Via 0.45 / 0.25 mm, track and gap 0.12 / 0.11 mm | as the files have it |
| Assembly | side with the parts only; **no washing, no ultrasonic cleaning, no compressed air at the holes** |
| Edge rails for assembly | at the two sides only: not at the round top, not at the lower edge (J2 and J3 stand over it) |
| Open vias under U23, U26, U28 | tented on the sound side, or filled; U26 has 6 under its solder |
| U20 | X-ray of the balls |
| Holes of 0.8 mm in the rings | not plated, on purpose; ring 1.2 mm inside, 0.2 mm of clearance: not to be trimmed |
| Mask | no ink in the holes |
| Order number | on the side with the parts, not on the sound side |

## In the fab's preview

- [ ] Pin 1 of every chip, above all U20 (turned 45 degrees, corner A1 towards the microphones), U23, D1, and J1 (pin 1
      on the left, the mouth down, away from the microphones).
- [ ] U26, LD39100: the angle in the fab's library was not compared.
- [ ] PC build: U31, U32, U33, U34, U35, U38, U39, D801, J3 (mouth at the edge).
- [ ] The microphones stand in steps of 15 degrees: the ring over the hole at each.

## By hand, afterwards

- PC build: jack J2, pins through the board, joints on the sound side: cover the holes with tape, iron, no-clean flux, no washing. In the camera build nothing.

- **R777 must be fitted before power**: the core regulator senses behind it and runs up without it. To measure
  the core's current, replace it by a small shunt; never leave it open.
- M2 screws in the 3.2 mm holes: washers, 5 mm across at most, there is no track within 2.75 mm.
- Flat cable: 40 ways, 0.5 mm, **contacts on the same side** (type A, C2857536), contacts towards the board at J1.

## First power

The clock outputs of the buffers carry 47 nH coils (R1 to R52, C27151), not 0 ohm: with 0 ohm the simulation shows double clock edges. Try
0 ohm if the measured edges are clean ([array](../../docs/boards/array.md)).

1. Ohms from every named test point to ground first: none near a short.
2. PC build: a port of 1.5 A, or 5 V with a limit of 0.3 A at the USB-C. `5V_SW`, `5V`, `3V3`, `2V5`, `1V0`; `2V2` 2.22-2.34 V, `1V8_A`, `1V8_B`, `1V8_LOG`, `1V1`. Pads
   `5V_CAR` of C555 and `2V2_CAR` of C556: below 0.1 V. The CH347F answers without the board, then the FPGA (`openFPGALoader -c ch347f_jtag`). Go on with 5.
   Camera build: bench supply through J1 (bench board, `../../docs/boards/array-link.md` 5) or, without that board, on TP1 (`5V`) and TP2 (`2V2`) and a ground, no carrier: **5 V alone**, limit 0.2 A. Meter `3V3`, then `2V5`, then `1V0`.
3. **2.2 V** as well, limit 0.5 A. Meter `1V8_A`, `1V8_B`, `1V8_LOG`, then `1V1` (1.05 to 1.15 V).
4. Both off, JTAG from the bench board (or at TP34-TP37), on again: the FPGA must answer with its IDCODE. Then the
   carrier's cable.
5. With the gateware: does the PHY answer, and do 1000 Mbit/s run without errors? Errors on receive only: its receive
   delay (RXDLY, a strap without a resistor) comes first in suspicion.
