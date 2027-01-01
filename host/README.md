<!-- SPDX-License-Identifier: MIT -->
# wcam: the camera's host software

Receives the array's stream (or a simulation of it), makes maps of where sound comes from with Vulkan
compute, shows them over a camera picture, and makes the sound of one direction audible. MIT licence. No code taken from other projects.

C++17, because the receive and DSP paths carry 100 MB/s on a small CPU, and GLSL compute, because
Vulkan is what the target's open driver offers. The engine is a library behind one header, so the
viewer can be replaced (an Android app, say) without touching it; scenes are made in Python, next to
the reference simulator they are checked against.

![viewer](viewer.png)

## Build and run

Needs g++ 13, CMake, Vulkan headers and loader, `glslangValidator`, SDL2 (viewer), Python with numpy. For the small board
at USB libusb 1.0 with its headers; without it everything else is built.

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

Sound, history and recording, headless:

```
build/wcam listen scene.wcr --dir -5 -24 --band 55 70 --out s.wav      # one direction, as a WAV
build/wcam live --history 10 --record 2 --before 5 --at 8 --save r.wcr --seconds 12   # pre-trigger
build/wcam live --history 10 --freeze 5 --again 20 30 --out /tmp/m     # freeze, another band
```

With the hardware: host at `192.168.77.1/24`, `--fpga 192.168.77.2`. `wcam` alone lists all options.

**The small board at USB**, its socket "Data" (never tried with a real one):

```
sudo cp udev/60-whisper-cam.rules /etc/udev/rules.d/ && sudo udevadm control --reload   # once; then plug it in
build/wcam usb                                              # who it is, cable test, what it says of itself
build/wcam live --usb --mics 32                             # as with the network; also view, record, listen
```

| Check | Command |
|---|---|
| maps against the reference simulator, source lists, self-check, sound | `python3 test.py` (some minutes; give it cases by name; `-j 8` on a machine with many cores) |
| saving, freeze, pre-trigger, latency, host times, over loopback | `python3 test.py save freeze pretrigger latency time` (80 s) |
| the board at USB, pretended by `fakeusb.cpp`: loss, plug pulled and put in again, what is said if it is absent | `cmake --build build --target fakeusb && python3 test.py usb` |
| the same on the CPU driver, some cases | `python3 test.py --device llvmpipe one weak` |
| time per map | `python3 bench.py` |
| distances: spread, bias, what is claimed | `python3 ranges.py` (some minutes) |
| own noise: leave out, or take away? | `python3 own.py` (a minute, needs no build) |

## Structure

```
src/engine/   library wcam_engine: no window system, no SDL
  engine.h    the whole interface          engine.cpp   capture, playback, focus sweep, freeze
  history.h   ring of the past, recording  timebase.h   host time of the array's clock
  listen.cpp  one beam as sound
  sources.cpp which peaks are sources, and their levels; which lines are the camera's own
  beam.cpp    grids, blocks, GPU passes, self-check    dsp.cpp   FFT, eigen-decomposition
  array.cpp   positions, calibration       vk.cpp       Vulkan compute
  platform_linux.cpp   sockets and thread priority: all that is Linux
  packet.h    the gateware's packet
  usb.cpp     the small board at USB, by libusb
src/app/      clients: main.cpp (headless commands, sender), view.cpp, lens.h, camera.cpp (V4L2)
shaders/      direct | blocks + combine, then resample
sim.py        scenes -> recordings        test.py, bench.py, echoes.py, ranges.py, own.py
```

### Engine interface

`Engine(Config)` opens the source and its own Vulkan device; `start()`, `stop()`;
`next(Result&, timeout)` copies out the newest result; `configure(Settings)` changes band, focus,
self-check, left out slices, learning and history length while running; `status()`; `record(seconds, before)` and `save(path)`;
`freeze(ago)` and `unfreeze()`; `listen(Listen)`, `audio()`, `heard()`. `engine.h` says what each
does. A `Result` holds the list of
sources (each with `echo_of` and `extra`: see "Echoes"), both maps on a grid of direction cosines, the noise threshold, the spectrum, the self-check,
costs, and the array time and host time of its window. Errors in the constructor throw; later ones
appear in `status().error`.

### Method

As in `docs/research/array-simulation.md`, "wide-band": per 40 ms map and per 469 Hz bin (FFT 512 at 240 kS/s, Hann, 20
snapshots spread over the window), the CPU rotates the snapshots by the eigenvectors of their Gram
matrix. The GPU forms one set of beams from them: the plain sum of powers is the level map (diagonal
removed), the sum weighted by lambda^(1/4) and raised to the 4th the functional ("sharpened") map.
Bins of one sixth of an octave share a direction grid matched to their frequency; results are
interpolated to the grid of 100 kHz and added over the selected band. Two-stage (default): 16 compact
blocks on every third direction, combined with the phase of their centres. `--direct` sums every
microphone at every direction; `--exact` also uses the finest grid for every bin.

