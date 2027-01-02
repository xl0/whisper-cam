# agent-loop: tools for checking the work

## docs/
`python3 agent-loop/docs/check_links.py` (a second): links, headings, file names in backticks, and `docs/` paths in scripts and code that lead
nowhere. **Run after moving or renaming a file.** References inside KiCad files are listed but do not fail: change them in KiCad.
The figures of the documents: `python3 docs/figures/src/all.py [NAME] --png DIR`, then look at the PNG; `--board tile=tile.net` compares
the circuits with a board's netlist (`kc export netlist`).

## Simulations of circuits and of the sound port: `docs/simulations/`
Scripts and reports live together there, a folder each; its README says how to run them (`uv run --group docs python ...`). **Run again after
changing the parts or tracks concerned**: `converter_stability`, `converter_fails_short` and `audible_interference` (carrier's converters,
their capacitors, eFuses, frequencies), `supply_changeover` (USB against carrier on array and small board), `clock_lines` (reads the clock
nets from the boards), `voltage_drop` (`kp power`, then `collect.py`), `heat`, `sound_port` (refit to the small board's measurements).
`index.py --all` draws every picture anew, 40 s.

## array/
Simulator for planar microphone arrays, behind `docs/research/array-simulation.md`. Run from `agent-loop/array/`, with
`OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4`. The first three need numpy and matplotlib; the last three torch
and a GPU.

| File | Use |
|---|---|
| `sim.py` | the library: layouts, `profile()` (worst and mean sidelobe, beam width), `wave()`, beamformers |
| `check.py` | closed-form and time-domain checks, 25 s. **Run after any change to `sim.py`** |
| `study.py NAME...` | tables and plots of `docs/research/array-simulation.md`: `ref layouts count builds errors focus band noise methods` (a minute at most each) |
| `optimise.py N D_mm out.csv` | new layout: moves microphones to push the worst sidelobe down |
| `outline.py OUTDIR [--gpus 0,1,2]` | is a disc the best outline? The same count in disc, rounded square, square, with blocks kept free for electronics; each optimised (half a minute on three cards) |
| `subsets.py in.csv out.csv` | which positions to fit first (64, 96, 128), pairs and clock groups |
| `wideband.py mixed\|faint\|fp16` | cheaper wide-band maps against the dense one, 3-10 minutes |
| `mix.py [--search]` | the small board's two microphone types and two holes: beam and ghosts of each half and group; `--search` finds the best split (30 s) |
| `place.py [--check]` | the array board's parts fit round the mics: finds and writes `docs/array-208-placement.csv` (10 s, no packages), or checks it. Courtyards, holes, limits: constants on top |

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
- The channel table: `python3 gateware/scripts/wiring.py`, after any change to the positions (also
  after `array/subsets.py`, which drops its columns). `run.py channels` (10 s) fails if the table,
  the constraints, `host/sim.py` or `host/src/engine/array.cpp` disagree.
- Timing failures: `critical_paths` in `gateware/build/<board>-<mics>-25k/seed<N>.json`.
- Receiver over loopback: `wcam play FILE --wait --dest 127.0.0.1:1` in the background, then
  `python3 gateware/host/whisper_rx.py --fpga 127.0.0.1`. Port 5000 must be free.
- Results and what is untested: `gateware/FIT.md`.

## board/
`python3 agent-loop/board/look.py BOARD.kicad_pcb OUT [--tile 25] [--area X0,Y0,X1,Y1] [--sets all F B F+In2] [--names] [--net 'MDI*']`:
pictures of a board to look at: areas faint, tracks strong, layers over each other or alone, mm along the edges (3 s a
call, 20 s for a board in tiles; python3-cairo). **Look at every tile before calling a board finished**: dead ends, needless
necks and leftovers pass all rule checks. Zoom in on every chip, regulator and capacitor, then measure (`from look import Board`:
tracks, vias, zones, pads); whole tiles alone show little. A ground pad's way to its next via: `--zone 0.5 --net GND --sets F`.

`python3 agent-loop/board/pieces.py BOARD.kicad_pcb VM=3@U201 'Net-(C?06-Pad2)=3'` (net = amperes @ feeding part; a second or two a net): supply areas that a track has
cut, or that hang on thin copper or one via, and the parts behind them. **Run after routing, over every net above 1 A**; `!` on a part that draws little is no fault.

`python3 agent-loop/board/grounds.py BOARD.kicad_pcb [--over 1.5] [--refs 'C*']` (4 s): every ground pad's way along the copper to its next ground via,
longest first; pads on a piece of pour without any via too. **Run after routing**; also for another net, `--net 3V3`.

`art.py BOARD.kicad_pcb OUT.png --hue 'PDM*' --centre 150,100`: the copper as a show picture, on dark ground (`docs/img/*-copper.png`).

## calibration/
`/usr/bin/python3 -B agent-loop/calibration/selfcal.py` (numpy, 35 s, 3 threads). Self-calibration of
the 208 array from a broadband source at roughly known places: phase error against places, echoes,
signal-to-noise, resonance spread, temperature, exchanged channels. Imports `array/sim.py`. Behind
"Array calibration" in `docs/TEST_PLAN.md`. A new case: a keyword of `World`, a `row()` in `main()`.

`OPENBLAS_NUM_THREADS=1 uv run --group docs python agent-loop/calibration/datasheet_cal.py OUT.csv`: a first calibration file for the small
board's mixed microphones, from data sheets and the model of `docs/simulations/sound_port` (`wcam ... --mics 32 --cal OUT.csv`).

## host/
The host software's checks live with it, in `host/` (build and use: `host/README.md`).

- `python3 host/test.py [case...] [--fp16] [--device llvmpipe] [--wcam PATH]`: maps of simulated
  scenes against `array/sim.py`, scenes with sources at several distances, the swapped-channel
  self-check, and the sound of one direction (`tone gain reject change`); some minutes in all by the
  load, so under a time limit give it some cases at a time. **Run after any change to the engine or
  shaders.** A new case: an entry in `CASES`, `LISTS`, `SWAPS` or `ECHOES`.
- Its timed cases run one after another over loopback on a free port: `save freeze pretrigger
  latency time` (80 s). `latency` and `time` print how late the simulated sender was: on a loaded
  machine it may not keep up even with their 64 microphones, and then they say nothing.
- `wcam play --jitter MS`: each packet sent after its samples' time plus a random delay, and the
  host time of sample 0 printed: the truth for latency and time.
- `python3 host/echoes.py GROUP|NAME... [--weak] [--mics 128] [--nu X]`: scenes with reflecting
  surfaces; lists each source found as source, reflection or ghost. `--list` for the names; about 30 s
  per 30 scenes. Behind "Echoes" in `host/README.md`.
- `python3 host/own.py`: the camera's own noise left out, or taken away in three ways: false sources and levels of real ones.
- `python3 host/ranges.py [case...] [--wcam PATH]`: distances listed against the truth, spread, bias and
  what the app would show, by source distance, band and phase error; some minutes. Behind "Distance" in
  `host/README.md`.
- `python3 host/bench.py`: time per map by kernel and build, with the GPU clock. On a shared GPU
  trust the fastest map, not the median.
- `wcam play FILE --wait` with `wcam live --port 0 --fpga 127.0.0.1`: the stream over loopback,
  reporting lost packets.

## app/
The app's checks live with it, in `app/` (build and use: `app/README.md`).

- `ctest --test-dir BUILD`, or its two parts: `BUILD/ui_test` (keys and screen, no service, under
  1 s) and `python3 app/test_e2e.py BUILD [--keep DIR]` (scene with two leaks, `wcamd`, keys, files
  and screenshot; 30 s, Vulkan). **Run after any change to `app/` or the engine's interface.**
- `BUILD/wcamctl` drives a running `wcamd` by key names and writes the screen as SVG
  (`shot:FILE.svg`; view it, or `inkscape FILE.svg -o FILE.png`). `wcamctl mock PAGE FILE.svg` draws a
  page with no service.

## parts/
`python3 agent-loop/parts/shop_search.py "QUERY" ["QUERY" ...] [-n 10] [--sort orders] [--ship-to DE]`:
AliExpress search from the command line, a table of price (USD), orders, rating and link; standard
library only, answers kept a day in `.local/shop-cache/`. Its head says what the prices are worth.
On a bot check it stops: wait or use the browser, do not work round it.
Elsewhere (tried December 2026): LCSC's product JSON and `so.szlcsc.com/global.html?k=` (CNY, data in
`__NEXT_DATA__`) answer plain requests; Taobao, 1688, Alibaba, Made-in-China, Superbuy, CSSBuy and
Tindie do not. For 1688 and Alibaba listings, a web search limited to those domains gives some prices,
of unknown age.

