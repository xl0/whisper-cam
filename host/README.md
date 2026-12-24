<!-- SPDX-License-Identifier: MIT -->
# wcam: the camera's host software

Receives the array's stream (or a simulation of it), makes maps of where sound comes from with Vulkan
compute, and shows them over a camera picture. MIT licence. No code taken from other projects.

C++17, because the receive and DSP paths carry 100 MB/s on a small CPU, and GLSL compute, because
Vulkan is what the target's open driver offers. The engine is a library behind one header, so the
viewer can be replaced (an Android app, say) without touching it; scenes are made in Python, next to
the reference simulator they are checked against.

![viewer](viewer.png)

## Build and run

Needs g++ 13, CMake, Vulkan headers and loader, `glslangValidator`, SDL2 (viewer), Python with numpy.

```
cmake -S . -B build -G Ninja && cmake --build build -j4     # -DWCAM_VIEWER=OFF: without SDL2
python3 sim.py scene.wcr --seconds 1 \
    --source noise,28,-12,inf,-30,30000,50000 --source tone,-5,-24,2,-40,62000
build/wcam view --file scene.wcr                            # viewer on a recording
build/wcam view --port 5000 --camera /dev/video0            # viewer on the stream
build/wcam maps scene.wcr --out /tmp/m                      # headless: /tmp/m_*.npy, /tmp/m.json
```

The stream over loopback, as the FPGA would send it, with the real start and stop packets:

```
build/wcam play scene.wcr --wait --seconds 5 &              # waits on port 5000
build/wcam live --port 0 --fpga 127.0.0.1 --seconds 9       # headless; reports losses and timing
```

With the hardware: host at `192.168.77.1/24`, `--fpga 192.168.77.2`. `wcam` alone lists all options.

| Check | Command |
|---|---|
| maps against the reference simulator, self-check | `python3 test.py` (30 s on a GPU) |
| the same on the CPU driver, some cases | `python3 test.py --device llvmpipe one weak` |
| time per map | `python3 bench.py` |

## Structure

```
src/engine/   library wcam_engine: no window system, no SDL
  engine.h    the whole interface          engine.cpp   capture, playback, ring, peaks
  beam.cpp    grids, blocks, GPU passes, self-check    dsp.cpp   FFT, eigen-decomposition
  array.cpp   positions, calibration       vk.cpp       Vulkan compute
  platform_linux.cpp   sockets and thread priority: all that is Linux
  packet.h    the gateware's packet
src/app/      clients: main.cpp (headless commands, sender), view.cpp, camera.cpp (V4L2)
shaders/      direct | blocks + combine, then resample
sim.py        scenes -> recordings        test.py, bench.py
```

### Engine interface

`Engine(Config)` opens the source and its own Vulkan device; `start()`, `stop()`;
`next(Result&, timeout)` copies out the newest result; `configure(Settings)` changes band, focus and
self-check while running; `status()`; `record(seconds)` and `save(path)`. `find_peaks(Result, ...)`
is a plain function. A `Result` holds both maps on a grid of direction cosines, the spectrum, the
self-check, costs, and the array time of its window. Errors in the constructor throw; later ones
appear in `status().error`.

### Method

As in `docs/array.md`, "wide-band": per 40 ms map and per 469 Hz bin (FFT 512 at 240 kS/s, Hann, 20
snapshots spread over the window), the CPU rotates the snapshots by the eigenvectors of their Gram
matrix. The GPU forms one set of beams from them: the plain sum of powers is the level map (diagonal
removed), the sum weighted by lambda^(1/16) and raised to the 16th the functional ("sharpened") map.
Bins of one sixth of an octave share a direction grid matched to their frequency; results are
interpolated to the grid of 100 kHz and added over the selected band. Two-stage (default): 16 compact
blocks on every third direction, combined with the phase of their centres. `--direct` sums every
microphone at every direction; `--exact` also uses the finest grid for every bin.

Levels are band power at the array's centre in dB re int16 full scale squared (a full-scale sine is
-3 dB). Read levels off the level map only.

**Self-check** (`--check`, a button in the viewer): in every bin above 10 kHz with one dominant
source, each microphone's phase is compared with that of a source at the bin's peak. Swapped,
inverted or misplaced channels stand out. A source straight ahead cannot show a swap.

### Conventions

- **Directions are as the camera sees them**: +x right, +y up. This takes `array-208.csv` to be the
  view from in front of the array, so its x is mirrored. Confirm against the board's drawing.
- **Channels**: the gateware leaves the pin assignment open. Here channel = 2 x (rank of the CSV's
  `pair` among the fitted pairs) + order of the row within the pair.
- Odd channels are sampled half a PDM period (104 ns) later; the engine corrects that.
- Channels the array reports bad are left out (the gateware flags both of a pair).

