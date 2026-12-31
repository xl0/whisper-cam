# Which of the camera's own frequencies can the microphones hear?

**Answer: not the three large converters, for they share one clock. The small 2.2 V converter can beat with the microphones' clock anywhere from 0 to 480 kHz, and the rhythm of the data, 8 to 80 kHz, lies in the band heard.**

![Map of frequencies](highlight.png)

## Why it matters

The camera looks for faint hissing between 2 and 100 kHz. Its converters switch at 0.9 and 2.4 MHz, far above that, and yet they can be heard. When two frequencies meet
in anything that is not perfectly linear, their difference appears as a new tone: 2.400 and 2.420 MHz make 20 kHz. A microphone that samples 4.8 million times a second does the same with
any ripple on its supply. All microphones would hear such a tone at once, and the picture would show a source that does not exist.

## The way of the disturbance

![From converters and data over the supplies into the sampling microphone](circuit.svg)

## What was calculated

For every pair of frequencies on a board, all differences m x f1 - n x f2 with m + n up to 8, over the tolerances of both. The higher m + n, the weaker the product, as a rule.

| Pair | Tolerance | Lands at |
|---|---|---|
| Three converters among each other, carrier | one common clock | exactly 0 |
| The same if the controller does not run | 17 % each | 0 to 313 kHz |
| Twice the 2.2 V converter against the microphones' 4.8 MHz | 10 % and none | **0 to 480 kHz** |
| Three times 914 kHz against the 2.2 V converter | 1 % and 10 % | 75 to 610 kHz |
| Five times 914 kHz against twice the 2.2 V converter | the same | 0 to 754 kHz, weak |
| Crystals of the USB chips (12 and 8 MHz) against the microphones' clock | 50 ppm each | 0 to 2.4 kHz, weak |

The rhythm of the data needs no mixing. The FPGA sends the sound in packets, and with each packet the current rises for a moment: 10,900 times a second on the small board,
48,000 with 128 microphones, 80,000 with 208. USB works in slots of 1/8000 s.

## What it means for the boards

- The common clock of the three large converters is worth its small effort: without it they would beat right through the band.
- The 2.2 V converter cannot be synchronised; it is the one to watch on every board. The microphones have a linear regulator of their own behind it, with a place for a filter.
- For quiet measurements with the small board: laboratory supply, no USB. Compare a recording over the network with one over USB; what moves with the cable comes from the data.
- A line at exactly 8, 10.9, 48 or 80 kHz in a spectrum is the camera itself.

## Assumptions

The 10 % of the 2.2 V converter are an estimate; its data sheet gives only the typical frequency. The 1 % come from the controller's oscillator, the 17 % from TI's data sheet.
Packet rates: [gateware/README.md](../../../gateware/README.md).

## Not covered

**How loud any of this is.** The map says where to look, not whether anything is there: that hangs on layout and on the microphones' own rejection above 1 MHz, which nobody publishes.
The converters on the computer module are unknown, too.

First check on hardware: a recording in a quiet room, averaged over a minute, and a search for narrow lines common to all microphones, while the board warms up. A line that wanders belongs to the 2.2 V converter.

## Run it again

`uv run --group docs python docs/simulations/audible_interference/beats.py` lists the products, `--plot` draws the map. A second.
