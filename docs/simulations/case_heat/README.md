# How warm do batteries and computer get in the closed case?

**Answer: with the computer at its typical 5 W the batteries run about 17 K above the air, at a steady 12 W about 31. Most batteries of this kind must not be used above 60 °C. So the camera can work in air up to some 43 °C in typical use, and not up to the 60 that were wished for.**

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

Kelvin above the air, at 10 W/m²K:

| Computer module | Batteries | The computer's chip, its case | Highest air for batteries of 60 °C |
|---|---|---|---|
| 5 W | 16 to 18 | 29 to 31 | 42 to 44 °C |
| 8 W | 22 to 25 | 42 to 45 | 35 to 38 °C |
| 12 W | 30 to 33 | 60 to 63 | 27 to 30 °C |

![Map of the core](map.png)

## What it means

- **The style of the case hardly matters**: plastic that lies on the core costs 1 K against bare aluminium, a gap of 1 mm under it 2 to 4. What counts is the surface, and that is the same for all.
- **Thicker aluminium doesn't help the batteries**: twice the conductivity makes them 0.6 K warmer, since the heat reaches them better.
- What would help, in this order: less power (computer, brightness of the screen), batteries kept off the core by foam and left to the cooler back, or batteries for higher temperatures.
- The program should read the temperature near the batteries, and slow the computer down or warn before 60 °C.

## Where it is weak

- Sources and the 10 W/m²K are estimates; sun on the case is not in it and may add 10 K and more. Hands are left out.
- The batteries are taken to be as warm as the core beneath them; they are a little cooler in truth, as their other side faces the back. Their own heat, about 0.2 W each, is left out.
- Steady state: the case takes the better part of an hour to get there, so short full load does no harm.

## What to check on hardware

A thermometer on the core beside each battery, one hour at 5 W in a room, then the same with full load. The rise over the air is what counts.

## Run it

`uv run --group docs python docs/simulations/case_heat/case_heat.py` (10 s)