### Focus, and not missing sources

The sharpened map raises the coherence of a direction to the exponent nu, so it loses nu times what
the level map loses to a wrong focus or to phase errors. With nu = 16 and far focus, a 70 kHz tone
1.5 m away vanished from it.

Level map, far focus, dB lost (computed, 208 microphones, 20 deg off axis):

| Source at, m | 0.3 | 0.5 | 1 | 1.5 | 2 | 5 |
|---|---|---|---|---|---|---|
| 20 kHz | 2.7 | 1.0 | 0.2 | 0.1 | 0.1 | 0 |
| 40 kHz | 10 | 4.1 | 1.0 | 0.4 | 0.2 | 0 |
| 70 kHz | 13 | 11 | 3.1 | 1.3 | 0.7 | 0.1 |
| 100 kHz | 17 | 13 | 6.8 | 2.8 | 1.5 | 0.2 |

Phase error per microphone costs the sharpened map, at 0.1 / 0.2 / 0.3 rad rms: 0.7 / 2.8 / 6.2 dB
with nu = 16, 0.2 / 0.7 / 1.6 dB with nu = 4.

What nu buys, simulated, 208 microphones:

| nu | 1 | 2 | 4 | 8 | 16 |
|---|---|---|---|---|---|
| Highest ghost beside one strong source, dB | -19 | -38 | -71 | -108 | -165 |
| Dip between two equal sources 4 deg apart at 40 kHz, dB | 0.2 | 0.5 | 0.9 | 1.4 | 2.0 |

So **nu = 4**: ghosts far below any range shown, a quarter of the losses, somewhat less separation
of close pairs (`--nu` sets it).

A smaller exponent does not help a source 0.3 m away, which even the level map loses. So **focus is
automatic** by default: each map is made at the next of 3, 1, 0.6, 0.43 and 0.33 m, and every
direction of the result comes from the one of the last five maps whose sharpened map is strongest
there. The worst loss from 0.33 m to infinity is 0.7 dB at 100 kHz (level map). No extra GPU time;
the price is that each distance is looked at 5 times a second and a change takes up to 200 ms to
show in full. A burst much shorter than 200 ms is seen at one distance only.

### Sources and their levels

The markers, the list and `Result.sources`. Levels will become leak rates, and silence must list
nothing, so a peak of a map is only a candidate:

0. **Outside the map** ("Out of view"): sources there are found first, and join the candidates.
1. **Candidates**: up to 16 peaks of the sharpened map, which has no sidelobes, within 35 dB of its
   maximum.
2. **Distance** of each: where its beam is strongest ("Distance"), loudest candidate first, with the
   louder ones projected out (their sidelobes are stronger than a weak source, more so out of focus).
3. **Level**: per bin, what each candidate's beam reads is the sum of all candidates' powers times
   their patterns there; solving that removes the others' sidelobes. With the diagonal removed those
   are negative as often as positive: without this a source 25 dB under another read 5 dB low.
4. **Test**: the level, less the level map's median (what diffuse sound adds everywhere), must exceed
   that median again plus 9 standard deviations of what noise alone puts into the map. The noise per
   bin is the median eigenvalue, which loud sources do not raise.

Measured, simulated, 208 microphones, full band, auto focus:

| | |
|---|---|
| False alarms: microphone noise, diffuse sound; full band and 3-8 kHz; noise in 30-31 kHz | none in 400 maps of each |
| The same, diffuse sound in 30-31 kHz | 17 in 2000 maps |
| Largest noise candidate, of the 9 standard deviations needed | 5.3 (microphone noise), 9.6 (diffuse, 30-31 kHz, no floor) |
| Weakest source listed, over -60 dBFS microphone noise | -89 dBFS (noise 30-50 kHz or a 40 kHz tone); -91 mostly not |
| Weakest source listed, in -55 dBFS diffuse sound | -76 dBFS |
| A source 25 dB under another, levels | within 1.1 dB at 6 deg and more apart, 0.4 m to far, with 0.2 rad phase errors |
| The same, closer | not listed at 4.5 deg (30-50 kHz) |

5. **Reflections** among the listed are marked: see "Echoes".

A source more than 35 dB below the strongest in the sharpened map is not listed. A narrow source is
found about 10 dB deeper if only its band is selected (computed).

Levels are band power at the array's centre in dB re int16 full scale squared (a full-scale sine is
-3 dB). Read levels off the level map only.

**Self-check** (`--check`, a button in the viewer): in every bin above 10 kHz with one dominant
source, each microphone's phase is compared with that of a source at the bin's peak, at whichever
distance fits best. Swapped,
inverted or misplaced channels stand out. A source straight ahead cannot show a swap.

