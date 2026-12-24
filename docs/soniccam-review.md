# SonicCam-64: technical review

Written 2026-12-24 from https://github.com/jlcjak/sonic_camera at `ad686fb` (2026-12-21): README,
guide, KiCad board and netlist, BOM, Verilog, constraints, host and Android DSP, published images
and video. Nothing of theirs was run, no hardware was tested, and the prebuilt bitstream was not
compared with the source. No licence file: nothing is copied here.

Tags: **[C]** calculated here (own scripts), **[E]** estimate, **(inferred)** our reading.

## Verdict

A working, well laid out 64-channel capture board with honest array arithmetic. But **the gateware
as published swaps the two microphones of every data line**, so ultrasonic sources away from the
centre are smeared or put in the wrong place; PDM sampling has almost no timing margin and no
constraint; and no published measurement shows the array imaging above the audio band.

**Take**
1. The microphone front end on the board: ring footprint as in the datasheet, a capacitor 1.2 mm
   from every VDD pad, one buffered clock branch per 8 mics with 33 ohm, solid ground plane, all
   parts on one side, bare flat face towards the sound. 64 of 64 mics live (their report).
2. Bring-up hooks in the gateware: frame counter, overrun counter, synthetic test pattern,
   per-mic toggle mask, and the time-multiplexed CIC structure.
3. Cheap functional beamforming from a few eigenpairs of the low-rank cross-spectral matrix.

**Do not take**
1. The PDM capture: fixed sample point, false-path constraints, edge assignment never tested.
2. The decimator: third-order CIC alone, no FIR. 7.9 dB droop and 8.8 dB alias rejection at 40 kHz.
3. The verification standard: "low-frequency coherence" and an audio-band demo cannot see either
   a swapped pair or a broken ultrasonic response.

## The pair swap

| Step | Fact | Where |
|---|---|---|
| Wiring | odd MKn: SELECT = GND; even MKn: SELECT = 3V3 (32 + 32). The clock buffer, a CDCLVC1108, does not invert | netlist, PCB |
| Datasheet | SELECT = VDD drives after the **rising** edge (valid while CLK high); GND after the falling edge (CLK low) | SPH0641LM4H Rev D, Table 7, Figure 1 |
| Capture | the clock output is low for `clk_div` 0-7. The value kept at `clk_div` 7 left the pin at count 5, clock low: that is the **odd** mic. It is stored as the even one, and vice versa | `soniccam_top.v` 177-217 |
| Comment | says the low phase carries the SELECT = 3V3 mics: the opposite of Table 7 | 177-178 |
| Correction downstream | none found: PC and Android code use MK order as received | `host/`, `android/` |

Effect **[C]**: partners are 13-20 mm apart, and each is steered with the other's position. Point
source, true position vs what the software computes, median over 8 azimuths:

| Off-axis angle | 5 kHz | 10 kHz | 20 kHz | 40 kHz |
|---|---|---|---|---|
| 0 deg | 0 dB | 0 dB | 0 dB | 0 dB |
| 10 deg | -0.1 | -0.5 | -2.1 | -11, map peak 26 deg off |
| 20 deg | -0.5 | -2.1 | -11, peak 40 deg off | -9, peak 46 deg off |
| 30 deg | -1.1 | -4.8 | -17, peak 54 deg off | -30, peak 50 deg off |

This fits what is published: broadside and low frequencies look right, and the video (band about
4-15 kHz, cat near the centre) puts blobs near the cat. Confidence: high for the source code.
Check on hardware: a 40 kHz source 20 deg off-axis, with and without exchanging channels in
software. **Our lesson: verify channel identity acoustically; a digital test pattern cannot.**

## 1. Array

