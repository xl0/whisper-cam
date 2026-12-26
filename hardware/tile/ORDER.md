# Ordering the test board

Nothing is ordered yet. Five boards 1.0 mm thick and two 1.6 mm, all from the same files, in two orders.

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
- [ ] Stock, above all SPH0641LU4H-1 (593 on 2026-12-26, 112 needed): `kb check --boards 7 --live`.

## Settings

| | |
|---|---|
| Finish | ENIG (tin is uneven, the rings must seal) |
| Assembly | side with the parts only; **no washing, no ultrasonic cleaning, no compressed air at the holes** |
| Edge rails | yes: the board is 66 mm wide, assembly wants 70. Ask for their removal: it must lie flat |
| Holes of 0.6 and 0.8 mm in the rings | not plated, on purpose; ring 1.2 mm inside, 0.2 mm of clearance: not to be trimmed |
| Mask | no ink in the holes |
| Order number | on the side with the parts, not on the sound side |
| Outline | round, routed |

## In the fab's preview

- [ ] Pin 1 of U1, U2, U3 and of all 32 microphones; the ring over the hole at each of them.
- [ ] The board seen from the parts' side: tab on top, U1 right of the middle, U2 on the left.

## By hand, afterwards

- **J1** (C383599, order 7 and spares; by hand is agreed): its joints are on the sound side beside 32 open holes. Cover the
  holes with tape, solder with an iron, no-clean flux, no washing. Pin 1 at the left, notch towards the
  microphones.
- On the FPGA board's P3 a plain 2 x 15 pin header on its top side: a keyed one hits the HDMI jack. Mark its
  pin 1; the ribbon can be turned there. **Meter 5 V and ground at the tile's end before plugging in.**
