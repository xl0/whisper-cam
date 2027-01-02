# How warm do batteries and computer get in the closed case?

**Answer: in the layout as decided, with the batteries in plastic wells and the core cut out round them, they run about 11 K above the air, at full load 16. Batteries of this kind must not be used above 60 °C, so the camera can work in air up to some 49 °C. With the batteries against the core, as first drawn, it was 39 to 43 °C: the picture and the first table show that one.**

![Highest air temperature](highlight.png)

**Checked in 3D on the real shape: [case_heat_3d](../case_heat_3d/README.md).** For the batteries this sum holds within 3 K, on the low side: 14 K above the air at 5 W and 19 at 12 W, not 11 and 16,
so air up to 46 °C instead of 49 for batteries of 60 °C.
For the computer's chip it is too high, at 12 W by 15 K. And what it says about wells and cut-outs doesn't hold: there they make less than 1 K.

## Why it matters

Nothing blows air through the case, and all heat leaves through its skin. The batteries lie against the aluminium core, which is also the computer's heat sink. They are the part that gets too warm first, and the one where that is more than a nuisance.

## The model

The core's floor is a plate of 244 x 160 x 2.5 mm in cells of 4 mm, in which the heat spreads. It leaves

- in front through the skin beside the microphone board, and hardly through foam and board,
- at the rim through 16 mm of bare aluminium,
- behind through the inner air to screen and back piece, which warm themselves too.

From every surface to still air 10 W/m²K are taken, radiation included; the bars show 8 to 12. Heat sources: computer module 5, 8 or 12 W; screen 4 W, carrier 1.5 W, microphone board 2.4 W, all three estimates.

## Results

Kelvin above the air, at 10 W/m²K, with the sides of the front piece as hollow shells, as modelled; in brackets with plastic lying on the core:

| Computer module | Batteries | The computer's chip, its case | Highest air for batteries of 60 °C |
|---|---|---|---|
| 5 W | 21 (17) | 33 (30) | 39 °C (43) |
| 8 W | 28 (23) | 48 (43) | 32 °C (37) |
| 12 W | 37 (31) | 67 (61) | 23 °C (29) |

![Map of the core](map.png)

## What it means

- **Let the sides touch.** The air under a hollow front piece costs 4 to 7 K. If the core comes forward there, or the shell is filled with something that conducts heat,
  that is won back; bare aluminium brings less than 1 K more. Where the shape is thinnest, at the outer edge, it is easiest.
- **Thicker aluminium doesn't help the batteries**: twice the conductivity makes them 0.6 K warmer, since the heat reaches them better.
- **Thicker aluminium round the chip helps the computer, not the batteries**: 3 mm more over 70 x 60 mm, 35 g, take 2 K off the chip at 5 W and 5 K at
  12 W. Carried on to the rim (66 to 126 g) they bring only 1 K more. The FPGA's place needs nothing: with 1 W it is 2 K warmer than the core round it.
- **FPGA and computer stay apart.** Back to back on one thick spot the FPGA would be 5 K warmer at 5 W and 13 K at 12 W, the computer 2 to 3.
- What else would help, in this order: less power (computer, brightness of the screen), batteries kept off the core by foam and left to the cooler back, or batteries for higher temperatures.
- The program should read the temperature near the batteries, and slow the computer down or warn before 60 °C.

## Where the batteries' heat comes from

`battery.py`, thin layout, computer at 5 W. Against the core the batteries run 15.5 K above the air: 8 by the computer, 3 by the screen, 2.5 by the
microphone board, 1.5 by themselves, 1 by the carrier. What helps:

| | Batteries over the air, computer 5 W | 12 W |
|---|---|---|
| Against the core | 15.5 K | 26.5 |
| Foam or a plastic wall between, or the core thinned to 1 mm | 15.5 to 16: **nothing**, as the screen's side is as warm | |
| **Plastic well, the core cut out there, 1.5 mm of air to the aluminium all round, bottom rim open too** | **11** | **16.5** |
| The same, but the well touches the aluminium all round | 13.5 | 22.5 |
| Well, cut out, metal door | 9 | 13.5 |
| Well, cut out, computer slowed to 3 W and screen dimmed to 2.5 W | 8.5 | |

The computer's chip gets 1 to 2 K warmer by the cut-out. The metal door is taken optimistically: rubber guards cover part of it.

**Decided**: closed plastic wells, apart from the inside, and the core cut out round them. For batteries of 60 °C that means air up to about 49 °C in typical use.

## Where it is weak

- Sources and the 10 W/m²K are estimates; sun on the case is not in it and may add 10 K and more. Hands are left out.
- The batteries are taken to be as warm as the core beneath them; they are a little cooler in truth, as their other side faces the back. Their own heat, about 0.2 W each, is left out.
- Steady state: the case takes the better part of an hour to get there, so short full load does no harm.

## What to check on hardware

A thermometer on the core beside each battery, one hour at 5 W in a room, then the same with full load. The rise over the air is what counts.

## Run it

`uv run --group docs python docs/simulations/case_heat/case_heat.py` (10 s)
