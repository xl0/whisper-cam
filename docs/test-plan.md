# Test and calibration plan: the 32-microphone tile, then the camera

State on 2026-12-24. Nothing here is measured. **[S]** sourced (link), **[C]** calculated,
**[E]** estimated. What the tile must carry: [`tile-requirements.md`](tile-requirements.md).

## Conclusions

1. **Most tile questions need no calibrated microphone.** Order five identical boards: the mean over
   boards at each position takes out the source, the room and the board's diffraction, and what is
   left is the spread between microphones. Which of SPH0655 and LU4H hears better is a ratio of two
   signal-to-noise ratios on the same board. About **$130** of equipment [E].
2. **Anything in dB SPL needs a reference**: response curve, noise floor, leak limit. A used 1/4 in
   microphone brings the setup to about **$1500-1900** [E]. Above 80 kHz even that is extrapolation
   (+-4 dB [E]).
3. **Relative calibration is enough for beamforming.** A response common to all microphones does not
   move a source. It only leaves levels, spectra and leak-rate figures unknown.
4. **The finished array can calibrate itself** from a broadband source at 12 roughly known places:
   0.11 rad rms at 100 kHz in simulation, against 0.2 wanted. No anechoic room.
5. **Temperature needs no recalibration** if the table is read at f x c0/c: 0.016 rad over 20 K,
   assuming the resonance follows the speed of sound [C]. The tile must check that.
6. **An exchanged channel shows at once** as a residual of 1.4 rad against 0.2 for good ones.
7. The gateware does not yet do what some tests need: see "Gateware" in the requirements.

## Equipment

Not counted: computer, multimeter, the tile and its FPGA board (about $550-700 [E]). A 100 MHz
oscilloscope is needed only for the scope check of bit timing; the scan in gateware works without.

| Item | Used for | Minimal | Better | Mark |
|---|---|---|---|---|
| Air jet: blunt needle 0.2-0.5 mm, regulator, gauge, small tank or compressor | broadband source to beyond 100 kHz; self-calibration | $40 | $40 | E |
| 2 x Murata MA40S4S, 40 kHz | strong tone, channel identity | $12 | $12 | [S][ma] $6.12 each |
| Spark: piezo igniter or coil across a 2-4 mm gap | impulse, proof of response at 100 kHz | $5 | $5 | E |
| Box 600 x 400 x 400 mm, 40 mm melamine foam | echoes, quiet for noise | $50 | $50 | E |
| Thermometer, +-0.5 K | speed of sound | $10 | $10 | E |
| Printed jig, front plates, gaskets | geometry, plate tests | $15 | $15 | E |
| Used PCB 378C01 (1/4 in capsule + preamp) | reference | - | $750-999 | [S][e1] [S][e2], search summaries |
| Constant-current (ICP) supply for it, home built | reference | - | $20 | E |
| E1DA Cosmos ADC, 384 kS/s, or a USB scope | digitises the reference | - | $320 | [S][cos] EUR 299, marked discontinued |
| SensComp 604142 electrostatic transducer | clean tones and sweeps 20-100 kHz | - | $40 | [S][sc] $36.62 at 10 pieces; singles not checked |
| 150 V bias and drive amplifier for it | | - | $60 | E |
| Laser-drilled orifices 5, 10, 25 um, fittings | leak limit (system tests) | - | $150-350 | E, no price found |
| **Total** | | **about $130** | **about $1500-1900** | |

Reference options looked at:

| Microphone | Band | Price | Verdict |
|---|---|---|---|
| PCB 378C01, used | 80 kHz +-2 dB ([S][pcbc] for its capsule 377C01) | $750-999; new $1605 [S][pcb] | **take**: prepolarised, cheap supply |
| GRAS 46BE, new | 80-100 kHz | $2152, sold out [S][gras] | too dear |
| B&K 4939/4135, used | 100 kHz | about $300-1700 [S][bk] | needs a 200 V polarisation supply |
| Earthworks M50 | 50 kHz | $1299 [S][m50] | stops too low |
| Spark N-wave against theory | 10 kHz-1 MHz | $5 | a published method, [with optics][spark]; not for us yet |

Cheap alternatives and what they leave unknown:
- **None (relative only)**: the common response of the whole chain, +-10 dB at worst [E], because the
  source spectrum is unknown. So no noise figure in dB SPL, and the resonance frequency only to about
  +-1 kHz (its peak, 5 kHz wide, stands out of a smooth jet spectrum).