| Claim | Where | Our check | Verdict |
|---|---|---|---|
| Vogel spiral, 64 mics, 146.2 mm | README spec | PCB holes match the geometry XML exactly; largest pair 146.2 mm (twice the outer radius: 148.6), radius 24-74 mm | right |
| Minimum spacing (13 mm, from geometry) | - | 13.3 mm, median neighbour 13.6 mm | - |
| "Tapered" spiral | guide 1 | radius squared is linear in index to 1.4 mm: uniform density | unsupported |
| Width 3.0 x 3.7 deg at 40 kHz; about 12 and 6 deg at 10 and 20 kHz | README | table below | right |
| "~3.5 deg", "14" and "7 deg" | guide 1 | same data, rounded differently | about right |
| Sidelobe -8.5 dB at 40 kHz; -8.9 dB averaged 36-44 kHz | guide 8 | -8.5 and -8.9 dB | right |
| ">13 dB peak-to-sidelobe" | guide 1 | 8.6-8.8 dB at every frequency from 5 kHz | wrong |
| Plot labels: -12.3 dB at 10 kHz, -13.0 at 25 kHz | `array_psf_simulation.png` | a flat array's pattern only scales with frequency: the -8.7 dB ring at 40 kHz exists at 10 and 25 kHz too | wrong |
| Band about 0.1-48 kHz | README | below 3 kHz the beam is wider than 60 deg; above 35 kHz droop and noise (section 3) | unsupported as an imaging band |
| Field of view (+-46 x +-38 deg in software) | `soniccam_web.py` | no lobe above the first ring up to 48 kHz; with the pair swap, about +-5 deg at 40 kHz | right for the geometry only |

| kHz **[C]** | 5 | 10 | 20 | 30 | 40 | 48 |
|---|---|---|---|---|---|---|
| -3 dB width, deg (x / y) | 24 / 30 | 12 / 15 | 6.0 / 7.3 | 4.0 / 4.9 | 3.0 / 3.7 | 2.5 / 3.1 |
| Highest sidelobe, source and scan within 45 deg | -8.7 | -8.7 | -8.6 | -8.6 | -8.6 | -8.6 |

Spacing passes lambda/2 at 12.9 kHz; being aperiodic, the array shows no true grating lobes. The
-8.7 dB first ring is this layout's, not a law of 64 mics: the average floor is -18 dB, and an
ideal filled ring of the same radii gives -12.8 dB **[C]**. For us: optimise for the first ring.

## 2. PDM timing and clocks

| Claim | Where | Our check | Verdict |
|---|---|---|---|
| 3.072 MHz gives about 63 ns margin against 100 ns data-valid | guide 8 | true for latching at the next edge (162.8 ns). The gateware latches **101.7 ns** after the edge (5 cycles of 49.152 MHz) | wrong for their design |
| "0 timing violations" | guide 6 | `pdm_d` and `pdm_clk_out` are false paths: PDM timing was never analysed | unsupported for PDM |
| 4 ns margin at 4.8 MHz | guide 8 | arithmetic right at 50 % duty, before delays | right |
| Low-skew buffer, 33 ohm branches | guide 1 | CDCLVC1108: skew 50 ps, delay 0.8-2.0 ns | right |
| 50 % duty | guide 8 | divider by 16; buffer pulse skew small | right |

Budget of the implemented capture, datasheet worst case **[C]/[E]**:

| Item | ns |
|---|---|
| Window: output edge count to input sampling count | 101.7 |
| FPGA clock-out and input delay, unconstrained **[E]** | 5-10 |
| Clock buffer | 0.8-2.0 |
| Clock edge and traces (below) **[E]** | 1-6 |
| Mic data valid, max (at 140 pF) | 100 |
| Margin | **-5 to -16** |

It works on the bench, presumably because the lines carry far less than 140 pF (traces 20-111 mm,
about 40 pF **[E]**), so data is valid well before 100 ns. It is not guaranteed over units,
voltage or temperature. Latching two counts later (142 ns, still before the next edge at 163 ns)
would cost nothing and leave about 25 ns or more.

Clock topology: each branch is one trace of 118-179 mm with 8 mic inputs along it (mic 12-134 mm
from the resistor). About 60 pF behind 33 ohm plus the buffer's 45 ohm gives 10-90 % edges near
10 ns **[E]**; the datasheet timing is specified with edges of 3 ns or less. Skew between mics is
about 1 ns, which is harmless. No series resistors on the 32 data lines (the datasheet's typical
circuit shows them); at these lengths probably harmless.