### Conventions

- **Directions are as the camera sees them**: +x right, +y up. `array-208.csv` is the view from in
  front of the array, so its x is mirrored.
- **Channels**: from `docs/array-208.csv`, made by `gateware/scripts/wiring.py`; the small board's (`--mics 32`,
  in `sim.py` too) from `docs/array-32.csv`. The columns go by the file's header. Channel = 2 x (rank
  of `line` among the fitted lines), + 1 for the microphone with SELECT low.
- Odd channels are sampled half a PDM period (104 ns) later; the engine corrects that.
- Channels the array reports bad are left out (the gateware flags both of a pair).

## Distance

A distance shows in how curved the wavefront is, so what is found is 1/distance. The beam's power is
taken at the five focus distances and far, on every third bin of the current window;
the top of a parabola in 1/distance through the logarithms of the strongest and its two neighbours is
`Peak.focus`, and the levels are fitted there. Evaluating the beam at more distances gains nothing:
simulated, 8-99 kHz, narrow and wide, the parabola's bias and rms equal those of the continuous maximum.

`Peak.doubt` says how well it is known: 1/distance ± doubt, about 95 %. It is twice the rms of
- what phase errors of the microphones can pose as curvature (0.2 rad assumed; a fixed pattern, so no
  averaging over time helps): for one strong source about 2.3 / f, in 1/m with f in kHz,
- what noise adds, from the fitted level and the noise in each bin,

both using the frequencies the source is heard in and the array's extent as seen from its direction.
With the focus set by hand no distance is looked for. So, for a strong source, 208 microphones:

| Source at, kHz | 10 | 20 | 40 | 70 | 100 |
|---|---|---|---|---|---|
| Distance known to a third (the app shows `~`) up to, m | 1.4 | 3 | 6 | 10 | 14 |
| Farthest it can be said to be beyond (`>`), m | 4 | 8 | 17 | 30 | 43 |

In noise (simulated, 2 m, -60 dBFS microphone noise, median doubt in 1/m):

| Level, dBFS | -35 | -65 | -75 | -80 | -85 | -88 |
|---|---|---|---|---|---|---|
| 8-12 kHz | 0.23 | 0.23 | 0.37 | 0.89 | 2.7 | 5.4 |
| 30-50 kHz | 0.056 | 0.057 | 0.065 | 0.090 | 0.19 | 0.33 |
| 80-99 kHz | 0.026 | 0.026 | 0.029 | 0.036 | 0.057 | 0.087 |

`ranges.py`, 0.2 rad rms phase errors the engine does not know, median of 11 maps, m:

| Source \ true distance | 0.4 | 0.7 | 1 | 1.5 | 2 | 3 | 5 | 10 |
|---|---|---|---|---|---|---|---|---|
| noise 20-60 kHz | 0.41 | 0.69 | 0.99 | 1.58 | 2.06 | 2.94 | 5.8 | 12.5 |
| the same, 40 deg off axis | 0.41 | 0.69 | 1.00 | 1.60 | 2.11 | 2.84 | 5.7 | 14.4 |
| noise 8-12 kHz | 0.44 | 0.67 | 0.97 | 1.93 | 2.31 | 2.76 | 12.2 | 64 |
| noise 80-99 kHz | 0.40 | 0.70 | 1.00 | 1.54 | 2.03 | 3.0 | 5.4 | 10.3 |
| tone 40.8 kHz | 0.40 | 0.69 | 1.00 | 1.37 | 1.95 | 3.2 | 4.3 | 12.5 |
| 20-60 kHz at -75 dBFS | 0.41 | 0.69 | 1.00 | 1.58 | 2.08 | 2.90 | 5.6 | 12.6 |
| 30-50 kHz at -85 dBFS | 0.41 | 0.68 | 0.98 | 1.55 | 2.04 | 2.37 | 5.4 | 16.6 |
| beside another, 8 deg | 0.40 | 0.69 | 1.04 | 1.46 | 2.08 | 3.1 | 4.5 | 9.8 |

- Rms error of 1/distance for a strong source: under 0.01 /m with true phases; with 0.2 rad errors
  0.01 (80-99 kHz) to 0.12 /m (8-12 kHz). The truth is within the doubt in
  about 9 of 10 cases and more, also 40 degrees off axis, for a tone and with a second source 8 degrees
  away.
- A steady source's distance is steady: no smoothing over time. A faint one's moves within its doubt,
  and the app may then change between `~` and `>` when it is near the limit between them.
- Cost: part of the source list's. With 1 or 2 sources it takes about 1 ms more than the times in
  "Out of view", "Cost" (one thread, loaded 5900HX).
