# What happens when a supply is plugged or unplugged while the board runs?

**Answer: 5 V holds, and nothing flows back into any source. But when the carrier comes or goes, the FPGA loses its core supply, for 6 ms to 0.5 s, and starts again; for 5 to 13 s if the carrier is switched off with its cable in.**

![Carrier goes and comes](highlight.png)

## Why it matters

On the bench the small board and the array can be fed from USB and from the carrier at the same time. Whoever plugs and unplugs wants to know three things: does the recording break off, does the board recover by
itself, and can one source push current into another, say into the port of a notebook?

## The circuit

![Circuit](circuit.png)

The carrier goes first. Its 5 V feeds the board, tells both switches to take the carrier (above 4.0 to 4.6 V), and holds the board's own 2.2 V converter off through a transistor (threshold 1.0 to 2.5 V). The array
is the same with one USB port. The build for the camera has none of this: it has only the carrier.

## Results

At peak load; lowest voltages, and how long the FPGA's core is below the 0.87 V at which it may forget its program:

| Event | 5 V | 3.3 V | Core is gone for |
|---|---|---|---|
| USB plugged or unplugged while the carrier feeds | 4.9 | 3.3 | not at all |
| Carrier comes, USB plugged | 4.3 | 3.3 | 6 ms |
| Cable to the carrier pulled, USB plugged | 3.9 (3.6 at worst) | 3.3 | 0.28 s (0.14-0.46); array 0.32 s (0.16-0.53) |
| Carrier switched off, cable stays, USB plugged | 3.9 | 3.3 | **5 s, 13 at most** |
| Small board on two USB ports, the higher one pulled | **3.2** | **3.1** | not at all |

The gap comes from the order of things. At 4.3 V the switches let go of the carrier, but the own converter is held off until the carrier's 5 V has sunk below the transistor's threshold. Only 43 kilohm empty that line.

![How long](how_long.png)

On two USB ports at different voltages, the higher one feeds and the other's eFuse blocks. It needs typically 50 us to conduct again, and TI gives no maximum. If it took 100 us, the 3.3 V would fall to 2.4 V and the network link would probably drop. The FPGA keeps its core either way.

![Two USB ports](two_ports.png)

## What it means for the boards

- The FPGA starts anew whenever the carrier comes or goes: programs on the PC must expect the stream to stop. No damage follows.
- Without the seconds of waiting: 1 kilohm from the cable's 5 V to ground brings the 5 s to 0.13 s. It is a proposal, not on the boards as simulated.
- Use one USB port for power, or two at the same hub. 47 uF more at the 5 V would close that hole (lowest 3.8 V at the typical 50 us).
- The flat cable itself is not made to be pulled under power; the case is calculated because it will happen.

## Assumptions

- No maker's model exists for these chips. eFuse (TPS259470A), switch (TPS2116) and converter (TPS62A02A) are small state machines built from their data sheets: resistance, thresholds, delays, current limits. Typical delays.
- Ceramic capacitors keep 45-70 % of their value at voltage [estimated]. Loads at their peak, 0.12 ohm of cable to a port.
- For the carrier switched off: its own loads take 0.5 A down to 2.4 V and nothing below. This decides the 5 s, and is a guess.

## Not covered

Spikes from cable inductance, contacts that bounce, and how the FPGA loads its program afterwards. Whether the 0.87 V are exact does not matter: the core goes to zero.

First check on hardware: 5 V, 2.2 V and 1.1 V on an oscilloscope while the carrier is switched off with USB in, then while the higher of two USB ports is pulled.

## Run it again

`uv run --group docs python docs/simulations/supply_changeover/supply_changeover.py`: prints the table for both boards and draws the pictures. 20 s.