For us: **constrain the PDM pins, or make the sample point adjustable**, and scope near and far
mics. Count one more item in `docs/microphones.md`'s budget: clock edge time at the mic.

## 3. Decimation

CIC, order 3, ratio 32 (96 kS/s) or 64 (48 kS/s), 19 bit, shifted by a gain (default x4) and
saturated to 16 bit. No FIR in the gateware; no droop correction found in either host.

| kHz **[C]** | 10 | 20 | 30 | 35 | 40 | 45 | 48 |
|---|---|---|---|---|---|---|---|
| Droop, dB | -0.5 | -1.9 | -4.3 | -6.0 | -7.9 | -10.2 | -11.8 |
| Alias comes from, kHz | 86 | 76 | 66 | 61 | 56 | 51 | 48 |
| Alias below wanted, dB | 56 | 35 | 21 | 15 | 8.8 | 3.3 | 0 |

| Claim | Where | Our check | Verdict |
|---|---|---|---|
| 19 bit is enough up to ratio 64 | `soniccam_top.v` | needs 17 at 32, 20 at 64: only exact positive full scale wraps at 64 | right in practice |
| 96 kS/s serves 0.1-48 kHz | README | a 56 kHz tone lands at 40 kHz only 9 dB down (plus the mic's own roll-off), mirrored through the centre and 1.4 times further out | unsupported above about 35 kHz |
| 63-tap half-band FIR: 0.02 dB to 42 kHz, 61 dB | guide 8 | they call it modelled; it is not built | not checked |
| Effective bits | - | not claimed; output word is not the limit, shaped noise is | - |
| Headroom (no claim) | - | x4 clips at -12 dBFS: about 108 dB SPL at 1 kHz, about 99 near the 27 kHz resonance **[C]** | design choice to note |

**Their own spectrum is the most useful measurement in the repo**
(`bringup_live_diagnostics.png`). Read off the plot, converted to input-referred density **[C]**:

| | 8 kHz | 40 kHz |
|---|---|---|
| dBFS/Hz, droop corrected | -132 | -104 |

The 8 kHz value agrees with the datasheet (-134 at 5-10 kHz). The mic's response is about the same
at 40 kHz as at 1 kHz, so the noise floor in SPL terms is roughly **28 dB worse at 40 kHz**: about
54 dB SPL per mic in 36-42 kHz, 36 dB after 64-element averaging. One room, one board, not a
calibrated test. Cause (inferred): modulator noise, raised further by folding through a CIC of
too low an order. With an assumed textbook 4th-order modulator, order 3 is about 11 dB noisier
than order 5 at 40 kHz **[C]**. That model is also 11 dB noisier than their plot, and Knowles does
not publish the modulator, so the size is uncertain.
For us: CIC order 5 or more plus FIR, and measure noise to 100 kHz before fixing the PDM clock;
this weighs on the 3.84 against 4.8 MHz choice.

## 4. Beamforming

| Claim or choice | Where | Our check | Verdict |
|---|---|---|---|
| Spherical steering to a focus plane (default 1.2 m) | `_rebuild_steering` | right model; focus 1.2 m with the source at 0.7-10 m costs under 0.6 dB at 40 kHz, at 0.4 m 3 dB **[C]** | right |
| Speed of sound from SHT40 | `main.py` | formula within 0.1 % at room conditions | right |
| 512-point FFT, 6 blocks, 32 ms per map | both hosts | 187.5 Hz bins; only 20 (PC) or 16 (Android) of the band's bins are used; matrix rank at most 6 | fine |
| Both mics of a line treated as simultaneous | both | 163 ns offset uncorrected: 2.3 deg at 40 kHz | negligible |
| Eigen cleaning: floor = mean of the non-dominant eigenvalues, 0.85 of it subtracted | both | other real sources are in the "floor": an equal second source reads about 0.8 dB (PC) or 1.4 dB (Android) low | biased, mildly |
| Functional beamforming, order 1 / 6 / 10 | both | eigenvalue root, then power, is Dougherty's form; steering is not unit-norm, so map values carry no unit (normalised to the peak) | fine as a picture |
| Displayed "dB" = 10 log / sqrt(order) | `soniccam_web.py` 403 | level differences shrink by 2.4 at order 6: the "9 dB" window spans 22 dB of source level | not a level scale |
| Coherence and level squelch | both | "dB" is in ADC counts, not SPL; noise-only eigenvalue ratio about 1.8 as they say | fine |
| Default band | both | 2.5-15 kHz (PC), 4-15 kHz (Android): ultrasound is a preset | - |
| Per-mic gain or phase calibration | - | none; only a camera-overlay homography. Functional beamforming amplifies the mismatch loss by the order: 20 deg rms costs 0.5 dB in delay-and-sum, 3 dB at order 6 **[C]** | gap |

Scan grid against beam width **[C]**: one ideal source, 36-42 kHz, 200 random positions, level of
the map's peak against on-grid. Grid step is 2.2 deg (PC) and 2.4 deg (Android).

| Peak level lost | order 1 | order 6 | order 10 |
|---|---|---|---|
| PC: median / worst 5 % | 0.6 / 1.4 dB | 3.8 / 8.5 dB | 6.3 / 14 dB |
| Android: median / worst 5 % | 0.8 / 1.8 dB | 4.8 / 11 dB | 8.0 / 18 dB |

Below 15 kHz it is under 1 dB. At 40 kHz a moving source flickers, and of two equal sources one
can look clearly weaker. For us: grid step no more than a third of the beam, or refine peaks;
report levels from delay-and-sum or the eigenvalue, not from the sharpened map.

## 5. Sensitivity, range, frame rate

| Claim | Evidence | Verdict |
|---|---|---|
| Sensitivity, smallest leak, range | no figure claimed | nothing to check |
| "Sweet spot" for leak detection at 40 kHz | no ultrasonic source in any published measurement or video; the bring-up ultrasonic map is speckle | unsupported |
| "~20 fps" | stated; arithmetic makes it plausible (32 ms of audio per map); no timing log | unsupported |
| 64/64 live, 0.92-0.99 low-frequency coherence | their report; does not test channel order or ultrasound | could not check |
| "Same core array physics" as commercial 64-mic cameras | geometry comparable; calibration, port and noise not shown | unsupported |

The PC loop reads and computes in one thread, and the FPGA FIFO holds 1.3 ms, so most audio
between maps is dropped (inferred from code; harmless for a live picture, not for recording).

## 6. Link, power, cost

| Claim | Our check | Verdict |
|---|---|---|
| 12.7 MB/s, 96 kS/s, 64 ch | 132 B x 96000 = 12.67 MB/s (12.29 audio); FT232H synchronous FIFO about 40 MB/s | right |
| 0 gaps, 0 overruns | 16 KiB FIFO = 1.29 ms of slack; no log published | could not check |
| Power | no budget or measured current published; mics alone about 60 mA **[E]**; board plus camera from a port with no CC current sensing. The guide itself asks for it to be measured | unsupported |
| Parts $61.65 | their lines add up correctly; 275 placements | right arithmetic |
| "~$100" core head ($97-103, five boards) | with today's prices about $110-117 | optimistic |

JLCPCB parts, 2026-12-24, tier for five boards, USD per board:

| Part | Qty | Theirs | Now |
|---|---|---|---|
| SPH0641LM4H-1 (100+ tier) | 64 | 32.14 | 36.79 |
| EP4CE10E22I7N (127 in stock) | 1 | 16.39 | 19.91 |
| FT232HL | 1 | 6.40 | 9.33 |
| CDCLVC1108 | 1 | 1.74 | 2.84 |
| W25Q128JVSIQ | 1 | 1.35 | 2.08 |
| RP2040 | 1 | 0.73 | 1.08 |
| Sum of these six | | 58.75 | 72.03 |

So parts are about $75. PCB and assembly ($18-22), camera ($12-15) and hardware ($5) were not
re-priced. Left out of the $100: enclosure ($6 printed to $45 MJF), camera cable, shipping,
duties, spares and failed boards, tools.

## 7. Board and mechanics

| Item | Finding | Weight |
|---|---|---|
| Swapped pairs | above | serious, one-line class of fix |
| PDM sampling and constraints | section 2 | serious |
| 100 nF beside each mic is X7R | the datasheet asks for no Class 2 ceramic near the mic (piezoelectric) | follow the datasheet (C0G or check) |
| Clock edges | loaded multi-drop, about 10 ns **[E]** | scope it |
| Port: 0.6 mm hole (datasheet minimum) through 1.6 mm FR-4 | adds about as much acoustic mass as the mic's own port: the 27 kHz resonance may move to about 17-22 kHz **[E]**, lumped model, depends on the datasheet's test fixture | unmeasured; they say so |
| Gasket, mesh, enclosed baffle | optional or not built; open front case in the photos; no dust or water protection | unmeasured |
| Mic supply | own LDO from 5 V, not from the bucks; nearest inductor 25 mm from a mic | good |
| Spectrum lines near 23-25 kHz in their plot | source unknown: room or board | could not check |
| Hub strapped self-powered while bus powered; 41 uF on VBUS | noted in their guide | their known issue |
| ERC 0, DRC 0 | their reports, not rerun | could not check |

Not reviewed: USB pair routing, FPGA decoupling pin by pin, enclosure CAD, Android UI code.

## Ben Wang's 192-mic array: two figures we use

Blog of 2023-02-26 and `mic_host` at `5854e52`.

| Figure | Our check | Verdict |
|---|---|---|
| About 1 mm mean, 5 mm max position error after self-calibration | The only position "error" in `cal_model.py` is the mean absolute difference between calibrated and **designed** coordinates, also penalised in the loss; the blog's 5 mm is likewise against design. No independent measurement of positions is described. Per-mic delay terms are commented out, so they would be absorbed into positions (inferred) | it is the size of the correction, **not the accuracy**; unsupported as accuracy |
| About 50 % of arm boards worked first time, mostly clock shorts | quoted correctly. One batch of long, thin 8-mic boards with a stencil and rigidity problem that the blog names | right as an anecdote, not a yield |

If defects were independent per mic, 50 % per 8-mic board would mean 92 % per mic; a 200-mic board
needs 99.95 % per mic for 90 % first-pass yield **[C]**. So plan rework access and per-net clock
resistors, but do not extrapolate the number.

## Statements in `docs/prior-art.md` to correct

| Statement | Correction |
|---|---|
| "~63 ns at 3.072 MHz" margin, listed as a lesson | their arithmetic, not their circuit: capture is at 101.7 ns, about 2 ns gross |
| "What we should reuse" 1: PDM timing budget, bring-up tests, worked example of our front end | reuse board and hooks; not the capture timing, edge assignment or decimator; the tests missed a channel swap |
| Table: "to 48 kHz", "~20 fps" | claims, not measurements |
| "-8.5 dB ... 64 mics give little image dynamic range" | the number is right; it is set by this layout's first ring, not by 64 mics alone |
| "top-4 eigenpairs ... up to 20 bins" | Android: top 4, 16 bins. PC: up to 8 eigenpairs, 20 bins |
| "~1 mm mean, 5 mm max position error" [bw] | departure from design, not accuracy |
| "Add series resistors, fix panel and stencil" [bw] | the blog suggests resistors to speed up fault finding, panel and stencil for yield |

The rest of the SonicCam and Ben Wang statements checked here agree with the sources. The "~4 ns
at 4.8 MHz" confirmed in `docs/microphones.md` is right as arithmetic.

## Sources

- https://github.com/jlcjak/sonic_camera (`ad686fb`)
- Knowles SPH0641LM4H-1 datasheet Rev D: see `docs/datasheets/SPH0641LM4H-1.md`
- TI CDCLVC1108: https://www.ti.com/lit/ds/symlink/cdclvc1108.pdf
- Prices: JLCPCB parts search, 2026-12-24
- https://benwang.dev/2023/02/26/Phased-Array-Microphone.html ;
  https://github.com/kingoflolz/mic_host (`5854e52`)