## qt/
A Debian trixie tree with Qt 6.8 (QML), g++, cmake and Vulkan in `.local/qt/` (1.7 GB with the
packages), for the screen app without root or containers. Needs `apt`, `dpkg-deb`, `gpg`, `bwrap`.

- `agent-loop/qt/setup.sh`: installs the versions of `packages.lock` from deb.debian.org, signatures
  checked against Debian's archive key (fingerprint pinned in the script). `--lock` moves to the
  newest. Debian drops old versions from the mirror at point releases: keep `.local/qt/debs/`.
  No maintainer scripts run.
- `agent-loop/qt/run.sh [--net] [--x11] COMMAND...`: in the tree; repo read-only at `/repo`, `/build`
  (`.local/qt/build/`) writable, no network. Software rendering headless (llvmpipe, lavapipe).
  `--x11` binds this machine's X socket and cookie, for a window; only on request.
- `app/qt/test`: the screen, headless (`../app/README.md`). `app/qt/try.sh`: in a window. A window
  without a desktop: `Xvfb :97 -screen 0 1700x1140x24`, `DISPLAY=:97 app/qt/try.sh --bezel`,
  `import -window root shot.png`; keys can be sent with XTest (X keycode = evdev code + 8).
- `agent-loop/qt/hello/run.sh [--seconds N] [--shot /build/x.png] [--no-video] [--no-map]`: builds
  and runs the proof: a synthetic key, 1280x720 YUV420 frames of our own through a `QVideoSink` at
  30/s, a 320x200 float map over them, CPU time, screenshot. Copy its way of running headless:
  - Qt's `offscreen` platform draws with the software renderer, which shows **no video**. Use
    `eglfs` without a display (the variables in that script) and `QQuickRenderControl`; so the
    scene's root is an `Item`, not a `Window`.
  - llvmpipe, 2 threads, busy machine: 38-48 ms of CPU per frame, of which the thread that drives Qt
    about 1 ms; without the map 28-33, without video 13-16. This is software rasterising: it says
    little about the device's CPU and nothing about its GPU.
- Not in the tree: `qsb` (package `qt6-shader-baker`; own shaders, so the map is coloured on the
  CPU), SDL2 (build `host/` with `-DWCAM_VIEWER=OFF`), Python (`test.py`, `test_e2e.py`).