- **Datasheet curve as reference** (mean of 40 SPH0655 = the typical curve): +-3 dB [E], and circular
  for the question whether the hole changes that curve.

A 40-50 kHz AMT or piezo tweeter adds little: the jet covers its band.

## The room

- **No anechoic room.** For phase between microphones, put source and tile 0.3-0.5 m apart, inside
  the foam box. An echo at -20 dB is 0.1 rad of error on one placement and averages down over
  placements [C].
- **Gating** works with a sweep or a tone burst (deconvolve, window the direct sound): source and tile
  0.5 m apart and 0.6 m above the table give 2.3 ms free of echoes, so 430 Hz of resolution [C],
  enough for a resonance 5 kHz wide. With the jet, cross-correlate with the reference and window that.
- **Near field**: at 100 kHz the 46 mm patch is in its far field only beyond 1.2 m [C]. Use spherical
  waves and fit the source position (3 numbers against 32 phases); do not measure it with a ruler.
- A 2 mm sideways error of the source at 0.5 m is 34 deg across 80 mm at 100 kHz [C]. Hence the fit.
- **Air absorption**, 20 C, 50 %: 0.5 / 1.3 / 2.6 / 3.3 dB/m at 20 / 40 / 80 / 100 kHz [C]. It
  matters for leak tests at 10 m, not on the bench.
- **Speed of sound**: +0.18 %/K. Between microphones at normal incidence it is negligible; at 45 deg
  across the full array, 1 K is about 10 deg of phase at 100 kHz [C]. Log temperature; fit c.
- **Board diffraction**: the tile's own edges give ripples of about +-1 dB and +-6 deg that differ
  from position to position [E]. Gating cannot remove them. The mean over five boards does.

## Questions the tile must answer

In the order of what they decide. Samples: five boards at 1.0 mm and two at 1.6 mm, each with 8
microphones in each of the four cells (SPH0655 or LU4H, 0.6 or 0.8 mm hole): 40 per cell at 1.0 mm.
Uncertainties are [E] unless marked.

### 1. Response and resonance through the hole
- **Method**: jet or sweep, 10-100 kHz; reference microphone put where the tile's centre was; fit
  f0 and Q per microphone. Holes on one board; thickness between boards.
- **Uncertainty**: f0 +-0.3 kHz, between holes +-0.2; level +-2.5 dB to 80 kHz, +-4 above. Without
  reference f0 +-1 kHz.
- **Confirms**: SPH0655 at 1.0 / 0.8 mm resonates at 30-36 kHz, the hole sizes differ by 2-4 kHz,
  no dip from 20 to 80 kHz more than 6 dB below the 1 kHz level.
- **Refutes**: f0 below 26 kHz, or further resonances. Then: refit `agent-loop/port/`, and take a
  thinner board, wider ring and hole, or a countersink.

### 2. Spread of gain and phase
- **Method**: relative response of all microphones; subtract the mean per position over five boards
  after fitting each board's source position. Repeat after a week, after a second reflow of one
  board, and at about 0 and 40 C.
- **Uncertainty**: +-3 deg at 40 kHz, +-6 deg at 80; the spread itself to +-11 % with 40 samples [C].
- **Confirms**: f0 spread 3 % rms or less; a stored per-microphone table still holds to 10 deg after
  time and temperature.
- **Refutes**: the table does not hold (that, not the raw spread, breaks calibration). Then: LU4H if it
  is flatter and steadier, a lower band limit, or recalibration as a routine of the device.

### 3. Noise above 20 kHz
- **Method**: tile in the closed box, nothing on, long average; remove outside noise by what
  neighbours share. Also at 3.84 MHz. dB SPL through the response of question 1.
- **Uncertainty**: +-0.5 dB in dBFS; +-3 dB in dB SPL.
- **Confirms** the guess of `array.md`: at or below -10 / 2 / 9 dB SPL/sqrt Hz at 50 / 80 / 100 kHz.
- **Refutes**: 10 dB worse. Then: LU4H if better, 208 instead of 128, or a narrower specified band.

### 4. Bit timing
- **Method**: raw data, all 16 lines; step the sample point (5.2 ns steps) at 4.8 and 3.84 MHz and
  watch the decimated noise floor and pair crosstalk. Scope time-to-valid at the test points.