## Formats

**Stream**: `../gateware/README.md`, "Stream packets". PCM only; raw PDM packets are rejected.

**Recording** (`.wcr`): the UDP payloads back to back, nothing else. Each starts with its 26-byte
header, which gives its length. Sequence numbers and times are as received, so losses are kept.

**Calibration**: CSV `channel,freq_hz,gain_db,phase_deg`, the microphone's measured response;
interpolated over frequency, held beyond the ends.

**Headless output**: `PREFIX_levels.npy`, `PREFIX_functional.npy` (ny x nx, linear power), and
`PREFIX.json` (band, span, peaks of both maps, spectrum, self-check, timing).

## Receiving without loss

At 208 microphones: 80,000 packets and 807 Mbit/s of payload a second. A socket gets 208 KB of
kernel buffer by default (2 ms of stream), and on a busy machine the receiving thread is away longer
than that: 1-8 % loss. The receiver therefore opens 16 sockets on the port (`SO_REUSEPORT`) and
spreads the packets over them by sequence number with a three-instruction BPF program, which needs no
privilege. Measured on loopback at load 17-28: no loss in 10 runs, up to 915 Mbit/s. The array's own
cable and network card are untested; on the device also raise `net.core.rmem_max`.

## Measured

2026-12-24, RTX 3080 laptop GPU shared with other work and thermally throttled, Ryzen 9 5900HX at
load 17-28. GPU: fastest map of 20-40; "share" is of 2 x 6144 cores x clock, taken at the highest
clock seen in the run, so a lower bound. GMAC = complex MACs x 4, beams only, as in `docs/array.md`.

Full band, 2.3-99.8 kHz:

| Mics | Kernel | GMAC/s for 25 maps/s | GPU ms FP32 / FP16 | Clock, MHz | Share of peak FP32 / FP16 |
|---|---|---|---|---|---|
| 208 | direct | 363 | 7.4 / 6.5 | 1050-1110 | 32 / 36 % |
| 208 | two-stage | 70 | 2.8 / 2.2 | 1110 | 15 / 21 % |
| 64 | direct | 112 | 2.3 / 1.8 | 1110 | 33 / 44 % |
| 64 | two-stage | 41 | 2.5 / 2.0 | 1110 | 11 / 14 % |

- 208 microphones, 20-50 kHz: direct 0.9 / 0.7 ms (45 GMAC/s), two-stage 0.5 / 0.4 ms (9 GMAC/s).
- At 210 MHz, the throttled clock: 208 two-stage FP16 8.4 ms (28 %), direct FP16 13 ms (at least 54 %).
- Medians are 2-15 times the fastest: the other work on the GPU.
- CPU, FFT and eigen-decomposition, 4 threads: 12-35 ms of wall time per full-band map (20-50 kHz:
  9 ms).
- lavapipe (CPU driver), 208, full band, two-stage: 1.1 s per map. Same results.

**For the QCS6490** (peak 404 FP32 / 790 FP16 GMAC/s), *if* its GPU reached the same share of peak,
which nobody has measured: 208 microphones over the full band at 25 maps/s takes 40-60 % of it with
the two-stage kernel in FP16, and does not fit in FP32 or with the direct kernel. 20-50 kHz direct
takes about 15 % (FP16). Two-stage also moves about 6 GB/s of block beams through memory (computed),
a quarter of that chip's bandwidth; and the CPU side needs a measurement on its cores.

### Against the reference

`test.py`, 30-52 kHz sub-bands, against `agent-loop/array/sim.py` (exact steering, full matrices):

| Kernel | Level map | Peak position | Worst sidelobe | Functional map's peak value |
|---|---|---|---|---|
| exact | within 5e-6 of the peak (FP16: 1e-2) | same | same | within 0.1 dB (FP16: 0.5) |
| direct, matched grid | peaks within 0.3 dB | within 0.3 deg | within 0.2 dB | within 0.8 dB |
| two-stage | -0.7 to +0.4 dB | within 0.3 deg | **0 to 2.5 dB higher** | **0.3 to 7 dB low** |

The last figure depends on where the source sits between the coarse directions: the 0.4 dB of phase
error at a block's rim is raised to the 16th power. Positions hold, but the functional map's ranking of
sources of similar strength cannot be trusted with the two-stage kernel.

## Not done

- Nothing has run on hardware. The camera code has never seen a camera, and the viewer's touch input
  has not been exercised (its loop ran on SDL's dummy driver; pictures come from `--screenshot`).
- Raw PDM. Camera-to-array registration (field of view is `--hfov`, parallax ignored).
- Speed of sound is fixed at 343 m/s. Calibration files are applied but nothing measures them.
- Lost packets leave zeros in the window.
