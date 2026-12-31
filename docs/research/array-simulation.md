# Microphone array: how many, how big, where, and what it costs to use

> **A dated record.** Simulation of the microphone layout, 24 December 2026. **What became of it:** The layout, the
> build with 128 and the method of beamforming come from here, and they stand. It will be replaced step by step by the
> [notebooks on acoustics](../acoustics/README.md). `agent-loop/array/study.py` makes its tables and plots again.

Simulated 2026-12-24 with `agent-loop/array/` (far and near field, ideal omnidirectional microphones, free
air). Nothing here is measured. Checks against closed forms and an independent time-domain beamformer
pass (`check.py`). **(assumed)** marks what the result leans on.

## Conclusions

1. **Lay out one 208-position board, 132 mm across, with the positions in
   [`../array-208.csv`](../array-208.csv).** Spacing at least 6.05 mm, 20 mm clear in the middle for the
   camera. Same beam as the CRY8124 within 4 % (3.1 deg at 50 kHz, 1.5 deg at 100), but its strongest
   ghost of a tone is **-18.2 dB against -13.7**. For 20-50 kHz noise the gain is only 1 dB.
2. **Fit 128 of the 208 first; 96 is the least I would fit, 64 is a bring-up build.** 128 beats the
   full CRY8124 layout on tones (-14.6 dB) and is 2 dB behind on noise bands and on sensitivity.
   Fitting 64 keeps the beam (5 % wider) but ghosts of tones rise to -10.5 dB.
3. **A separate 64-microphone board of 73 mm is not worth making**: same sensitivity, same ghosts for
   noise, 1.6 times wider beam. It wins only on tones, by 2.6 dB.
4. **Compute: ship delay-and-sum plus functional beamforming from the same beams, all snapshots,
   matched grid, in two stages.** 67 GMAC/s for 2-100 kHz, 208 microphones, 25 maps/s, against 348
   done directly. It lost nothing measurable on faint leaks. Cutting to 4 eigenvectors costs about
   the same (70) and loses 2.6 dB on them.
5. **Calibrate phase per microphone to 0.2 rad rms or better** at the band's top (11 deg; 0.3 us at
   100 kHz). Gain of +-1 dB, 0.1 mm of position and one dead microphone in 50 are tolerable as they come.
6. **Focus must be adjustable**: far focus loses 5 dB at 0.5 m and 40 kHz, 8 dB at 1 m and 100 kHz.
   Beyond 3 m one far focus does for everything up to 100 kHz.

## One number to read the rest by

The pattern depends only on `f x (sin of steering - sin of source)`. So a tone f from a source at angle th
sees every sidelobe up to **F = f (1 + sin th)**, and one curve covers all frequencies and angles.
50 kHz at 45 deg is F = 85; 100 kHz at 45 deg is F = 171. "Worst sidelobe" below is the highest ghost
anywhere in the front half space, relative to the source; "mean" is the average over it.

![worst sidelobe](../img/array/sidelobes.png)

## 1. The reference layout

Source at 45 deg (beam width: on axis; at 45 deg it is 1.4 times wider, at 60 deg 2 times).

| kHz | Beam, deg | CRY8124 worst / mean, dB | Proposed worst / mean, dB |
|---|---|---|---|
| 2 | 81 | -23.7 / -27.9 (barely any map) | -26.1 / -31.0 |
| 5 | 30 | -17.2 / -22.4 | -21.1 / -26.4 |
| 10 | 14.9 | -17.2 / -26.2 | -21.1 / -28.9 |
| 20 | 7.4 | -17.2 / -28.8 | -18.5 / -28.1 |
| 30 | 5.0 | -13.8 / -25.2 | -18.2 / -25.7 |
| 40 | 3.7 | -13.7 / -24.2 | -18.2 / -24.3 |
| 50 | 3.0 | -13.7 / -23.9 | -18.2 / -23.9 |
| 60 | 2.5 | -13.7 / -23.8 | -18.2 / -23.8 |
| 80 | 1.9 | -12.7 / -23.5 | -13.8 / -23.5 |
| 100 | 1.5 | -12.6 / -23.4 | -13.8 / -23.5 |

- **No grating lobes** at any frequency or angle, though the spacing passes half a wavelength at 27 kHz.
  A regular grid of the same size has full-strength ghosts from F = 50 kHz. The irregular layout
  spreads that energy: the mean floor rises to 1/N (-23.2 dB) and stays there.
