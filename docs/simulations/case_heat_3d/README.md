# Does the simple sum of the heat hold, in three dimensions and on the real shape?

**Answer: yes for the batteries, within 3 K, but they get warmer than it said, not cooler: 14 K above the air with the computer at 5 W, 19 K at 12 W. So they stay below 60 °C in air up to about 46 °C, at full load 41. The computer's chip stays cooler than it said: 21 K above the air at 5 W, 38 at 12.**

![The 3D calculation beside the simple sum](highlight.png)

## Why it matters

Several decisions rest on [case_heat](../case_heat/README.md), which treats the camera as one plate with a few resistances: batteries in plastic wells, the core cut out round them, no fan. This is a second calculation that shares nothing with it but the watts.

## What comes out

![Temperatures on the skin and in two cuts](temperatures.png)

K above the air; shape Shield as of revision 7ba5a09, all metal anodised, air at 25 °C, camera upright:

| Computer | Batteries: mean, warmest spot | Simple sum | Chip, its case | Simple sum | Warmest place outside | Where hands hold it |
|---|---|---|---|---|---|---|
| 5 W | 13.7, 15.0 | 11 | 21 | 26 | 18.5, middle of the screen | 13 |
| 12 W | 19.0, 20.5 | 16 | 38 | 54 | 23, top edge of the core | 21 |

In air of 45 °C everything is some 1 to 2 K less above it, as warm things radiate more: batteries 12.5 (warmest spot 13.8) and 17.4 (19.0). The top edge is then at 67 °C at full load: too hot to hold.

**The whole camera is one warm body.** Aluminium spreads the heat so well that the batteries get 0.9 K for each watt, nearly wherever in the camera it arises. What counts is the sum of the watts and the 1,170 cm² of skin:

| K for each watt in | Batteries | Computer's chip | Core | FPGA | Taken here, W |
|---|---|---|---|---|---|
| computer's chip | 0.9 | 2.6 | 1.2 | 1.1 | 5 or 12 |
| screen's electronics | 0.9 | 0.8 | 0.7 | 0.7 | 4 |
| carrier board | 0.9 | 1.3 | 1.1 | 1.0 | 1.5 |
| microphone board, spread out | 0.9 | 1.2 | 1.2 | 1.5 | 1.4 |
| FPGA | 1.5 | 1.1 | 1.1 | 13.6 | 1 |
| both batteries together | 4.4 | 0.9 | 0.9 | 1.2 | 0.3 |
| camera head | 0.9 | 1.3 | 1.2 | 1.1 | 0 |

Measured watts can be put in here without a new run: multiply and add. Made for 13 W in all; at 20 W it gives 1 K too much.

## Where the simple sum was wrong

- **Batteries 2 to 3 K too cool**: it lets them give heat to the air through well and front. In truth they sit in the middle of air and metal that are as warm as they are.
- **Chip too warm**, at 12 W by 15 K: in it each watt of the computer warms the core by 2.2 K, here by 1.2. Here the skin is larger (sides, top and guards count), and in Shield the front sheet is joined to the core by metal. With a plastic front (Bevel) it is 43 K, still 11 less.
- **Wells and cut-outs hardly matter.** It gave 2.5 to 6 K for the 1.5 mm of air round the wells, and 4.5 to 10 K for wells against batteries on the core. Here, K above the air:

| | Batteries, 5 W | 12 W |
|---|---|---|
| As it is: closed frame, wells of plastic, 1.5 mm of air | 13.7 | 19.0 |
| The well touches the core | 13.6 | 19.0 |
| The well itself of aluminium, joined to the core: as if the batteries lay against it | 13.4 | 19.9 |
| The shape before (b4d736c), the core's lower corners open | 13.4 | 18.5 |
| Doors of solid aluminium instead of plastic | 13.6 | 19.1 |

## Does the rubber keep the heat in?

Little. Guards and grips cover 23 % of the skin and pass 17 % of the heat (rubber of 0.2 W/mK). K above the air, 5 W / 12 W:

| Rubber | Batteries | Chip |
|---|---|---|
| that conducts half as well | 14.0 / 19.5 | 21.5 / 39 |
| **as it is** | 13.7 / 19.0 | 21 / 38 |
| that conducts well, 1 W/mK (to be had) | 13.1 / 18.2 | 20.5 / 37 |
| like aluminium, the best that could be | 12.8 / 17.6 | 20 / 36 |

## Shield or Bevel, anodised or bare

| K above the air, 5 W / 12 W | Batteries | Chip | Warmest place outside |
|---|---|---|---|
| **Shield, anodised** | 13.7 / 19.0 | 21 / 38 | 18.5 / 23 |
| Shield, bare aluminium | 16.8 / 23.5 | 25 / 45 | 21 / 30 |
| Bevel, anodised | 14.8 / 20.5 | 23 / 43 | 20 / 28 |
| Bevel, bare aluminium | 15.6 / 21.5 | 24 / 45 | 21 / 30 |

