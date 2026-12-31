# Where do the volts go on the way through the copper?

**Answer: no path loses more than it may. The tightest are the 2.5 V path of the small board (74 of 75 mV, nearly all of it harmless), the farthest microphones of the array (105 of 120 mV), and the 2.3 V for the array on the carrier (44 of 69 mV).**

![All paths](highlight.png)

## Why it matters

Copper on a board is thin: a track of 1 mm width and 10 cm length has about 50 milliohm, and an ampere loses 50 mV in it. Chips that run on 1.1 or 1.8 V have little to spare. What matters most is where the loss occurs:
ahead of a regulator it only uses up reserve, behind the last regulator the chip gets that much less.

## The path

![Copper as resistors between plug, eFuse, regulator and load, and back through ground](circuit.svg)

## What was calculated

A field solver took the copper of all layers, planes and vias from the board files and sent the peak current of every load through it, there and back through ground. Each board was solved for every way to feed it; the pictures show the worst for each
supply. A path may lose 3 % of its voltage; four paths of the array have limits of their own, 90 or 120 mV, which its regulators can bear.

### Small board

![Small board](small_board.png)

Most is lost on the 5 V between the USB port "Data" and the regulators: 46 mV in one net, `5V_SW`. The 2.5 V path is at its limit only because this loss is measured against 3 % of 2.5 V. Two regulators follow, and behind them 3 mV are left.

![Map of 5V_SW](small_board_map.png)

### Array

![Array](array.png)

The farthest microphones get 56 mV less than their regulator gives. They need 1.65 V and have about 1.74 V.

![Map of the microphone supply](array_map.png)

### Carrier

![Carrier](carrier.png)

The module loses 44 mV at 3 A. The 2.3 V for the array has the least reserve; that is why its converter is set above the 2.2 V that the array wants.

## What it means for the boards

Nothing needs to be wider. If the array ever draws more on its 1.8 V, the supply track of half B is the first to widen.

## Assumptions

- Currents: estimates from data sheets, in `hardware/tile/tile.power.toml`, `hardware/array/array.power.toml` and, for the carrier, [`carrier.power.toml`](carrier.power.toml). On the small board they are the array's numbers, too high for 32 microphones.
- **Copper at 25 °C.** At 60 °C it has 14 % more resistance: the small board's 2.5 V path would lose 83 mV, more than its 3 %, but still ahead of the regulators; the array's worst path 119 of 120 mV.
- Copper as thick as drawn, 25 um in the vias. The solver's own error is up to 6 mV on a path.
- Only copper counts. The drop in eFuses, switches, beads, plugs and cables comes on top; for the 2.2 V of the array see [array.md](../../boards/array.md), section 6.

## Not covered

Fast changes of current, which the capacitors serve and not the copper. The flat cable between the boards. The battery's wires and contacts.

First check on hardware: with 208 microphones running, the voltage between the array's regulator U25 and the resistor R139, and at the input of U25. It needs 2.0 V there.

## Run it again

`uv run --group docs python docs/simulations/voltage_drop/voltage_drop.py` draws the bars from `drops.json`. The solving itself was done with `kp power`, a tool for KiCad boards that is not part of this repository; `collect.py` turns
its result folders into `drops.json`. The two maps are pictures of the same tool.