- **Uncertainty**: one step, 5 ns; scope 1 ns. The ribbon to an FPGA off the board makes it
  pessimistic.
- **Confirms**: a window of 15 ns or more, common to all lines and boards, at 4.8 MHz.
- **Refutes**: run at 3.84; if still under 15 ns, one microphone per line on the array.

### 5. Anything usable at 80-100 kHz
- **Method**: tones at 80, 90, 100 kHz from the electrostatic transducer (minimal: jet and spark).
  It counts only if the phase across the tile fits a source in the air, not crosstalk.
- **Uncertainty**: detection is certain; level +-4 dB.
- **Confirms**: all 40 SPH0655 see it, within 10 dB of each other; noise below 20 dB SPL/sqrt Hz.
- **Refutes**: specify 80 kHz, or 50. No hardware change.

### 6. Front plate and gasket
- **Method**: same microphones: bare; 0.5 mm gasket alone; 1 mm plate with 2 mm holes; 2 mm plate,
  countersunk. Three reassemblies each.
- **Uncertainty**: differences to +-0.5 dB and +-5 deg.
- **Confirms**: the thin plate moves f0 under 3 kHz, adds no dip over 6 dB below 80 kHz, and does not
  widen the spread.
- **Refutes**: no plate over the ports; gasket and mesh only, or deeper countersinks.

### 7. Assembly yield
- **Method**: stuck-line flags, then every microphone against the jet; a fault is silent, or 6 dB
  from its cell's median. 224 microphones.
- **Uncertainty**: with no fault, the rate is under 1.3 % per microphone at 95 % [C].
- **Confirms**: 0 or 1 fault. **Refutes**: over 2 %: find the cause (ring, stencil), split the array
  into boards, or order spares.

### 8. SPH0655 or LU4H
- **Method**: signal-to-noise of the same source on alternating positions, per band. No reference.
- **Uncertainty**: +-1.5 dB between the types, 40 of each.
- **Confirms SPH0655**: LU4H is less than 6 dB better at 60 and 80 kHz, and SPH0655 passes question 2.
- **Refutes**: fit LU4H (about +$350 on 208 [S] LCSC prices in `microphones.md`).

## Array calibration of the finished device

Script: `agent-loop/calibration/selfcal.py` (35 s). Unknown: complex gain per microphone per 1 kHz
bin from 10 to 100 kHz, the source places (known to 3 cm) and c. Truth in the simulation: 208
microphones with 0.1 mm position error and a 0.3 mm bow, resonance 36 kHz +-3 % with Q 7, gain
+-1 dB, three echoes at -30 dB per place, places 0.6-1.2 m and up to 45 deg off axis.

Worst bin over 10-100 kHz, rad rms, error in the steered response over five directions to 40 deg,
pointing removed:

| Case | Phase, rad | Pointing, deg |
|---|---|---|
| No calibration | 0.36 (0.12 at 50 kHz) | 0.11 |
| 3 / 6 / **12** / 24 places | 0.120 / 0.114 / **0.113** / 0.108 | 0.50 / 0.36 / **0.30** / 0.24 |
| 12 places, echoes at -14 / -20 / -40 dB | 0.137 / 0.120 / 0.113 | 0.41 / 0.34 / 0.29 |
| Signal-to-noise per microphone and bin 0 / 10 / 30 dB | **0.82** / 0.134 / 0.111 | 1.24 / 0.35 / 0.28 |
| Resonance spread 1 / 6 / 10 % | 0.113 / 0.113 / 0.114 | 0.30 |

- **Procedure**: jet (or any broadband source) at 12 places, 10 s each, camera held still; note the
  temperature. Store the table and the temperature.
- **Signal**: 10 dB per microphone and bin after averaging is enough, 0 dB is not. Cross-spectra over
  208 microphones and 10 s reach that with a weak source [C]. The jet's level at 100 kHz is unknown.
- **What remains**: 0.11 rad at 100 kHz is the 0.1 mm position error, which one table cannot hold for
  all directions. A uniform tilt of the phases cannot be told from moved sources: it is a pointing
  error of 0.3 deg, which the camera alignment removes with one known source.
- **Bins**: linear interpolation of the table is good to 0.004 / 0.017 / 0.055 / 0.21 rad at 0.5 / 1 /
  2 / 4 kHz spacing. Use 1 kHz.
