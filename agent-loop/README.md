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

## The gateware
Its loop lives with it, in `gateware/`; no hardware needed. Once: `sh gateware/scripts/fetch-tools.sh`.

- `python3 gateware/sim/run.py [-j N] [TEST ...]`: Verilator, both board tops, pins to packets; 2 to
  3 minutes for all on a busy machine, 4 jobs. **Run after any change to `rtl/`, `coef/` or the host
  parser.** Each test has its own directory in `gateware/build/sim/`.
- `python3 gateware/scripts/build.py [--board array|i5] [--mics N ...] [--seeds N ...]`: resources
  and maximum clock per seed, 4 jobs, a few minutes. One seed proves little: clocks spread by 10-15 %
  over seeds.
- Timing failures: `critical_paths` in `gateware/build/<board>-<mics>-25k/seed<N>.json`.
- Receiver over loopback: `wcam play FILE --wait --dest 127.0.0.1:1` in the background, then
  `python3 gateware/host/whisper_rx.py --fpga 127.0.0.1`. Port 5000 must be free.
- Results and what is untested: `docs/fpga-fit.md`.

## calibration/
`/usr/bin/python3 -B agent-loop/calibration/selfcal.py` (numpy, 35 s, 3 threads). Self-calibration of
the 208 array from a broadband source at roughly known places: phase error against places, echoes,
signal-to-noise, resonance spread, temperature, exchanged channels. Imports `array/sim.py`. Behind
"Array calibration" in `docs/test-plan.md`. A new case: a keyword of `World`, a `row()` in `main()`.

## host/
The host software's checks live with it, in `host/` (build and use: `host/README.md`).

- `python3 host/test.py [case...] [--fp16] [--device llvmpipe]`: maps of simulated scenes against
  `array/sim.py`, scenes with sources at several distances, and the swapped-channel self-check;
  40-80 s by the load, so under a time limit give it some cases at a time. **Run after any change to
  the engine or shaders.** A new case: an entry in `CASES`, `FOCUS` or `SWAPS`.
- `python3 host/bench.py`: time per map by kernel and build, with the GPU clock. On a shared GPU
  trust the fastest map, not the median.
- `wcam play FILE --wait` with `wcam live --port 0 --fpga 127.0.0.1`: the stream over loopback,
  reporting lost packets.
