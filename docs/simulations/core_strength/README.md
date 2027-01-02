# How thick must the aluminium core be?

**Answer: a floor of 4 mm. Then the microphone board bows by 0.14 mm at most when somebody pushes on the front with 200 N, and by 0.07 when the camera is pushed on its tripod; 0.2 would act like a wrong focus. With 2.5 mm it was 0.26. Only a hard twist, 10 Nm with both hands, bows it more, by 0.40 mm. The core weighs 515 g.**

![Bow and stress of six cores](highlight.png)

## Why it matters

The core carries everything: microphone board, camera, computer, screen, straps, tripod. The microphones must lie in one plane to some tenths of a millimetre: a board that bows mixes up the distances from which the sound comes. And the core must not stay bent after a fall.

## The model

The core as `hardware/case/sandwich.py` cuts it, filled with bricks of 2 x 2 mm and 0.5 to 3.5 mm through the depth, 39,000 to 47,000 of them (CalculiX, C3D8I), 6082-T6: 70 GPa, yields at 250 MPa. **The core alone**, without front sheet, back piece and screen, which all help.

| Load | How it is held |
|---|---|
| Twist, 10 Nm: one hand pushes, the other pulls | free, the forces balance |
| 200 N on the middle of the front | at both sides, by the hands |
| 200 N outwards at one lower strap post | at the other side |
| 50 N backwards at the upper edge | at the tripod's seat |
| Fall from 1 m on an upper corner, 1.95 kg, rubber that gives way by 4 mm: 9.6 kN, static | free, the mass of the core pushes on |

Bow: the largest distance of the floor behind the microphone board from its best plane; a tilt does no harm.

## Results

