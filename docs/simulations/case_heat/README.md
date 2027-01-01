# How warm do batteries and computer get in the closed case?

**Answer: with the computer at its typical 5 W the batteries run about 21 K above the air, at a steady 12 W about 37. Most batteries of this kind must not be used above 60 °C. So the camera can work in air up to some 39 °C in typical use, and not up to the 60 that were wished for. If the core touched its skin at the sides, or lay bare, it would be 43.**

![Highest air temperature](highlight.png)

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

`battery.py`, thin layout, computer at 5 W: 15.5 K above the air, of which

| Computer | Microphone board | Screen | Themselves | Carrier |
|---|---|---|---|---|
| 8 K | 2.5 | 2.5 | 1.5 | 1 |

What helps:

| | Batteries over the air |
|---|---|
| As it is | 15.5 K |
| Foam between core and batteries, 2 or 5 mm | 15.5 to 16: **nothing**, they are as warm from the screen's side |
| Slots in the core above them | 15 |
| Outer metal (door, strip of the back) that touches them | 12 |
| The same and 2 mm of foam to the core | 10.5 |
| Computer slowed down to 3 W, screen dimmed to 2.5 W | 11.5 |

The metal is taken to reach the air with half as much again as the battery's large face; rubber guards over it take part of the gain away.

## Where it is weak

- Sources and the 10 W/m²K are estimates; sun on the case is not in it and may add 10 K and more. Hands are left out.
- The batteries are taken to be as warm as the core beneath them; they are a little cooler in truth, as their other side faces the back. Their own heat, about 0.2 W each, is left out.
- Steady state: the case takes the better part of an hour to get there, so short full load does no harm.

## What to check on hardware

A thermometer on the core beside each battery, one hour at 5 W in a room, then the same with full load. The rise over the air is what counts.

## Run it

`uv run --group docs python docs/simulations/case_heat/case_heat.py` (10 s)