Shield is 1 to 1.5 K better. Bare metal costs Shield 3 to 4.5 K, Bevel, which shows less of it, 1.

## Which guess matters most

Each alone 30 % lower and higher, computer at 5 W; change of the batteries in K:

| | 30 % less | 30 % more |
|---|---|---|
| **What the skin gives to the air, by flow and radiation** | **+4.3** | **-2.4** |
| Computer's watts | -1.3 | +1.3 |
| Screen's watts | -1.1 | +1.1 |
| Microphone board's watts, with the FPGA | -0.8 | +0.8 |
| Carrier's, batteries' own watts, each | -0.4 | +0.4 |
| Plastic, rubber and foam | +0.4 | -0.2 |
| Air and radiation in the gaps inside | +0.3 | -0.2 |
| Aluminium, boards, spacers, screen, heat pad, inside of the batteries | 0.1 or less | 0.1 or less |

The chip feels the heat pad too: +1.7 and -1.0 K; the FPGA the copper of its board: +3.3 and -2.2 K.

## What it means

- **Count on 46 °C of air, not 49**, for batteries of 60 °C in typical use, and 41 at steady full load.
- **Only fewer watts help**, or more skin. A watt saved in the screen is worth as much to the batteries as one in the computer. Wells, air gaps, cut-outs and doors can be chosen for strength and ease of making; heat has no say.
- **Anodise Shield's sheet.** It is the largest single measure that costs nothing else.
- In hot air at full load the metal edge above is too hot to hold, though the guards and grips are cooler by some 2 K only. The program should slow the computer down before that.

## The model

The shape comes from `hardware/case/sandwich.py`, cut into bricks of at most 2.5 mm, finer where a part is thin: 735,000 of them, solved with CalculiX.

- **Parts**: aluminium of the core 170 W/mK, of the sheet 135; plastic and rubber 0.2, foam 0.04; boards 16 to 30 along and 0.35 through, from their layers of copper; heat pad 3; battery 0.6 across and 10 along. Parts that touch in the drawing are taken as joined, screws left out.
- **Air inside**: taken as a solid that conducts as still air does, times what its own flow adds in an upright gap (ElSherbiny, 1982; 1.0 up to 10 mm, 1.5 at 20 mm), plus radiation across the gap's smallest width, emissivity 0.9 on both sides. Radiation from wall to wall is thus not followed ray by ray.
- **Outside**: free convection (Churchill and Chu for upright faces, McAdams for upper and lower ones) and radiation, emissivity 0.9 (Bevel's steel plate too: painted), bare aluminium 0.1, both at each place's own temperature, repeated until it fits. They come to 9.9 W/m²K, 58 % of it radiation; the simple sum took 10.
- **Left out or simplified**: straps, cables, screws, latches, single microphones, keys' details; the carrier's parts are boxes; screen and its electronics are two blocks; the gaps at the seams are closed.

## How far to trust it

- **Against formulas**: an aluminium strip warmed at one end, straight and leaning as Shield's front does, comes out within 8 % of the formula, mostly on the warm side. Most of that is skin lost at edges, which counts less on the camera (some 2 %, an estimate).
- **Bricks**: 4, 2.5 and 1.7 mm give 13.7, 13.7 and 13.6 K for the batteries.
- **Heat in and out** agree within 0.01 % in every run. One case solved with the other solver of CalculiX too: same result.
- What is left is the skin and the watts: **within some 4 K for the batteries**, if the watts are right.

## Where it is weak

- The air inside doesn't rise from below to above, so the upper part is warmer in truth and the batteries, which lie below, a little cooler.
- No sun, no hands, no wind; steady state. Sun can add 10 K and more; wind cools.
- All watts are estimates; the screen's are put over its electronics, while part of them arise in its lighting.
- The chip's own inside, from silicon to case, is not in it, for computer and FPGA.

## What to check on hardware

As in [case_heat](../case_heat/README.md): a core with heating resistors, one hour. Put the true watts into the table above; batteries' places more than 4 K off mean that the skin gives off less than assumed.

## Run it

`CCX_HOST=name uv run --group docs python docs/simulations/case_heat_3d/case_heat_3d.py` (about an hour; needs `freecadcmd` here and CalculiX, `ccx`, on the other machine, 1 to 4 GB for each of 12 runs at once). Names of single sets behind it (`base`, `well`, `style`, `guess`, `mesh`, `before`, `check`, `pictures`) run only these.
It takes the case as last committed; `REV=` takes another revision. Results are kept in `hardware/case/out/heat3d` and used again as long as shape and model stay the same. It stops if outer air could get into the case through a hole wider than 7 mm.
