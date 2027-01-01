# What does the hole through the board do to the sound?

**Answer: it lowers the microphone's resonance from 36 to about 30 kHz, and changes the sound between 20 and 40 kHz by up to 10 dB. A board of 1 mm with a hole of 0.8 mm keeps this within what calibration can take out.**

![Response](highlight.png)

## Why it matters

The microphones are soldered to the back of the board and hear through a hole in it. Air in a short tube has mass, the air in the microphone behind it is a spring:
together they ring, like a bottle when one blows over it. Near this resonance the sound is amplified more than tenfold and its phase turns by half a turn within a few kHz. The camera finds directions
from tiny differences in phase between microphones, so differences between the holes turn into errors in the picture.

## The path of the sound

![Cut through board, solder ring, port and microphone](circuit.svg)

## What was varied

Thickness of the board 0.4-1.8 mm, hole 0.6, 0.8 and 1.0 mm, plates and gaskets in front. For each case the unknowns were drawn at random: drill ±0.05 mm, thickness ±5 %, height of the solder
0.03-0.1 mm, damping, and the effective mass of the air at the openings.

## Board and hole

![Thickness and hole](hole_and_thickness.png)

A wider hole is better for the sound, but a ring of copper lies round it, to which the microphone's port is soldered tight. Opened to 1.2 mm, the ring leaves a 0.8 mm hole just the 0.2 mm of bare board that the board's maker asks for; a 1.0 mm hole would be too close.
A 1.6 mm board costs another 3 kHz; a thinner one than 1 mm gains one or two, and bends.

## What lies in front

![Front plate](front_plate.png)

A thin gasket does little harm. A 2 mm plate with 1.5 mm holes adds a second tube and a resonance near 20 kHz: the front of the case must stay open or thin there.

## What it means for the boards

- Array: 1.0 mm thick, holes 0.8 mm. The small board is as thick and has holes of 0.6 and 0.8 mm, half and half, to test this.
- An error of 0.05 mm in the drill moves the resonance by about 0.5 kHz, some 14 degrees of phase close to it. Every microphone has to be calibrated after assembly, in gain and in phase.

## Assumptions

- Sound as a plane wave in a chain of tubes with losses at the walls. Checked against a closed tube (exact) and against eight resonances that ST calculated for one of its microphones (AN4427): within 4 % for narrow
  tubes, up to 10 % too low for tubes of 0.8-1.0 mm.
- The microphone's own volume is fitted so that it resonates at 36 kHz, as its data sheet says.
- **The weakest one: the data sheet does not say on what board its curve was measured.** Read as the bare microphone, our boards come to 30 kHz. If Knowles' curve already includes a 1 mm board, they stay near 36 kHz, and the pictures here are too dark.

## Not covered

Anything above 80 kHz: the measured curve rises there and the model falls, so the microphone holds more than one resonance. The influence of neighbours and of the case.

First check on hardware: sweep one small board from 10 to 100 kHz against a reference microphone. The place of the resonance, 30 or 36 kHz, settles the open question. More on the choice of
microphone: [microphones.md](../../research/microphones.md).

## Run it again

`OPENBLAS_NUM_THREADS=1 uv run --group docs python docs/simulations/sound_port/port.py` prints all tables with their ranges (about a minute); `--plot` draws the pictures (seconds).
