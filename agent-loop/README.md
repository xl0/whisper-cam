# agent-loop: tools for checking the work

## port/
`OPENBLAS_NUM_THREADS=1 /usr/bin/python3 -B port/port.py` (numpy, under a minute). Acoustic model of
the path through plate, gasket, PCB hole and mic port: resonance and response change, with ranges.
Self-checks against a closed tube and ST's AN4427 table. Behind "The port through the board" in
`docs/microphones.md`; refit to the tile's measurements.

## array/
Simulator for planar microphone arrays, behind `docs/array.md`. Run from `agent-loop/array/`, with
`OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4`. The first three need numpy and matplotlib; the last three torch
and a GPU.

| File | Use |
|---|---|
| `sim.py` | the library: layouts, `profile()` (worst and mean sidelobe, beam width), `wave()`, beamformers |
| `check.py` | closed-form and time-domain checks, 25 s. **Run after any change to `sim.py`** |
| `study.py NAME...` | tables and plots of `docs/array.md`: `ref layouts count builds errors focus band noise methods` (a minute at most each) |
| `optimise.py N D_mm out.csv` | new layout: moves microphones to push the worst sidelobe down |
| `subsets.py in.csv out.csv` | which positions to fit first (64, 96, 128), pairs and clock groups |
| `wideband.py mixed\|faint\|fp16` | cheaper wide-band maps against the dense one, 3-10 minutes |

- `layouts/`: optimised layouts of the count-and-diameter sweep (`n128_d131` = 128 mics, 131 mm) and
  the dedicated boards used for comparison. CSV in mm.
- The proposed board: `optimise.py 208 132 a.csv --q 2000 --q2 3130 --relax 4.5 --dmin 6 --seeds 7
  --steps 1500`, then `subsets.py a.csv docs/array-208.csv --tries 2 --refine 1200`.
- A new study: a function in `study.py`, its expectation in the docstring first.
- Trap: a layout optimised up to `--q` has high sidelobes just beyond it. Judge at `q` or below.