- **Wrong with a small doubt**, where paths or sources cannot be told apart (simulated): a 40 kHz tone
  1.5 m away, a wall 5 cm beside it, is put at 9 m; 3 m away with the wall at 30 cm, at 4.5 m. Noise in
  the same places is within 0.02 /m. Over 70 random scenes with a wall 3 cm to 1 m beside the source,
  5 of the 60 distances the app would show were off by more than 1.5 times, tones no more often than
  noise. Two noise sources 1-3 degrees apart, the farther one 3 dB
  weaker and 5 m away, are listed as one: at 1.7-1.9 m if the nearer is 1.5 m away, at 3.2-3.4 m if 3 m.
- Phase errors that grow with frequency were not simulated. A speed of sound other than
  343 m/s scales 1/distance by the same few per cent. In a band whose number of bins divides by
  three the search does not reach a tone on its last bin: its distance can then be anything.

## Echoes

Hard surfaces add delayed copies of a source. Simulated as mirror images (`sim.py --surface`:
specular, 1 dB per reflection, air absorption; no diffraction, scattering or occlusion), all engine
defaults. `echoes.py` makes the scenes: source 1, 3 and 10 m away, a surface 0.05, 0.3 or 2 m behind
or beside it, a floor under source and array, a 20 cm plate, a corridor (two walls, floor, two
reflections in a row), each also with a second source 15 dB under. Noise 25-60 kHz unless said,
208 microphones; level errors are against the direct sound.

**What a user sees**, broadband:

| Scene | Source: moved / level | Also listed |
|---|---|---|
| Image within about 2 deg (surface 5 cm; from 3 m, also 30 cm) | 0.1-0.9 deg / +1.0 to +2.6 dB | nothing: one marker, with the sum of the two powers |
| Image 3-4 deg away | 0.1-1.5 deg / -0.8 to +0.5 dB | usually nothing |
| Image 4 deg or more away | 0.1 deg or less / 0.1 dB | the reflection, at its image (0.3 deg) and level (0.1 dB), marked, also out of view; or nothing, if it is over about 20 dB down, or 6 dB down at 4 deg |
| Corridor, source at 1 / 3 / 10 m | 0 / 0 / 0.4 deg; 0 / 0 / +0.5 dB | in view 0 / 5 / 2 reflections, out of view 4 / 2 / 0; all marked |
| Second source, 15 dB under | 0.03 deg / 0.7 dB; up to +1.8 dB where it merges with its own image | never lost. Corridor at 10 m: 1 deg, -2.3 dB |

No broadband reflection appeared more than 1.6 deg from its image, so what is listed is physically there. Its level is what arrives at the
camera: when two paths cannot be resolved, move the camera.

**A tone** (40 kHz, surfaces at quarter-wave steps) stays coherent with its copies:

- The source is off by up to 2 deg and reads -1.7 to +3.2 dB: that is the interference at the camera.
  It changes with 2 mm of movement.
- The sharpened map raises coherent amplitudes to nu = 4, so a reflection more than about 9 dB under
  is dropped. So is **a second source at the same frequency** 15 dB under, with no surface at all.
- **Ghosts**: 2 in 17 scenes, 10-16 dB under the tone, 4-5 deg or more from anything real; 19 with 128
  microphones. `--nu 8` removes them (and some reflections), at more loss from phase errors ("Focus"):
  the default stays. Averaging over frequency has nothing to work on, and this layout has no
  translated sub-arrays to smooth over.
- Nothing is marked.

128 microphones give the same picture for broadband sound.

**The mark** (`Peak::echo_of`, `extra`; grey in the viewer, "possible reflection" from `maps`): for
each pair of listed sources, their delay-and-sum signals over the 40 ms window (every other
microphone pair, mapped band) are correlated. A is a delayed copy of B if the peak is at least 0.45
of the beams' energies, no other lag reaches 0.6 of it, the delay is longer than the array's
sidelobes can make (radius x difference in direction / c), and the correlation is more than the
weaker beam's share of the stronger source, by their pattern, explains. Of several originals, the
earliest.

- Marked: 24 of 26 reflections of a single source (208 and 128 microphones). Missed are weak ones, over about
  18 dB under the loudest.
- False marks: no real source in any scene above; `test.py` checks that unrelated sources get none.
- Needs bandwidth: works with 4 kHz of noise, not with 1 kHz or a tone. Path differences up to about
  9 m. A source that repeats itself exactly, as machinery can, is not marked either.
- "Delayed copy" is all it knows. If only reflections are in view, the first of them looks like a source.
- CPU: about 3 ms with 2 sources listed, 15 ms with 7, nothing with 1 (one thread, Ryzen 9 5900HX
  under load); it grows with the square of the number. Part of the list's cost in "Out of view".

**Not solved**: unresolved paths (level up to 3 dB high in noise, either way for a tone); tone ghosts;
coherent sources in general ("Two tones"). Real surfaces also scatter and diffract, which is not
simulated.

