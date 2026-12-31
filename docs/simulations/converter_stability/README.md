# Are the converters stable over all tolerances?

**Answer: yes, on paper. The lowest phase margin over 6,000 corners is 70 degrees, and 63 if the model itself is 30 % off; 45 is the usual minimum.**

![Phase margins](highlight.png)

## Why it matters

A switching converter holds its output steady by feedback: it measures the voltage and corrects. If the correction comes too late, the output
swings instead, at some 10 to 100 kHz. That is the band this camera listens to, so a converter that merely rings a little could be heard by
the microphones long before it troubles the electronics. Phase margin says how far the loop is from that: 0 degrees oscillates, 45 is a
common minimum, above 60 a disturbance dies away without ringing.

The carrier has a twist: an electronic fuse (eFuse) sits between each large converter and most of its output capacitance. The loop measures
ahead of the fuse, so what it sees changes with the state of the fuse.

## The circuit

![The converter with coil, divider, compensation, capacitors and eFuse](circuit.svg)

Three converters of one type (TPS54620) at 914 kHz: 4.1 V for the computer module, 5 V for the rest, 3.3 V for the Wi-Fi card. The last has no eFuse.
Values: [power.md](../../boards/power.md), section 3.

## What was varied

| | Range |
|---|---|
| Ceramics at the converter, what is left at the working voltage | 35-66 uF (4.1 V), 30-60 (5 V), 45-86 (3.3 V) |
| Polymer capacitors behind the eFuse, and their series resistance | 528-800 uF, 260-400 uF; 2.5-50 mohm |
| More capacitance on the plugged boards | 0, 47, 100 uF |
| eFuse | off, or on with 20 mohm up to what it regulates to at light load (170 mohm) |
| Load; input | 0.02-4 A; 5.9-9.45 V |
| The model itself | gain and the zero of the compensation, each 30 % up and down |

## The loop of the 4.1 V converter

![Loop gain](loop_gain.png)

Where the gain crosses one, the phase is far above -180 degrees in every corner. The gain margin is 10 dB or more: the gain could triple before the loop swings.
The capacitors behind the eFuse make the loop slower when it conducts, but not less stable.

## What it means for the board

The compensation as drawn (5.1 k with 10 nF, 47 pF beside them) serves all three converters. Nothing needs to change.

## Assumptions

- Gain of the error amplifier (1300 uS, 2.4 Mohm) and of the power stage (16 A/V): typical values of TI's data sheet SLVS949F.
- The delay of switching is a term at half the clock frequency. The converter's slope compensation is left out; it makes the true loop slower.
- What is left of the ceramics at voltage is estimated from the usual curves of such parts, not from these makers' curves.

## Not covered

- **The fourth converter** (TPS62A02A, 2.3 V for the array) has its loop inside. TI lists 10 to 47 uF at its output; with the plugged array ours sees
  nearly 100 uF, half of it behind the cable. TI asks to check such combinations: look at it with a load step.
- A load that is released and comes back within milliseconds: the eFuse blocks in between, and the loop is open.
- The input side is only a sum: the converters look like -1.4 ohm to the battery at 25 W and 6 V; 440 uF against 1 uH of wire is 0.05 ohm. That is far apart.

First check on hardware: load steps of 0.3 to 3 A on each converter before the module is plugged in. More than two visible swings means the model is wrong.

## Run it again

`uv run --group docs python docs/simulations/converter_stability/loop.py` prints typical margins, `--sweep` all tolerances, `--plots` draws the pictures. Seconds each.