- Ghosts step up at F = 48 kHz: 48 kHz straight ahead, 28 kHz at 45 deg.
- **If the array is 125 mm and not 131** (its scale is known to 5 %): beam 5 % wider, the steps move
  up 5 % in frequency, levels unchanged. No conclusion changes.
- White-noise gain is 10 log N for every layout with equal weights: 23.2 dB at 208.

![maps](../img/array/maps.png)

## 2. Count and diameter

Each point is its own optimised layout (spacing 5 mm or more). Worst sidelobe up to F = 85 kHz, dB:

| Mics | 100 mm | 115 | 131 | 150 | 180 | 20-50 kHz noise, 131 mm | White-noise gain |
|---|---|---|---|---|---|---|---|
| 64 | -12.8 | -12.4 | -12.2 | -12.1 | -11.4 | -15.3 | 18.1 |
| 96 | -15.1 | -14.7 | -14.2 | -14.0 | -13.6 | -17.7 | 19.8 |
| 128 | -16.1 | -16.8 | -15.8 | -15.6 | -15.0 | -19.2 | 21.1 |
| 160 | -17.8 | -17.2 | -17.0 | -17.0 | -16.8 | -19.7 | 22.0 |
| 208 | -18.6 | -18.8 | -19.0 | -18.9 | -18.5 | -21.6 | 23.2 |
| 256 | -18.1 | -19.2 | -19.6 | -19.5 | -19.5 | -22.5 | 24.1 |
| Beam at 40 kHz, deg | 5.1 | 4.4 | 3.9 | 3.4 | 2.9 | | |

![count](../img/array/count.png)

- **Count buys ghosts, diameter buys beam, and they hardly interact.** Doubling the count gives 3-4 dB
  of ghosts and 3 dB of noise. No knee; from 208 to 256 is 0.6 dB, the first step not worth its cost.
- A larger disc costs almost no ghosts, so the case decides. 150 mm would sharpen the beam by 12 %.
- Spacing: 5 to 6 mm costs 0.3 dB, 7 mm 1.2 dB, 7.5 mm 1.8 dB. A camera hole of 40 mm instead of
  20 costs 1 dB. So there is room for a bigger lens or lights.

## 3. Layouts, 208 microphones, about 132 mm

| Layout | F = 34 | 85 | 109 | 171 kHz | Note |
|---|---|---|---|---|---|
| Hexagonal or square grid | -15 | **0** | 0 | 0 | control |
| Concentric rings | -17.0 | -10.3 | -10.3 | -10.3 | |
| Vogel spiral, golden angle | -16.3 | -12.1 | -12.1 | -12.1 | too regular: a ring of ghosts |
| Random, spacing 5.5 mm | -14.4 | -12.3 | -12.3 | -12.3 | |
| CRY8124 | -17.3 | -13.7 | -12.7 | -12.6 | |
| Vogel, best of 100 angles | -21.0 | -15.1 | -15.0 | -13.5 | beam 7 % wider |
| Log spiral, best of 1500 | -16.1 | -15.7 | -15.7 | -14.5 | needs a 20-35 mm hole to keep 5 mm |
| **Proposed**, positions optimised | -18.4 | -18.2 | -18.2 | -13.8 | |

Optimised positions cost nothing: the board is assembled by machine either way. I optimised to F = 109 kHz
(100 kHz straight ahead, 64 kHz at 45 deg) and only loosely beyond. Holding all of F = 171 evenly gives
-16.9 dB everywhere.

SonicCam-64 as a second reference (our fit to its placement file, within 1.1 mm): -8.5 dB at 40 kHz, the
same as its authors' own simulation. Its 48 mm hole and 13 mm spacing cost it 3 dB against our 64.

## 4. One board, partly fitted

Column `fit` in the CSV: fit every row with `fit` <= 64, 96 or 128. The builds are nested. `pair` is the
shared data line, `clock` the group of four.