Bow, and highest stress; wanted are at most 0.2 mm and 125 MPa, half of yielding (the fall: 250 MPa, and its bow doesn't matter):

| Floor, rim | Weight | Twist | Push on the front | Strap | Tripod | Fall |
|---|---|---|---|---|---|---|
| 2.5, 2.5 | 444 g | 0.58 mm, 59 MPa | 0.26 mm, 37 MPa | 0.08 mm, 94 MPa | 0.17 mm, 121 MPa | 0.89 mm, 383 MPa |
| 2.5, 3.5 | 458 g | 0.55 mm, 63 MPa | 0.25 mm, 37 MPa | 0.07 mm, 94 MPa | 0.17 mm, 121 MPa | 0.83 mm, 353 MPa |
| 2.5, 3.5, ribs of 3 mm | 474 g | 0.47 mm, 59 MPa | 0.18 mm, 55 MPa | 0.07 mm, 94 MPa | 0.14 mm, 123 MPa | 0.77 mm, 347 MPa |
| 3, 3.5 | 478 g | 0.50 mm, 56 MPa | 0.20 mm, 34 MPa | 0.06 mm, 93 MPa | 0.13 mm, 100 MPa | 0.73 mm, 310 MPa |
| 4, 2.5 | 502 g | 0.42 mm, 39 MPa | 0.14 mm, 26 MPa | 0.05 mm, 95 MPa | 0.07 mm, 69 MPa | 0.59 mm, 253 MPa |
| **4, 3.5** | 515 g | 0.40 mm, 43 MPa | 0.14 mm, 26 MPa | 0.05 mm, 94 MPa | 0.07 mm, 69 MPa | 0.55 mm, 244 MPa |

![Where it bends and where it is strained](map.png)

## What it means

- **The floor does it, not the rim.** A rim of 3.5 instead of 2.5 mm costs 13 g and brings next to nothing in stiffness. It is there for the heat and in a fall.
- **Ribs of 3 mm on a thin floor do no better than the same weight of floor**, and are more work.
- **Twist is the weak side**, as of any open tray. 0.2 mm are reached at about 5 Nm, that is 80 N with each hand against the other. Nobody measures like that; holding the camera takes a fraction of it. Front sheet and back piece close the tray and will help; by how much is not calculated.
- **The margin of 2 holds for the stress in all four everyday loads, for the bow only on the tripod and at the strap.** Under 200 N on the front it is 1.5.
- **After a fall on an upper corner the core is just at yielding, 244 of 250 MPa, without margin:** it may stay bent a little beside the eye in the top edge, where the rim is broken. With a floor of 2.5 mm it surely would (350 to 380). Thicker rubber there helps most: the force goes down as the way it gives grows.

## A closed frame, and the front sheet as a part that carries

Below, the chosen core is open: it is cut out round the battery wells. `closed_frame.py` adds parts to it. Bow in mm:

| | Weight | Twist | Push on the front | Tripod |
|---|---|---|---|---|
| As it is, open below | 514 g | 0.34 | 0.13 | 0.06 |
| Bottom rim alone | 557 g | 0.34 | 0.13 | 0.06 |
| Bottom rim, a bar of 10 x 3.5 mm behind each battery door | 565 g | 0.31 | 0.09 | 0.03 |
| Bottom rim, strip before and bar behind (a window) | 574 g | 0.27 | 0.08 | 0.045 |
| **Shield's front sheet, 1 mm, fixed to the wedges under the fingers and the top edge** | 714 g | **0.11** | 0.08 | 0.055 |
| **The same, and fixed to a bottom rim** | 768 g | **0.08** | 0.08 | 0.02 |
| The same and the bars | 776 g | 0.07 | 0.06 | 0.02 |
| The floor goes on round the battery opening, 14 mm wide, 4 thick, with bottom rim and gussets | 590 g | 0.30 | 0.08 | 0.04 |
| ... 8 mm wide | 575 g | 0.32 | 0.09 | 0.03 |
| ... without the bottom rim | 555 g | 0.31 | 0.11 | 0.04 |
| **Floor round the opening, bottom rim, and the front sheet** | 802 g | **0.06** | **0.05** | 0.03 |

Looked at and dropped: batteries lying flat in a bulge of the back piece, which leaves the core a whole tray: 666 g, 0.23 / 0.06 / 0.05 mm, with the front
sheet 0.04 / 0.04 / 0.03, and batteries some 4 K cooler. The bulge, 57 mm deep instead of 37.5, is in the way of the keys and of lying flat, and with the
front sheet the frame is stiff enough without it.

- **A bottom rim alone does nothing**: its ends hang free. With bars the loop is closed and holds.
- **The front sheet does most.** With the core it makes a closed box, and the weak side of the open tray, twist, is gone. It and the wedges are in
  Shield anyway: the 200 g are not new weight. With it the bars are not needed.
- **Decided: the floor goes on round the battery opening** (the owner's idea): a closed frame, milled from behind like the rest, as the battery passes behind
  the strip at the side. Metal stands behind the rubber of the lower corners again. Strips of 8 to 9 mm do not cover the battery: it stays about 1.5 K
  warmer than with the corners open, 12.5 K over the air instead of 11.
- The sheet is taken as glued all along. Screws every 30 to 40 mm come near to that; five or so to a side, as drawn now, less. A plastic front (Bevel) does far less.

## As built: closed frame, sheet on screws, doors as props

The tables above are of the core of revision b4d736c, open below. Since then the floor goes round the battery openings, the bottom rim is 6.5 mm thick and the lower corners are solid: 601 g.
In Shield, the shape that goes on, a thin aluminium frame (127 g) lies between core and front sheet (101 g), screws hold them every 32 to 35 mm, the battery doors are hollow blocks of aluminium
that stand without play between corner and core, and 9 mm of rubber on the slanted corners give way by 6.
`shield_sheet.py` takes the parts from the model; between sheet, frame and core it joins only squares of 6 mm round the screws. Bow in mm, highest stress in MPa; falls from 1 m, 2.08 kg, 6.8 kN:

| | Twist, 10 Nm | Push on the front | Strap | Tripod | Fall, upper corner | Fall, lower corner |
|---|---|---|---|---|---|---|
| Core alone | 0.35, 41 | 0.10, 49 | 0.03, 85 | 0.05, 63 | 175 | 1030 |
| **As built** | **0.09, 62** | **0.07, 26** | **0.01, 79** | **0.04, 37** | **198** | **259** |
| The same as if glued | 0.07, 21 | 0.05, 15 | 0.01, 72 | 0.03, 31 | 84 | 193 |

- **Everyday loads: a margin of 2 and more**, for bow and stress. With screws the sheet does nearly what glue would. This is Shield only; a plastic front does far less.
- **The fall on a lower corner is just at yielding** (259 of 250 MPa, at a screw that holds the frame on the strip), where the strip alone would see four times as much. It rests on two things
  nobody has tried: the doors bear without play (the latch draws a wedge under them), and the rubber gives way by 6 mm. With a door that is open, missing or loose the strip bends.

## How it came to that: the door as a prop, and the frame before the core (`door_carries.py`, for the shape of revision 7ba5a09)

Fall from 1 m on a lower corner, 2.08 kg. The battery door fills the room between the solid corner and the core above; here it bears on both. Highest stress in MPa, rubber giving way by 4 mm (10.2 kN); it falls
as the way grows, 6 mm: two thirds, 8 mm: half.

| Shield | Strip | Corner, rim | Pocket above | Door | Elsewhere |
|---|---|---|---|---|---|
| Strip 2.5 mm alone, as built | 720 | 340 | 180 | | 540 |
| Strip 4 mm alone | 430 | 270 | 230 | | 530 |
| **Door of aluminium, walls of 3 mm, 21 g** | 210 | 190 | 210 | 270 | 270 |
| Door of nylon with glass, the same shape, 11 g | 330 | 220 | 190 | 60 | 290 |
| ... solid, 19 g | 290 | 210 | 190 | 60 | 240 |
| Strip 4 mm and door of aluminium | 180 | 180 | 210 | 270 | 280 |

- **The gap counts.** The strip yields after the corner has come 0.28 mm nearer; a gap of 0.2 mm in all is closed before, but costs: with the door of aluminium the strip then sees 330 instead of 210 (265 with 6 mm of way, 230 with 8).
- The core without an aluminium frame before it (plastic fronts): the door of aluminium brings the strip from 1240 to 210 as well, but sees 560 itself, and other places 450.
- Not in it: the joint is taken as glued, in truth it only presses; stresses beside the loaded corner and in the joints at the screws are left out.

Between core and sheet, screws into the core (bow in mm, twist / push / tripod): aluminium frame 161 g 0.09 / 0.07 / 0.04; wedges of aluminium, the rest ABS, 110 g 0.18 / 0.08 / 0.03;
with aluminium posts at the screws, 119 g 0.17 / 0.07 / 0.03; all of nylon with glass, 81 g 0.21 / 0.09 / 0.03.

## Are the cut-outs behind the batteries needed?

No longer (the owner's question, 2027-01-02). They were made to keep the batteries cool, and the [3D calculation](../case_heat_3d/README.md) showed that
they don't. Nor do they save depth: the battery slides out behind a strip of 2.5 mm, so aluminium of 2.5 mm fits all over, in the place of the well's front
wall. Shape of revision 89d1bd3, bow in mm, stress in MPa:

| | Weight | Twist | Push | Fall, upper corner | **Fall, lower corner** |
|---|---|---|---|---|---|
| Core alone, as built | 596 g | 0.35 | 0.10 | 175 | 1031 |
| Core alone, floor closed | 643 g | 0.30 | 0.07 | 174 | 806 |
| Shield with sheet, frame and doors, as built | 814 g | 0.09 | 0.065 | 198 | **259** |
| **The same, floor closed** | 860 g | 0.08 | 0.06 | 197 | **149** |

About 14 g of plastic fall away. The four screws of the microphone board that hang in the air get metal behind them (studs pressed in from the front: no holes
through, water), and the FPGA its way for the heat.

## Where it is weak

- The loads are guesses, the fall most of all: all of the mass stopped by one corner, rubber as a spring, no other part giving way. The true force may be half or double.
- Steps of the grid stand for round and slanting edges, so stresses at single corners are rough, perhaps by 30 %. Nodes where a load or a hand acts are left out.
- The lowest third of the microphone board lies before the battery wells, where there is no core; what holds it flat there, wells and front piece, is not in it.
- Screws, threads and the steel insert of the tripod are not in it.

## What to check on hardware

A straight edge and a feeler gauge across the front of the bare core, held at both sides, 10 kg on the middle: 0.07 mm of bow. Then the same with the camera closed, and a twist with both hands.

## Run it

`uv run --group docs python docs/simulations/core_strength/shield_sheet.py` for the camera as built, and
`uv run --group docs python docs/simulations/core_strength/core_strength.py` (ten minutes; needs `freecadcmd` and CalculiX, `ccx`). `CCX_HOST=name` in front sends the solving to another machine with `ccx`, each load by itself. It solves on one thread: on four, this version of CalculiX (2.21) now and then returned a wrong solution.
First it bends a strip of 2.5 mm and compares it with the formula: 1.79 mm against 1.83.
