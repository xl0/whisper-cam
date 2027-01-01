# Does every microphone see one clean clock edge?

**Answer: with a coil of 47 nH at each buffer, yes: the edge falls back by 18 mV at most, where 90 are harmless. With 0 ohm in its place, 22 of the 240 microphones on both boards could count some edges twice.**

![Edges with 0 ohm and with the coil](highlight.png)

## Why it matters

Each microphone delivers one bit at every edge of a 4.8 MHz clock. An edge needs up to half a nanosecond to travel along a line, and is reflected at every branch and at every microphone. If the voltage falls back while it is on
its way through the switching threshold, a microphone may count one edge as two. Its data then slip against all others, and the camera computes directions from sound that is a sample late.

The data sheet of the microphone (SPH0655LM4H-1, table 6) sets the measure: it switches somewhere between 0.35 and 0.65 of the supply, and its two thresholds lie 90 to 360 mV apart. **A step back of less than 90 mV can never make a
second edge; a larger one can, if the part is an unlucky one.**

## The circuit

![A clock line from the buffer to its four microphones, with lengths](circuit.svg)

A buffer (LMK1C1104, 60 ohm) drives four microphones over a branched line. Right at the buffer there is a place for one part in series. The array has 52 such lines, the small board 8.

## What was varied

All 60 lines were read from the board files as they are routed, 27 to 82 mm of copper each. The parts and the corners:

| | Typical | Corners |
|---|---|---|
| Buffer | 60 ohm | 40, 60, 80 ohm |
| Its edge, ahead of that resistance | 0.15 ns | 0.3, 0.6, 1.2 ns |
| Input of a microphone | 15 pF | 5, 8, 15, 20 pF |
| Track | 50 ohm, 6 ps/mm | 45, 50, 55 ohm |
| Part at the buffer | 0, 15, 33 ohm; 33, 47 nH | coils ±5 % |

## All microphones

![All microphones](all_microphones.png)

| Part at the buffer | Largest step back, typical | Microphones above 90 mV: small board, array | Slowest edge, typical |
|---|---|---|---|
| 0 ohm | 199 mV | 4 of 32, 18 of 208 | 3.6 ns |
| 15 ohm | 145 mV | 3, 4 | 4.4 ns |
| 33 ohm | 121 mV | 1, 0 | 4.5 ns |
| 33 nH | 17 mV | 0, 0 | 2.7 ns |
| **47 nH** | **2 mV** | **0, 0** | **2.3 ns** |

A resistor makes every edge slower and helps little. The coil holds back only the fastest part of the edge, the part that rings. Over all corners and all 60 lines:

| | 0 ohm | 33 nH | 47 nH |
|---|---|---|---|
| Largest step back | 258 mV | 42 mV | **18 mV** |
| Highest voltage at a supply of 1.98 V (5.0 V allowed) | 2.13 V | 2.34 V | 2.40 V |
| Lowest voltage (-0.3 V allowed) | -0.15 V | -0.36 V | **-0.42 V** |
| Slowest edge | 5.4 ns | 5.0 ns | 4.8 ns |

## The small board with two types of microphone

Half of its microphones are SPH0641LU4H-1. That data sheet gives neither the capacitance of the clock input (the sister type SPH0641LM4H-1: 5 pF) nor the distance of the two thresholds; they lie
between 0.3 and 0.7 of the supply. So its input was varied. The corners are those of the table above, but for the 5 pF, which the first type is not given here.

| Input of the second type | Largest step back with 47 nH: typical, corners | With 0 ohm, typical: microphones above 90 mV | Lowest voltage in the corners, 47 nH | Slowest edge, 47 nH |
|---|---|---|---|---|
| 3 pF | 52, 48 mV | 12 of 32 | -0.53 V | 4.4 ns |
| 5 pF | 33, 50 mV | 11 | -0.39 V | 4.4 ns |
| 8 pF | 8, 45 mV | 6 | -0.28 V | 4.4 ns |
| 15 pF | 0, 17 mV | 4 | -0.24 V | 5.1 ns |
| 20 pF | 1, 35 mV | 3 | -0.24 V | 6.4 ns |

**The coil is needed more than before, and it suffices**: below 90 mV everywhere. Whether 90 mV is harmless for the second type too, its data sheet does not say. With 5 pF or less the undershoot passes
-0.3 V in the worst corners.

## What it means for the boards

- **47 nH, low Q** (Sunlord SDCL1005C47NJTDF) at each of the 60 buffer outputs. A coil with high Q, as wire-wound ones have, would undershoot more.
- Two things are not ideal in the corners. With a 40 ohm buffer, 5 pF microphones and the highest supply together, the undershoot passes the limit of -0.3 V by 0.12 V; from 8 pF or from 60 ohm up it does not. And the microphone is
  specified with edges of 3 ns: with a weak buffer or 20 pF they are slower, whatever part is fitted.

## Assumptions

- The buffer is a voltage source with a ramp behind a resistance. Its edge is as fast as the typical one of the data sheet, or slower. If the real one takes 1.2 ns, even 0 ohm is harmless (14 mV).
- 15 pF is the typical value of the data sheet; no limits are given. Losses of copper and board are included, estimated for this material.
- Impedance: solved on the boards with a field solver for 14 of the lines, 50 ohm at the median, up to 60 at a few narrow spots. The coil's Q and self-resonance come from a distributor's data.
- With an edge of 0.15 ns, faster than the corners above, 47 nH leaves 55 mV at one microphone in one corner. That is still under 90 mV.
- The method agrees within 20 mV with a separate calculation in time steps, for one line without losses.

## Not covered

Vias, crosstalk from neighbouring lines, noise on the supply of the buffers, and the behaviour of the microphone's input beyond its thresholds.

First check on hardware: small board, line MCLK6 at MK22 and MK23, then MCLK1 at MK3; array, buffer 9, line 1 at MK151. Use a probe of 1 pF or less with a short ground: an ordinary one adds as much load as a microphone.
If the edges are clean with 0 ohm, the coil can go.

## Run it again

`uv run --group docs python docs/simulations/clock_lines/clock_lines.py` reads both boards, prints the first table and draws the pictures (10 s); `--corners` runs the corners for the three worst lines of each board (half a minute), `--mixed` the small board with its two types. `topology.py`
reads the lines from the board files. The table of the corners is from a run over all 60 lines, which takes minutes.