| Build | Beam 10 / 40 / 100 kHz, deg | Worst at 45 deg: 10 / 20-60 / 80-100 kHz | Mean, 40 kHz | 20-50 kHz noise | Gain |
|---|---|---|---|---|---|
| 208 | 15.5 / 3.9 / 1.5 | -21.1 / -18.2 / -13.8 | -24.3 | -21.4 | 23.2 |
| **128 of 208** | 15.9 / 4.0 / 1.6 | -17.3 / -14.6 / -11.0 | -21.8 | -18.7 | 21.1 |
| 96 of 208 | 16.0 / 4.0 / 1.6 | -15.4 / -12.9 / -9.4 | -20.3 | -17.6 | 19.8 |
| 64 of 208 | 16.3 / 4.1 / 1.6 | -13.2 / -10.5 / -7.5 | -18.4 | -15.5 | 18.1 |
| 128, own layout | 15.3 / 3.8 / 1.5 | -15.8 / -15.8 / -11.4 | -21.7 | -18.8 | 21.1 |
| 64, own layout | 15.6 / 3.9 / 1.6 | -12.6 / -11.7 / -8.4 | -18.4 | -15.3 | 18.1 |
| 64 on 73 mm | 26.7 / 6.6 / 2.6 | -14.6 / -13.1 / -8.6 | -19.0 | -15.7 | 18.1 |

![builds](../img/array/builds.png)

- The expectation holds: same beam, mean floor 5-6 dB up at 64, no grating lobes. But at 80-100 kHz and
  45 deg a 64-build shows ghosts at -7.5 dB.
- **Nesting costs about 1 dB** against dedicated layouts, on tones only. This needed moving all 208
  positions with the builds in mind, which cost the full board 0.2 dB. Picking subsets of a finished
  layout instead costs 1.5-2 dB.
- **Whole pairs cost 0.2-0.7 dB** against free choice, whole clock groups 0.5-1.2 dB (tones; before the
  final weighting). I used pairs. A clock group may be half fitted: that only lightens its load.
- Pairs are up to 13 mm apart, clock groups up to 23 mm.

![positions](../img/array/fit.png)

## 5. Tolerances

Tone at 50 kHz, 45 deg, mean of 10 draws. A good layout has more to lose, but never falls below the
CRY8124's.

| Error | Proposed, worst sidelobe | CRY8124 | Level lost |
|---|---|---|---|
| none | -18.2 | -13.8 | 0 |
| gain +-1 dB / +-3 dB, uniform | -17.7 / -16.6 | -13.7 / -13.5 | 0 |
| phase 0.1 / 0.2 / 0.3 / 0.5 rad rms | -17.4 / -16.6 / -16.1 / -14.6 | -13.5 to -13.1 | 0.04 / 0.2 / 0.4 / 1.1 dB |
| dead 2 / 5 / 10 / 20 % | -17.1 / -16.3 / -15.4 / -14.4 | -13.5 to -12.5 | 0 |
| resonance spread 1 / 3 / 5 % rms, at 36 kHz, Q 7 **(assumed)** | -17.0 / -15.4 / -14.3 | -13.4 to -13.1 | 0.1 / 0.5 / 1.1 dB |

- Everything enters as phase. At 100 kHz 0.1 mm = 0.18 rad and 1 us = 0.63 rad; half that at 50 kHz.
  Board assembly (under 0.1 mm) and clock skew (ns) are no issue. **The microphones' own resonance is
  the largest error**, and nobody publishes its spread: measure it, then calibrate per microphone.
- A board bowed by 0.5 mm is 0.9 rad at the rim at 100 kHz, the same shape as a focus error. Stiffen
  the board, or let calibration absorb it.
- Air temperature: 10 C wrong moves a source at 45 deg by 1 deg. Fit a sensor.

## 6. Focus

Level lost on axis, dB:

| Focus | 40 kHz: source at 0.3 / 0.5 / 1 / 2 / 5 m | 100 kHz: 0.3 / 0.5 / 1 / 2 / 5 m |
|---|---|---|
| far | 15.8 / 4.7 / 1.1 / 0.3 / 0 | 16 / 12 / 7.8 / 1.7 / 0.3 |
| 2 m | 10.4 / 2.5 / 0.3 / 0 / 0.1 | 26 / 18 / 1.7 / 0 / 0.6 |
| 0.5 m | 1.9 / 0 / 1.1 / 2.5 / 3.7 | 16 / 0 / 7.7 / 18 / 14 |

- For 1 dB from 0.3 m to infinity: 1 focus step at 20 kHz, 2 at 40 kHz, 5 at 100 kHz, evenly spaced in
  1/distance. Direction stays within 0.8 deg as long as there is a clear peak.
- By the same token the array can measure distance only close up. That fits the CRY8124's automatic
  distance working below 3 m.

