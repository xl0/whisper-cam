# Ordering the test board

Nothing is ordered yet; the board is routed (94 x 169 mm). Five boards, 1.0 mm thick.

## Files

In `hardware/tile`, with the board open or after `kc start`:

```
kc export gerbers pos bom -o OUT --fields 'Reference,Value,Footprint,LCSC,${QUANTITY}'
python3 ../lib-tools/fab.py OUT tile.kicad_pcb        # tile-cpl.csv, tile-jlc-bom.csv
```

Not KiCad's own position file: it gives the microphones by their sound hole, 0.71 mm off.

## Before

- [ ] The fab's stack for 4 layers at 1.0 mm: thickness and er of the outer prepreg. Assumed 0.0994 mm,
      4.1. Another one: `kp calc impedance 50`, width of the class CLOCK, clocks laid again.
- [ ] Stock: `kb check --boards 5 --live`. **LFE5U-25F-6BG256C (C1521614) had none on 2026-12-31**; the other, C1550762, 665.
- [ ] One board of the five with SPH0641LU4H-1 (C2879853, field `LCSC_alt`): an order of its own.

## Settings

| | |
|---|---|
| Finish | ENIG (tin is uneven, the rings must seal) |
| Assembly | side with the parts only; **no washing, no ultrasonic cleaning, no compressed air at the holes** |
| Edge rails | as the finished outline asks for; if any, ask for their removal: it must lie flat |
| Holes of 0.8 mm in the rings | not plated, on purpose; ring 1.2 mm inside, 0.2 mm of clearance: not to be trimmed |
| Mask | no ink in the holes |
| Order number | on the side with the parts, not on the sound side |
| Outline | disc with a tab, camera hole of 20 mm, routed |

## In the fab's preview

- [ ] Pin 1 of U1, U2, U3 and of all 32 microphones; the ring over the hole at each of them.
- [ ] The board seen from the parts' side: tab below.

## By hand, afterwards

- What the fab does not solder of J2, J3, J4 (pins through the board, joints on the sound side): cover the holes with tape, iron, no-clean flux,
  no washing.