## Sound of one direction

`listen()`: 48 kHz mono, the band `band_lo..band_hi` of the beam in that direction, heard at
`f - carrier` (automatic: `band_lo - 300 Hz` above 20 kHz, else nothing taken off). A shift, as in
commercial leak detectors, not time expansion: expanded sound falls behind without end, or has to
skip. The output band is at most 22 kHz wide.

- Delay-and-sum at 240 kS/s: per microphone a 16-tap filter that holds its fractional delay (within
  0.6 % up to 100 kHz), the inverse of its calibration and, on odd channels, the half PDM period.
  Far field or a distance. Bad microphones are left out.
- Then a complex band-pass (481 taps, edges about 2 kHz wide) at every 5th sample, carrier taken off.
- Any change (direction, distance, band, bad microphones) is crossfaded over one 5 ms block.
- Automatic gain: -20 dBFS rms for the loudest 5 ms of the last 2 s, so pauses and pulses do not
  move it; down at once, up at 10 dB/s; at most 80 dB. Or a fixed gain.
- `heard().spectrum`: the beam's full spectrum (before the band), in the bins of `Result.spectrum`.

Measured by `test.py` (simulated): a tone 23.5 dB over one microphone with 208 (10 log N: 23.2) and
21.2 dB with 128 (21.1), level within 0.05 dB from 5 to 95 kHz; a source 20 deg away 34 dB down (tone
40 kHz) and 36 dB (noise 36-44 kHz); no step at a change larger than the tone's own; automatic gain
within 0.7 dB over ten bursts. Capture to client over loopback 10 ms (worst 13; 64 microphones, so
that the simulated sender keeps up): 5 ms block, 4 ms wait for late packets, 1.3 ms filters. Packets
later than 4 ms leave holes in the sound. The audio device's buffer comes on top.

CPU, one thread of a 5900HX at load 13-20 (so sharing its core): **15 % of a core with 208
microphones, 11 % with 128**. A narrower band saves nothing; half the microphones would save some 5
points and cost 3 dB: not done. On a Cortex-A78, **guessed** (not measured): 2-3 times that.

## History, freeze, recording

`Settings.history` seconds of packets are kept, as received, in 4 MB chunks that the recording shares:
pre-trigger and freeze copy nothing, and `save()` writes without the lock that reception needs.

- Off by default. 208 microphones: 100 MB/s, **10 s = 1.0 GB** (measured); 128: 61 MB/s, 0.6 GB
  (computed). On the device (8 GB), 10 s with 128 microphones is reasonable. Kept raw, so that it
  can be saved, mapped and listened to like any recording.
- `freeze()` stops the history where it is; maps are then of a 40 ms window in it, with any band and
  focus (automatic focus: all five distances on that window). Such a map equals, bit for bit, `maps`
  on the saved packets. `listen()` stays live. After `unfreeze()` the history starts anew.
- A recording is cut in the order of arrival, which over 16 sockets is up to 150 packets (2 ms) from
  the order of sending: its ends are ragged. `.wcr` files hold packets in that order.

## Host time

`Result.host_time` (and that of `audio()`) is on `CLOCK_MONOTONIC`, as V4L2 stamps camera frames. Each
packet bounds the offset to the array's clock from above (delays only add); the smallest of each
quarter second over 12 s, and the line under them, give offset and drift. It is the time of the
sound at the microphones: the gateware's decimation filters stamp a sample 54.15 us late (53.85 us
of group delay, 28 ticks of pipeline), which `timebase.h` takes off, for live streams and replayed
recordings alike. Recordings keep the array's stamps; `Result.time` is such a stamp. A constant for
240 kS/s from 4.8 MHz PDM.

Over loopback, sender's clock 100 ppm fast, 64 microphones: **+80 us, rms about it under 10 us**; with
0-5 ms of random delay on each packet, **+107 us, rms under 35 us, worst 0.2 ms** after 4 s. The bias
is the least delay from capture to engine, here the sender's 200 us tick and loopback. The real link
adds its own, and the gateware's filters delay the signal by a fixed time that nothing subtracts yet.

## Out of view

The map spans +-47 x +-38 deg. A machine beside the user is louder than the leak in front, and its
sidelobes are all the map then has of it: without the following, one source at 60 deg filled the list
with eight false ones 25 dB under it.

- Every 5th map (`WIDE_EVERY`) the beams of the whole front half space are formed too, on a grid half
  as fine, focused at 1 m. Peaks outside the map within 35 dB of the strongest are walked to where the
  beam is strongest (direction and distance); at most 4.
- Each map, they take part in the list like the others: in the projections, in the joint level fit
  and, by their level, in the 35 dB range. Listed with `outside` set, after those in view, taking none
  of their 8 places. A new one takes up to 200 ms to be found; until then false peaks can show.