- **Temperature**, resonance following c: stored table off by 0.02 / 0.05 / 0.09 rad after 5 / 10 /
  20 K; read at f x c0/c, under 0.016. Do that; no repeat calibration. The membrane's own part need
  not follow c: question 2 measures it. Repeat after a knock, a plate change, or once a year [E].
- **Exchanged channels** do not fit any places: residual 1.4-1.7 rad above 40 kHz against 0.21 at most
  for good channels, for one pair near or far and for every pair. The table itself then stays wrong
  (0.3 rad for one pair, 1.8 for all), so calibration must **stop** on a residual over 0.6 rad.
- **Not simulated**: each microphone's own change with angle (edge and case diffraction), air motion,
  the 128-microphone build. The first is the likely floor on a real device; check by holding the
  source at a place left out of the fit.

## Channel identity

What would have caught SonicCam's exchanged pairs (`soniccam-review.md`). Run after every change to
pins, capture or wiring, on the tile and on every built camera. A digital pattern cannot do it.

1. Jet 0.3 m away, placed to 5 mm: **straight ahead**, then **30 deg towards +x**, then **+y**.
2. Per channel and placement, the delay against channel 0 by cross-correlation in 10-20 kHz (no
   wraps).
3. Subtract the straight-ahead result from the other two. Each channel's own response drops out
   (SPH0655 and LU4H differ by tens of degrees there [E]); only geometry is left.
4. Compare with the geometry, for the listed order and with each line's two channels exchanged.
   **Pass**: every channel within 15 deg of phase at 15 kHz of its own position. A pair exchange on
   the tile is 36 deg or more in one of the two placements [C].
5. Bring-up only: the jet needle 5 mm over each hole in turn; the loudest channel must be that hole's.

A source on the axis alone passes with everything exchanged. Never test with only that.

## System tests, later

Published CRY8124 figures: [`CRY8124.md`](CRY8124.md). Each test states the background noise per band.

| Test | Method | Pass | CRY8124 publishes |
|---|---|---|---|
| Leak limit | air at 5.6 bar through 10, then 5 um orifice (0.005, 0.0012 L/min [C]) at 0.5 and 10 m; flow checked by pressure decay of 1 L (2 mbar/min at 0.002 L/min [C]) | peak within one beam width of the orifice in 9 of 10 maps of 1 s, none with air off | 0.0022 L/min at 10 m, 0.0015 at 0.5 m; about a 6.7 and 5.5 um hole [C] |
| Direction | source at 25 measured directions to 35 deg, 1-3 m, 40 kHz | 0.5 deg rms or better | nothing; its sibling 2623 says +-3 mm at 1 m (0.17 deg) |
| Two sources | two independent noise sources at 1 m, 40 kHz | 7 cm apart (4 deg): 3 dB dip in delay-and-sum | nothing; beam 3.7 deg simulated |
| Weak next to strong | 20 deg apart | the source 18 dB down is found (functional map) | nothing |
| Threshold per frequency | tones against the reference, B = 2 kHz, 0.1 s | report; FLIR Si2-Pro: -7 / 4 / 10 / 36 / 51 dB SPL at 20 / 35 / 50 / 80 / 100 kHz | range 28-132 dB only |

[ma]: https://www.digikey.com/en/products/detail/murata-electronics/MA40S4S/4358147
[e1]: https://www.ebay.com/itm/187115598819
[e2]: https://www.ebay.com/itm/196381274064
[cos]: https://www.audiophonics.fr/en/devices-hifi-audio-adc/e1da-cosmos-grade-a-balanced-adc-es9822pro-32bit-384khz-p-15762.html
[sc]: https://www.senscomp.com/product/pid-604142-series-600-instrument-grade-ultrasonic-transducer/
[pcb]: https://www.pcb.com/products?m=378c01
[pcbc]: https://www.pcb.com/Products/ProductCompare?cm=377C01%2C377B11%2C377A13%2C377B20%2C377A14
[gras]: https://shop.axiometrixsolutions.com/products/gras-46be-1-4-ccp-free-field-standard-microphone-set
[bk]: https://www.ebay.com/shop/bruel-and-kjaer?_nkw=bruel+and+kjaer
[m50]: https://www.bhphotovideo.com/c/product/359562-REG/Earthworks_M50_M50_Measurment_Microphone.html
[spark]: https://hal.archives-ouvertes.fr/hal-00811138