![focus](../img/array/focus.png)

## 7. Noise bands against tones

Worst sidelobe, source at 45 deg:

| Layout | 50 kHz tone | 45-50 kHz | 40-50 | 30-50 | 20-50 |
|---|---|---|---|---|---|
| Proposed 208 | -18.2 | -18.7 | -19.3 | -20.7 | -21.4 |
| CRY8124 | -13.8 | -16.3 | -17.7 | -19.3 | -20.5 |
| 128 of 208 | -14.6 | -15.7 | -16.5 | -17.4 | -18.7 |
| Vogel, golden angle | -12.1 | -14.5 | -16.7 | -18.3 | -20.7 |

Ghosts move with frequency, so a wide band blurs them towards the mean floor, and the choice of layout
almost stops mattering. The optimised positions pay off for tones and narrow filters (5 kHz or less).
**For leaks, map a wide band.**

![band](../img/array/band.png)

## 8. Faintest sound

Limit = noise density + 10 log B - 10 log N - 5 log(B T) + 7 dB. The 7 dB (5 standard deviations) puts the
source on top of the map 83 % of the time in simulation, 96 % at 8 dB. For B = 2 kHz, T = 0.1 s that is
**noise density (dB SPL/sqrt Hz) + 10.4 dB with 64 mics, + 7.4 with 128, + 5.3 with 208.**

| kHz | 20 | 35 | 50 | 80 | 100 |
|---|---|---|---|---|---|
| Noise density **(assumed**: SNR 66 dB(A), then the rise guessed in `microphones.md`) | -13 | -13 | -10 | 2 | 9 |
| Limit with 128 / 208, dB SPL at the camera | -5.5 / -7.6 | -5.5 / -7.6 | -2.5 / -4.6 | 9.5 / 7.4 | 17 / 14 |
| FLIR Si2-Pro, 124 mics, published | -7 | 4 | 10 | 36 | 51 |

- It agrees with FLIR at 20 kHz and is 10-35 dB more hopeful above. Take the upper band as **unknown until
  a microphone's noise is measured**; the formula stands, the density does not.
- Range grows slowly with count, because air absorbs 1.1 dB/m at 35 kHz: a source of 50 dB SPL at 1 m
  reaches 23 m with 64, 25 with 128, 27 with 208.

## 9. Compute worth paying for

**Method** (128 of 208, 20-50 kHz, two sources, 27 ms). Weaker source found reliably down to:

| | Perfect mics | Gain +-1 dB, phase 0.3 rad | Strong source reads |
|---|---|---|---|
| Delay and sum | -18 dB | -18 | right within 0.5 dB |
| Same, diagonal removed | -18 | -18 | same; removes the noise pedestal for one subtraction |
| Functional, exponent 16 | -24 | -24 | 1.7 low, 4.7 low with errors |
| CLEAN-SC, 12 steps | -24 | -24 | right within 0.7 dB |

Echoes, which are coherent copies of the source, are not in this study; both better methods assume there
are none. What the host's maps do with them is simulated in `host/README.md`, "Echoes": broadband
reflections are placed honestly, tones can grow ghosts 10-16 dB down.

**A live 2-100 kHz map.** 208 mics, 25 maps/s, 200 bins of 488 Hz with 20 snapshots, view 94 x 76 deg,
five random sources (leaks, discharges, tones) and noise. "Faint" is the extra level one source needs near
the noise limit, against the exact map (16 scenes per level: +-1 dB).

| Method | GMAC/s | Found at -12 / -18 / -24 dB, % | Level error rms, dB | Faint leak | Faint tone |
|---|---|---|---|---|---|
| Exact, finest grid everywhere | 911 | 100 / 87 / 27 | 0.6 | | |
| **Grid matched to frequency**, exact otherwise | 348 | 100 / 87 / 23 | 0.6 | 0 | 0 |
| Matched, 1.5 times coarser | 158 | 100 / 70 / 23 | 1.0 | | |
| Half the snapshots | 174 | 100 / 77 / 23 | 0.8 | 1.3 | 1.5 |
| A quarter | 87 | 100 / 80 / 20 | 1.2 | 3.1 | 4.2 |
| Every second bin | 173 | **83** / 83 / 37 | 25 | 2.3 | half are missed |
| 4 eigenvectors per bin | 70 | 100 / 83 / 13 | 0.6 | 2.6 | -1.3 (better) |
| Inner quarter of the array above 50 kHz | 67 | 73 / 33 / 0 | 0.7 | 5.1 | 4.9 |
| **Two-stage, 16 blocks, 3 x 3** | **67** | 100 / 77 / 23 | 0.7 | 0 | 0.7 |
| Two-stage, 5 x 5 | 42 | 100 / 53 / 7 | 1.1 | | |
| Functional, all snapshots | 348 | 100 / 100 / 90 | **20** | 5.9 | over 5 better |
| Functional, 4 eigenvectors | 70 | 100 / 100 / 53 | 23 | 6.6 | over 5 better |
| **Functional, two-stage** | **67** | 100 / 100 / 93 | 22 | 5.9 | over 5 better |