- A planar array cannot tell front from back: a source behind appears at the mirrored direction.
  What the case would do to it (diffraction) is **not modelled**, nor any directivity of the
  microphones: real levels off axis will be lower.

| Scene (noise 25-60 kHz, loud source at 3 m) | Listed |
|---|---|
| 60 deg alone | it, out of view; nothing else |
| 60 deg, and one in view 15 / 20 / 25 dB under it | both: in view within 0.6 dB and 0.1 deg |
| 48 to 90 deg, elevation 45 to 80 deg, 0.5 m, a 40 kHz tone, 5-15 or 70-95 kHz | direction within 0.6 deg, level within 0.5 dB |
| two outside (60 and -60 deg) and a weak one in view | all three |
| 4 deg in view, and one outside 20 dB weaker | both |

**The sharpened map** holds nothing of a source well outside (at 55 deg and more: under -33 dB of
its level at 55, under -55 dB from 60). Within a few degrees of the edge, or in the lowest bands, the
skirt of its main lobe reaches in (at 50 deg: -10 dB). The level map also has its sidelobes, 15-24 dB
under. The viewer therefore takes the loudest source outside as the top of the colour scale, so that
these are not painted as sources, and shows it, as the CRY8124 does, by a marker at the edge of the
picture on its side ("OUT"), as it does any source off the screen.

**Cost.** GPU: the wide pass adds 1.4 ms to every 5th map (2.2 to 3.6 ms here): +12 % on average. CPU,
the whole source list, median / mean over maps, ms, before -> now, one thread on 4 physical cores
(CPUs 0-7) of a loaded 5900HX shared with other work, so good to some 10 %:

| Listed | Before | Now |
|---|---|---|
| 1 in view | 4.7 / 5.0 | 5.6 / 5.8 |
| 2 in view | 11 / 12 | 12 / 13 |
| 1 outside alone (before: 8 false ones) | 104 / 104 | 4.7 / 6.3 |
| 1 in view, 1 outside (before: 1) | 4.9 / 5.1 | 11 / 13 |
| corridor at 3 m (before: 7, now 10 with those outside) | 43 / 44 | 51 / 57 |

A sound below the noise costs the most, before and now (65-85 ms): 16 noise peaks each get a
distance search. Worth capping.

## The camera's own noise

Screen, packets and converters reach the microphones through their supply, alike in all, which looks like a source straight ahead; or
by air from behind. Their lines are left out of maps, sources, threshold and levels: every bin that a slice touches is silence after the
spectrum is taken. The spectrum shows them grey.

- **Where slices come from**: `--exclude LO HI` (kHz, any number of times); a file of lines `lo_hz,hi_hz` (`--slices FILE`, by itself
  `CAL.slices` beside the calibration `CAL`); in the viewer LEARN NOISE, or LEAVE OUT and a drag across the spectrum (a tap takes one
  back). The viewer writes the file.
- **Price**: a faint line takes 3 bins (1.4 kHz), one 25 dB over the noise 6, one 40 dB over it 10. Levels lack what was in them. The share of the
  band is told. Seven lines, the packets' harmonics and the screen's, 7 to 29 dB over the noise, took 16 %.
- **Not in the sound of one direction**: its filter's edges are 2 kHz wide, a notch would need a longer one.

**Learning** (`live` or `maps` with `--learn S`, or the viewer): in a quiet place, swinging the camera all the time by 30 degrees and more
to all sides. What turns with the camera is its own. Per bin the covariance is summed over the whole recording (its 12 strongest
eigenvectors are carried along). A line is proposed if

1. it stands out of the bins beside it, and is in most microphones;
2. 90 % of what stands out of the noise is one pattern over the microphones, whatever pattern it is;
3. that pattern is not a wave from some place in front, other than straight ahead. This holds also if the camera was kept still.

Share of one pattern, simulated, 208 microphones, 4 s:

| | 3 kHz | 5 kHz | 8 kHz | 12 kHz and up |
|---|---|---|---|---|
| Own line, 1.5 dB over the noise or more | | | | 0.98-1.00 |
| Far tone straight ahead, swung by 30 deg | 0.65 | 0.38 | 0.20 | 0.15-0.20 |
| The same, 15 deg | 0.88 | 0.72 | 0.48 | 0.16-0.28 |
| The same, held still | 1.00 | 1.00 | 1.00 | 1.00 |

- So a **tone straight ahead is learned away if the camera is held still**: nothing in the sound tells it from supply noise. The program
  can't see whether the camera was swung; it asks for it, and for a yes to the proposal.
- No false proposal: microphone noise (8 s), diffuse sound with a broadband source, 0.2 rad phase errors with tones at 0.5 to 3 m.
- Missed: lines under another sound, and with 32 microphones those about 1 dB over the noise. A sound on top of a line also hides its
  skirts, and a faint rest then shows: hence the quiet place.
