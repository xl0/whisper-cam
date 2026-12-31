# Does the computer module survive when a converter fails short?

**Answer: yes, on paper. The converter's own output jumps to 13.3 V, but the module sees at most 4.5 V; it is made for up to 5.2 V.**

![Voltages after the failure](highlight.png)

## Why it matters

When a step-down converter dies, it often dies with its upper switch as a short: the output then gets the full input voltage. Here that is up to 10 V
on a line for 4 V, and behind it sits the most expensive part of the camera, a computer module. An electronic fuse (eFuse, TPS259470A)
stands between the two. It opens when the voltage is too high, but it needs a moment. The question is what passes in that moment.

## The circuit

![The failed switch, the coil, and the eFuse between converter and module](circuit.svg)

## What was varied

128 corners for each supply: capacitance on both sides, starting voltage, the eFuse's threshold, load or none, the coil's value. The sizing case shown here is worse than the
data sheets: the source is at 10.6 V, the most the USB input lets through, behind only 0.05 ohm. The eFuse takes 3 us instead of the typical 1.2, and the coil keeps only a tenth of its
inductance once it saturates.

| | Converter side | Limit of the eFuse | Load side | Limit of the load |
|---|---|---|---|---|
| 4.1 V, computer module | 13.3 V | 28 V | **4.5 V** | 5.2 V recommended |
| 5 V, array, screen, camera | 13.5 V | 28 V | **5.6 V** | 6.5 V, absolute maximum of the array's converter; screen and camera give none |

With typical values instead (9.45 V, 1.2 us, a coil that keeps 30 %) the loads see 4.4 and 5.4 V.

## What it means for the board

- The eFuse alone is enough. There is deliberately no clamping diode: with the short still there, it would try to hold the batteries at 6 V, and burn.
- **The large capacitors behind the eFuse are part of the protection.** They take up what passes in the first microseconds. The sums count on 440 uF at 4.1 V and 220 uF at 5 V;
  they must not be made smaller to save space.

## Assumptions

- The lower switch never turns on, the source has no current limit, and nobody else reacts. All three are pessimistic.
- Capacitors with 3 mohm and no inductance: spikes shorter than about 1 us are not in the model.
- The module's limit is the recommended one; its maker publishes no absolute maximum.

## Not covered

A second fault, the eFuse failing short as well. The screen and the camera, for which no limit is published. Spikes from wiring inductance.

First check on hardware, before any module is plugged in: feed each converter's output from a laboratory supply and raise it slowly. The load side has to switch off at
4.65-4.83 V (4.1 V supply) and 5.40-5.60 V (5 V supply).

## Run it again

`uv run --group docs python docs/simulations/converter_fails_short/buck_short.py --worst` prints the table, `--plot` with it draws the picture, `-h` lists what can be varied. About 10 s.