- **Two-stage**: sum 16 compact blocks of 13 microphones on every third direction, then combine the blocks at
  each direction with the phase of their centres. The error is a small phase at a block's rim: 0.4 dB of level.
- **Ship**: rotate each bin's 20 snapshots by the eigenvectors of their 20 x 20 Gram matrix, then form
  two-stage beams once. The plain sum of powers is the delay-and-sum map; the sum with exponent 1/16, then
  raised to 16, is the functional map. Same beams, two maps: **functional finds weak sources next to
  strong ones and any tone; delay-and-sum finds faint leaks and gives every level.** Never read a
  level off the functional map.
- **What it loses**: 0.4 dB of level, some sources near -18 dB in the plain map (the functional map has
  them), and overlap of the FFTs (v = 1). Interpolate the functional sum before raising it to 16.
- **FP16 is enough**: with weights, samples and running sums all in FP16, beam errors stay 52 dB below the
  peak. Whiten bins first, so that noisy bins above 60 kHz do not swamp the sum.
- **Where the work is**: 2-50 kHz costs 46 GMAC/s directly, 9 in two stages. The top octave is 7/8 of the
  total. Fitting 128 instead of 208 brings two-stage from 67 to 52, 64 to 40.

**Measured since** (`host/README.md`, a laptop GPU): the two-stage kernel reaches 15 % of peak in FP32
and 21 % in FP16. If the QCS6490 did as well, the full band would take 40-60 % of its GPU: the poor
kernel allowed for below, so a second focus distance does not fit.
Two-stage also puts the peaks of the functional map up to 7 dB low, so it does not rank sources.

**On the QCS6490** (peak 404 GMAC/s FP32, 790 FP16, half the published GFLOPS): two-stage is 8 % of FP16
peak, so a poor kernel (20 % of peak) still leaves half the GPU. The exact matched map (44 % of peak) does
not fit at the usual 20-40 %. So the bigger budget **does not make the exact full band affordable, but
it removes the reason to go low rank**: spend it on all snapshots, 50 % overlap or two focus distances.
Start with the exact matched map for 20-50 kHz (43 GMAC/s, 5 %), the simplest kernel, and keep it as the
reference for the two-stage one. On an RK3588 with the open driver (75 GMAC/s FP16 peak) only that band
in two stages is realistic.

## Where I was wrong

| Expected | Found |
|---|---|
| Optimised positions 1-2 dB better than a golden-angle spiral | 6 dB on tones, under 1 dB on 20-50 kHz noise |
| CRY8124 much like a golden-angle spiral | 1.6 dB better on tones |
| Log spirals worse once spacing is held | best of 1500 beats the CRY8124 by 2 dB, given a larger hole |
| Worst sidelobe 8-9 dB above the 1/N floor | 4-6 dB when optimised |
| Gain spread of +-3 dB costs under 0.3 dB | 1.6 dB on the optimised layout |
| Functional beamforming loses weak sources with mismatched microphones | it still finds them; its levels go wrong |
| 4 eigenvectors ruin faint leaks | 2.6 dB; and they help tones |
| Noise bands gain 4-6 dB | 3.2 dB (proposed), 6.7 (CRY8124) |

## Assumptions that matter most

- **Microphone noise and phase spread above 20 kHz.** They set the range and how much of the 4.5 dB
  survives. The first test board decides both.
- Omnidirectional microphones, a flush front, no reflections from the case. A port, mesh or baffle will
  change the level with angle, the same for all microphones to first order.
- Camera hole 16 mm, first microphones at 10 mm from the centre.
- Uncorrelated noise. Wind and handling noise are not.

Redo any table: `agent-loop/README.md`, section `array/`.