- Own noise over a wide band is not a line; nothing here helps against it.
- While learning, 28 ms more CPU time per map (4 threads).

**Why not take it away instead** of leaving it out: `own.py`, 30-60 kHz, lines of -45 and -65 dBFS in 18 of 65 bins, threshold -94 dBFS.
"Drift" is what each microphone's coupling has changed since learning.

| | Loudest false source, no drift | 0.5 dB, 0.05 rad | 1 dB, 0.1 rad | Tone in the same bin |
|---|---|---|---|---|
| Nothing done | -45 | -45 | -45 | 3 dB wrong |
| **Left out** | -90 | -90 | -90 | lost |
| Part common to all taken away | -77 | -75 | -73 | right |
| Learned pattern taken away | -91 | -82 | -76 | right |
| Learned covariance subtracted | -69 | -59 | -54 | right |

Left out is the only one that does not depend on what nobody has measured, how steady the coupling is. The learned pattern is the next
step if the slices cost too much of the band, or a real tone falls into one: it is known already (`own_sum`), only the file would have
to hold it. A source straight ahead loses 1 to 2 dB to it, and 2 to 3 to the common part.

## Lenses

`--lens pinhole` (default) and `--lens fisheye` are ideal lenses, the fisheye equidistant, with `--hfov` degrees over the picture's width.
`--lens FILE` is a measured one. Its numbers are those of OpenCV (`calibrateCamera` without distortion, `fisheye::calibrate`); OpenCV itself
is not needed here:

```
model fisheye            # or pinhole, then without the line k
size 1280 960            # of the pictures it was measured with; others must have the same shape
focal 390.0 390.0
centre 645.0 470.0       # whole numbers are pixel centres, y down
k -0.02 0.003 -0.001 0.0001
```

Two views, switched by `w` or the button: **normal**, straightened, `--width` degrees across (94), and **wide**, the camera's whole picture as
it is. Map and marks go through the direction of each pixel in both. `test.py` paints dots at known directions through a formula of its
own: they come out within 0.6 pixels, marks within 0.9 (fisheye of 180 and 120 degrees, pinhole).

**Reach.** The usual map spans +-47 x +-38 degrees. That does for a fisheye of 120 degrees diagonal at 4:3 (+-48 x +-36), not for one at 16:9 or
beyond that. If the picture reaches more than 51 degrees to the side or 42 up, the viewer asks for the **map of everything in front**
(`Settings::whole`, `--whole`): 1.8 times the GPU time and 2.2 times the arithmetic. Sources "out of view" then are in the map. No false
alarm in 40 maps each of microphone noise and of diffuse sound.

**Sharpness to the sides.** In direction cosines the beam is as wide everywhere; in degrees it grows with 1 / cos, towards the side only.
Width at -3 dB, level map, 2 kHz of noise, simulated, 208 microphones:

| Degrees off axis | 0 | 45 | 60 | 70 |
|---|---|---|---|---|
| 20 kHz | 7.9 | 11 | 17 | reaches past 90 |
| 40 kHz | 4.1 | 5.7 | 8.1 | 12 |
| 80 kHz | 1.9 | 2.9 | 4.0 | 6.0 |

Up to 70 degrees sources were listed within 0.5 degrees and 0.3 dB of each other; at 80 within 2 at 40 kHz, and 10 off at 20 kHz. What the
microphones, the plate and the case lose at such angles is not in it. Beyond 90 degrees the picture has no map.

## Two tones

Sources at the same frequency are coherent: one eigenvector, and the sharpened map shows the weaker
at nu times its level difference. With the 35 dB range that ends at **35 / 4 = 9 dB**; simulated (40
kHz, 3 m, three random phases each):

| Second tone under the first, dB | 3 deg apart | 5 deg | 8 to 60 deg |
|---|---|---|---|
| 3 to 8 | never | 1 in 3 | always, level within 0.6 dB |
| 10 | never | 1 in 3 | never |
| 12 | never | never | never |

It follows from the method, not from the array. A wider range lets the tone ghosts in; finding it
would take another beam pass on what is left after removing the first tone. Not done.

## Formats

**Stream**: `../gateware/README.md`, "Stream packets". PCM only; raw PDM packets are rejected.

**Recording** (`.wcr`): the UDP payloads back to back, nothing else. Each starts with its 26-byte
header, which gives its length. Sequence numbers and times are as received, so losses are kept.

**Calibration**: CSV `channel,freq_hz,gain_db,phase_deg`, the microphone's measured response;
interpolated over frequency, held beyond the ends. The small board has two types of microphone, 11 dB apart
in level, and two sound holes: it needs such a file before all 32 make one map. Until one is measured,
`agent-loop/calibration/datasheet_cal.py` makes one from the data sheets' curves (phases from a model).

