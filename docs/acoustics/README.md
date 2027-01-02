# Acoustics, step by step

How does a disc of microphones become a picture? A series of eight notebooks is to explain it for engineers who know nothing of acoustics,
with calculations that one can run and change. **The first is there**; the others follow one by one. Until then:

- the ideas in short: [ARCHITECTURE.md](../ARCHITECTURE.md) 2 and 3;
- all results, in the style of a report: [array simulation](../research/array-simulation.md), and [host/README.md](../../host/README.md) for
  focus, sources, distance, echoes and listening;
- the simulator behind them: `agent-loop/array/sim.py`.

| No. | Notebook | What it will show |
|---|---|---|
| 1 | [One source, two microphones](01-two-microphones.ipynb) | how a difference in time gives a direction, and when it is ambiguous |
| 2 | Beamforming | adding many microphones in step; the first map |
| 3 | Sharpness and ghosts | what the diameter, the number and the places of the microphones each do |
| 4 | Close up | curved waves, focus, and how far the distance can be told |
| 5 | From one-bit stream to sound | what the microphone delivers, and the two filters in the FPGA |
| 6 | Our methods | level map, sharpened map, list of sources |
| 7 | Echoes and limits | reflections, tones, noise, the weakest sound |
| 8 | Making it fast | fitting grids, two stages, small numbers on a graphics processor |

When a notebook covers a part of the array simulation, that part is taken out there.

To run one: `uv run --group docs jupyter lab docs/acoustics`, or open it in an editor that knows notebooks. On GitHub they can be read as they are.