**Headless output**: `PREFIX_levels.npy`, `PREFIX_functional.npy` (ny x nx, linear power), and
`PREFIX.json` (band, span, sources, spectrum, self-check, timing).

## Receiving without loss

At 208 microphones: 80,000 packets and 807 Mbit/s of payload a second. A socket gets 208 KB of
kernel buffer by default (2 ms of stream), and on a busy machine the receiving thread is away longer
than that: 1-8 % loss. The receiver therefore opens 16 sockets on the port (`SO_REUSEPORT`) and
spreads the packets over them by sequence number with a three-instruction BPF program, which needs no
privilege. Measured on loopback at load 17-28: no loss in 10 runs, up to 915 Mbit/s. The array's own
cable and network card are untested; on the device also raise `net.core.rmem_max`.

## The small board at USB

`Usb` (`usb.h`) and the network are two `Receiver`s (`platform.h`); behind them all is the same, since a USB transfer is one
packet as by network ([gateware/README.md](../gateware/README.md), "USB device").

- 256 transfers of 1536 bytes lie with the system, 23 ms of the stream; the board's own ring holds 2.9 ms more, for the time in which
  the system does not ask. Packets lost in the board show as gaps in the numbers, as by network.
- Unplugged, the program waits and looks three times a second; plugged in again, the stream starts anew and `restarts` counts.
  The past in memory stays. The gap itself is not in the samples: time jumps there.
- While it streams, the board's network chip is off.
- It is found by the number 1209:0001, which is only for tests, and by the name "Whisper Cam".
- **For Android** (not begun): `usb.cpp` stays but for the search in `open()`. There the system opens the device after asking the user
  (`UsbManager`) and gives a file descriptor, which `libusb_wrap_sys_device` takes; no udev rule and no root. libusb (LGPL 2.1) goes in as a
  shared library. The engine needs Vulkan 1.2 and OpenMP, both there; `platform_linux.cpp` should need little. To write: the app, its
  camera and screen; to measure: whether the phone keeps 11,000 transfers a second while the GPU works, and its current.

## Measured

2026-12-24, RTX 3080 laptop GPU shared with other work and thermally throttled, Ryzen 9 5900HX at
load 17-28. GPU: fastest map of 20-40; "share" is of 2 x 6144 cores x clock, taken at the highest
clock seen in the run, so a lower bound. GMAC = complex MACs x 4, beams only, as in `docs/research/array-simulation.md`.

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
  9 ms). The source list adds 10-20 ms (2 threads, load 30-60): on an ARM CPU this needs watching.
- lavapipe (CPU driver), 208, full band, two-stage: 1.1 s per map. Same results.

**For the QCS6490** (peak 404 FP32 / 790 FP16 GMAC/s), *if* its GPU reached the same share of peak,
which nobody has measured: 208 microphones over the full band at 25 maps/s takes 40-60 % of it with
the two-stage kernel in FP16, and does not fit in FP32 or with the direct kernel. 20-50 kHz direct
takes about 15 % (FP16). Two-stage also moves about 6 GB/s of block beams through memory (computed),
a quarter of that chip's bandwidth; and the CPU side needs a measurement on its cores.

### Against the reference

`test.py`, 30-52 kHz sub-bands, against `agent-loop/array/sim.py` (exact steering, full matrices):

| Kernel | Level map | Peak position | Worst sidelobe | Sharpened map's peak value |
|---|---|---|---|---|
| exact | within 5e-6 of the peak (FP16: 1e-2) | same | same | within 2e-4 of the peak |
| direct, matched grid | peaks within 0.3 dB | within 0.3 deg | within 0.2 dB | within 0.2 dB |
| two-stage | -0.7 to +0.4 dB | within 0.3 deg | **0 to 2.5 dB higher** | 0.2 to 2.2 dB low |

The last figure depends on where the source sits between the coarse directions: the 0.4 dB of phase
error at a block's rim, times nu. Levels never come from the sharpened map.

## Not done

- The viewer does not use sound, history or freeze. Nothing has been played through a loudspeaker or
  heard by a person.
- Sound and maps are not steered for the gateware's filter delay; listening takes no account of level
  differences between microphones at short range.
- The receive thread's work on the history is not measured by itself.
- Nothing has run on hardware. The camera code has never seen a camera, and the viewer's touch input
  has not been exercised (its loop ran on SDL's dummy driver; pictures come from `--screenshot`).
- Raw PDM. Camera-to-array registration: the lens is known ("Lenses"), but the camera is taken to sit at the array's centre and to look
  straight ahead; parallax is ignored. A pinhole lens has no distortion. No real lens has been measured.
- Speed of sound is fixed at 343 m/s. Calibration files are applied but nothing measures them.
- Lost packets leave zeros in the window.
