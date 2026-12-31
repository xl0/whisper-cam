# Microphone choice: ~200 MEMS mics, 2-100 kHz, mainly 20-50 kHz

> **A dated record.** Survey of microphones for ultrasound, and a model of the hole under them, 24 December 2026. **What
> became of it:** Its first choice, its board of 1.0 mm and its hole of 0.8 mm were taken over. The comparison of holes
> and thicknesses that it asks for is not possible with the small board as drawn ([TEST_PLAN.md](../TEST_PLAN.md) 5).
> Not kept up.

State on 2026-12-24. Extracts: `docs/datasheets/` (five shortlisted parts, plus SPH6855).
"plot" = read off an enlarged datasheet curve (typical, about +-1 dB, +-1 kHz).
**(inferred)** = our arithmetic or reading, not published.

## Recommendation

| Rank | Part | Why | Price, 200 pcs (LCSC/JLCPCB) |
|---|---|---|---|
| 1 | Knowles (now Syntiant) **SPH0655LM4H-1** | see below | $95 ($0.475) |
| 2, drop-in | SPH0641LU4H-1 | same footprint; specified ultrasonic mode, flattest curve above 40 kHz, +8..+15 dB from 20 to 80 kHz | $437 ($2.19) |
| 2, other maker | Infineon IM72D128V01 / IM73D122V01 | best audio SNR (72/73 dB); 4.8 MHz ultrasonic mode; own footprint | $410 / $324 |
| Cheap | none cheaper is usable; SPH0641LM4H-1 is the nearest | $0.49-0.57, more stock, weaker above 40 kHz | $115 ($0.575) |

SPH0655LM4H-1 decides on:
- Published response to 80 kHz, never below its 1 kHz level (plot): +2.5 dB at 20 kHz, +17.5 at
  36 kHz, +12 at 40, +2.5 at 50, +1 at 60, +5.5 at 80. Resonance 36 kHz is in the datasheet table.
- AOP 132.5 dB SPL (1 kHz). Others: 120-128. It matters because a resonance eats headroom: at
  36 kHz full scale is about 115 dB SPL **(inferred)**; LU4H about 105 at 25 kHz, IM73D122 about 97.
- SNR 66 dB(A), sensitivity -37 +-1 dBFS, normal mode up to 4.8 MHz (no mode to switch into).
- Cheapest of all the parts with an ultrasonic curve; Digi-Key: Active, 11,122 in stock.

Against it: the resonance has Q of about 7 (from the plot, **inferred**) right in the leak band,
and its unit-to-unit spread is not published. If f0 varies 3 %, two mics differ by about 23 deg
of phase at f0 **(inferred, the 3 % is assumed)**. LU4H's flatter curve matches better there.
**Lay the board out for the Knowles 3.5 x 2.65 five-pad footprint**: SPH0655, SPH0641LM4H and
SPH0641LU4H share pinout and land pattern (their mechanical drawings), so samples decide late.

## Interface: PDM

| | PDM | I2S / TDM | Analog |
|---|---|---|---|
| FPGA pins for 200 | 100 data + buffered clocks | 100 (I2S); 25 (TDM8) | ADC serial lines, about 50 |
| Bandwidth | to 80 kHz plotted | TDM parts found stop at 26-48 kHz | to 80 kHz plotted |
| Parts per 200 | 200 mics | 200 mics | 200 mics + about 50 ADCs + analog routing |
| Cost | $95-440 | n/a | about $1050 |

- **TDM/I2S is out**: ICS-52000 (TDM16) has WS up to 52.8 kHz (its datasheet); Zilltek ZTS6672
  (TDM8) outputs 96 kS/s at most; neither gives 100 kHz, and neither publishes ultrasonic response.
- **Analog is out on cost and work**: IMP23ABSU (the one stocked analog part with an 80 kHz curve)
  is $4.51 at 100 pcs (LCSC, 152 in stock), and a 4-channel 768 kS/s ADC (TLV320ADC5140, ti.com;
  $2.97 at 100) is needed 50 times. Its response is no better (below).
  SPU0410LR5H (analog) is at 0 stock at LCSC.
- **PDM**: two mics share a data line (SELECT picks the clock edge), the FPGA does the decimation,
  all mics run on one clock. Raw rate at 4.8 MHz: 960 Mbit/s for 200 mics.

FPGA and board consequences **(inferred from the datasheets)**:
- Data timing is tight at 4.8 MHz: see "PDM timing" below.
- A driving mic sees the other mic's DATA pin (55 pF on SPH0655) plus trace and receiver, about
  70 pF of the 110 pF limit: two mics per line, short traces.
- Clock input 15 pF per mic (SPH0655), 3 nF for 200: clock buffers, one per group. Skew of a few ns
  is negligible (10 ns = 0.4 deg at 100 kHz).
- The two mics of a line sample half a period apart (3.8 deg at 100 kHz): correct in beamforming.
- Supply at 1.8 V, 200 x typical current at 4.8 MHz: SPH0655 370 mA (400 max), LM4H 230 mA (plot),
  IM73D122 180 mA, T5838 100 mA. LU4H: 170 mA at 3.072 MHz (4.8 not published).

## PDM timing: margin and highest clock
Two mics per line: each drives for half a period, from its own clock edge.

| Part | Clock for ultrasonic use, MHz | Duty | Driven after edge, ns | Valid by, ns (load) | Hold past next edge, ns | Edge sampling, margin at 4.8 | Delayed sampling, window at 4.8 |
|---|---|---|---|---|---|---|---|
| SPH0655LM4H-1 | 1.1-4.8 (normal mode) | 40-60 % | 18-35 | 100 (max load) | 5 | 0 | 5 |
| SPH6855LM4H-1 | 1.1-4.8 (normal mode) | 40-60 % | 18-35 | 100 (max load) | 5 | 0 | 5 |
| SPH0641LM4H-1 | 1.0-4.8 (normal mode) | 40-60 % | 18-40 | 100 | 3 | 0 | 3 |
| SPH0641LU4H-1 | 3.072-4.8 (ultrasonic) | 48-52 % | 18-40 | **not in the table** | depends on load | 60 from "driven", less rise time | - |
| IM73D122 / IM72D128 | **4.56-5.04** (ultrasonic) | 48-52 % | 40-80 | 100 (100 pF) | 5 (high-Z min) | 0 | 5 |
| T5838 | **4.2-4.8** (ultrasonic) | 45-55 % | 30-70 | not published, nor rise time | - | 30 from "driven" | - |

Sources: the timing table of each datasheet (Knowles "Digital Interface", Infineon Tables 5 and 6,
TDK Table 7). Margins are **(inferred)**, with a 48 % half period (100 ns at 4.8 MHz), before flight
time, clock skew and receiver setup.
- **Edge sampling** (latch at the next clock edge, as in Figure 1): margin = 0.48 T - valid.
- **Delayed sampling** (FPGA picks the instant with a PLL phase or oversampling): the window is
  0.48 T + hold - valid. Fixed flight delay only moves it.
- SonicCam's "~4 ns at 4.8 MHz" (`docs/research/prior-art.md`) is this at exactly 50 % duty: confirmed.
  It is 0 at 48 %, and negative at the 40 % the Knowles mics tolerate.

Highest safe clock, allowing 5 ns for setup, flight and skew **(our budget, assumed)**:

| Part | Edge sampling | Delayed sampling |
|---|---|---|
| SPH0655, SPH6855 | 4.57 MHz | 4.8 MHz |
| SPH0641LM4H | 4.57 MHz | 4.70 MHz |
| IM73D122 / IM72D128 | 4.57 MHz, at the bottom of the mode | 4.8 MHz |
| SPH0641LU4H, T5838 | 4.8 MHz, their maximum; confirm on a scope | 4.8 MHz |

- "Valid by 100 ns" is a maximum at full load (100-140 pF); at about 70 pF it should be quicker.
  Not published: scope it.
- **Recommendation: make the sample instant adjustable.** Else run 4.608 MHz (192 kS/s x 24; margin
  about 4 ns at 48 %), inside every ultrasonic range above; Nyquist is then 96 kHz.
- If PDM-to-TDM converters sit between (the CRY8124 appears to use them, probably ADAU7118), check
  their data setup and hold times against this table, and that they can make a clock inside the
  mic's range at the wanted output rate. Not checked here.
- IM69D / IM70D parts have no range above 3.4 MHz (IM67D128B: 4.18).
- No bus contention on any: release is at most 16-30 ns and the other mic starts no earlier than
  18-40 ns (Knowles: 16 against 18, the closest).

## Acoustics
dB relative to 1 kHz, all from plots. SNR, sensitivity, AOP are at 1 kHz.

| Part | Output | Plot to | Resonance | 20k | 40k | 60k | 80k | SNR dB(A) | Sens. dBFS | AOP dB | Max clock MHz |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SPH0655LM4H-1 | PDM | 80k | 36 (spec typ) | +2.5 | +12 | +1 | +5.5 | 66 | -37 +-1 | 132.5 | 4.8 |
| SPH0641LU4H-1 | PDM | 80k | 25 (plot) | +9.5 | +8 | +8 | +13 | 64.3 | -26 +-1 | 120 | 4.8 (ultrasonic 3.072-4.8) |
| SPH0641LM4H-1 | PDM | 80k | 27 (spec typ) | +6 | 0 | -8.5 | -7 | 64.3 | -26 +-1 | 120 | 4.8 |
| IM73D122V01 | PDM | 80k | 37 (spec typ) | +3.5 | +19 | +1 | +9 | 73 (72 at 4.8) | -26 +-1 | 122 | 5.04 |
| IM72D128V01 | PDM | 80k | 37 (spec typ) | +3.5 | +19 | +1 | +9 | 72 (71.5 at 4.8) | -36 +-1 | 128 | 5.04 |
| T5838 | PDM | **50k** | 25.5 (plot) | +7 | -1.5 | - | - | 68 | -41 +-1 | 133 | 4.8 (ultrasonic 4.2-4.8) |
| IM69D128S | PDM | 80k | 30 (spec typ) | +4 | +8 | -4 | +3 | 69 | -37 +-1 | 128 | 3.3 |
| IM69D129F | PDM | 80k | 33 (spec typ) | +4 | +10 | -6 | +3 | 69 | -36 +-1 | 129 | 3.4 |
| IM70D122 | PDM | 80k | 31 (spec typ) | +4 | +8 | -4 | +3 | 70 | -26 +-1 | 122 | 3.3 |
| IM67D128B | PDM | 80k | 33 (spec typ) | +4 | +6 | -8 | -3 | 67 | -37 +-1 | 128 | 4.18 |
| SPH6855LM4H-1 | PDM | 80k | 24 (spec typ) | +10 | -3 | -7.5 | +2 | 68 | -35 +-1 | 130 | 4.8 |
| IMP23ABSU | analog | 80k | 27 (plot) | +10 | +9 | +0.5 | -10 | 64 | -38 +-1 dBV | 130 | - |

- **SPH6855** (a teardown narrator's guess for the CRY8124 mic, marking not legible; not evidence):
  +19 dB at 24 kHz, then 15 dB below SPH0655 at 40 kHz and -8.5 dB at 55. Full scale at resonance
  about 110 dB SPL **(inferred)**. Same footprint and pinout as SPH0655, so easy to sample.
- **Used by open ultrasonic arrays** (`docs/research/prior-art.md`): SonicCam-64 SPH0641LM4H; Sesenta,
  hanappu3, HiRIS, eRTIS SPH0641LU4H; one unbuilt design IM72D128.
- **Specified vs plotted**: no datasheet puts a limit on anything above 15 kHz. Above 20 kHz there
  are typical curves only; the resonance figure is "typ", with no tolerance. SPH0655's mask ends at
  10 kHz. **Nothing is published above 80 kHz for any part**: 80-100 kHz is measure-only.
- **Test clock of the curves**: SPH0655 and LM4H 2.4 MHz, LU4H and Infineon 3.072, T5838 4.8.
- **Matching**: +-1 dB at 1 kHz everywhere. Phase tolerance: not published by Knowles or TDK for
  these; IM69D130 states +-2 deg at 1 kHz (says nothing about 40 kHz).
- **Third-party measurements above 20 kHz**: none found for these parts (web searches, 2026-12-23).
  Projects and papers use SPH0641LU4H arrays (HiRIS, arXiv 2402.13110; 2509.01210; 2506.19612) but
  the text searched gives no per-mic response or spread. HiRIS names phase differences between
  mics as the likely cause of its gap to simulation. A forum-type report (seen only as a search
  summary, **unverified**) has IM73D122 oscillating at 4.8 MHz and behaving at 5.04.
  A spread study of 8384 SPH0641LM4H at 1 kHz (95 % within about +-0.39 dB, +-0.82 deg; seen as a
  search result, **unverified**, cited in `docs/research/prior-art.md`) says nothing above 20 kHz.

## The port through the board
SPH0655LM4H-1 (36 kHz typ), sound entering through a hole in the PCB. **(inferred)** throughout:
1-D lossy transmission-line model, `docs/simulations/sound_port/`. With one fitted volume it reproduces ST's
simulated resonances (AN4427, Tables 1 and 2) within 4 % for 0.4 mm tubes 0.5-4 mm long, but
runs up to 10 % low for tubes 0.8-1.0 mm wide. Nothing is measured here.

**The unknown that matters: what board Knowles' curve was taken on.** Read as the bare package, a
board lowers the resonance; if the curve already includes about 1 mm of board, much less changes.

| Board / hole, mm | f_res kHz, bare reading (5-95 %) | f_res if curve includes 1.0 / 0.8 |
|---|---|---|
| 0.6 / 0.6, 0.8, 1.0 | 30, 32, 33 (+-2) | 36, 39, 40 |
| 0.8 / 0.6, 0.8, 1.0 | 28, 31, 32 (+-2) | 34, 38, 40 |
| 1.0 / 0.6, 0.8, 1.0 | 27, 30, 31 (+-2) | 33, 36, 38 |
| 1.6 / 0.6, 0.8, 1.0 | 24, 26, 28 (+-2) | 28, 31, 33 |

Change against the datasheet curve, dB: median of the bare reading (range over both readings,
5-95 % of port mass, Q, solder gap and drill tolerance).

| Board / hole | 20 kHz | 30 | 40 | 50 | 60 |
|---|---|---|---|---|---|
| 0.6 / 0.8 | +2 (-1..+2) | +7 (-4..+11) | -5 (-7..+2) | -1 (-2..+1) | +2 (-6..+4) |
| 1.0 / 0.6 | +4 (0..+6) | +4 (-1..+9) | -9 (-12..-3) | -2 (-5..+1) | +3 (-5..+8) |
| 1.0 / 0.8 | +3 (0..+4) | +10 (-1..+13) | -5 (-8..+1) | +1 (-1..+4) | +8 (-1..+12) |
| 1.0 / 1.0 | +2 (0..+3) | +9 (-2..+13) | -3 (-5..+4) | +4 (+2..+6) | +11 (+2..+15) |
| 1.6 / 0.6 | +9 (+3..+14) | -2 (-6..+8) | -10 (-13..-6) | +2 (-5..+7) | +13 (-2..+15) |
| 1.6 / 0.8 | +6 (+2..+8) | +5 (0..+10) | -5 (-8..-2) | +9 (0..+14) | +9 (-2..+13) |

At 80-100 kHz the model gives anything from -12 to +17 dB and should not be used: the datasheet
curve there (+5.5 dB at 80 kHz) is far from a single resonator, so the mic has more in it than
the model.

**Front plate and gasket**, on a 1.0 mm board with a 1.0 mm hole, bare reading. The CRY8124 has a
countersunk metal disc (`teardown/`), the CRY8120 series a gasket per mic (`fcc/`); their
dimensions are unknown, so these are assumed.

| Added in front (plate thick / hole; gasket thick / hole) | f_res kHz | 20 kHz | 30 | 40 | 50 |
|---|---|---|---|---|---|
| nothing | 31 | +2 | +9 | -3 | +4 |
| gasket 0.5 / 1.5 only | 30 | +3 | +12 | -1 | +9 |
| 0.5 / 2.5; 0.3 / 2.0 | 31 | +4 | +13 | +2 | +9 |
| 1.0 / 1.5; 0.3 / 1.5 | 28 | +6 | +11 | +6 | +6 |
| 2.0 / 1.5; 0.5 / 1.5 | 21 | +18 | +4 | 0 | 0 |
| 2.0 / 1.0; 0.5 / 1.0 | 19 | +17 | -1 | +1 | -1 |

A 2 mm plate puts the resonance near 20 kHz and adds further resonances above it. Countersinks
(not modelled) help.

### Choice (proposed)
- **1.0 mm board, 0.8 mm hole.** 1.6 mm costs about 4 kHz of resonance. 0.6-0.8 mm gains only
  1-2 kHz and a board of about 150 mm gets floppy.
- **The footprint limits the hole.** The land pattern's ground ring has a 1.025 mm inner diameter:
  a 0.8 mm hole leaves 0.11 mm to copper, a 1.0 mm hole none. Check the fab's hole-to-copper
  rule; either open the ring's inner diameter to about 1.2 mm (departs from Knowles' pattern,
  solder yield to be tried) or stay at 0.6 mm and accept 3 kHz lower.
- **No thick front plate over the ports.** If one is needed: at most about 1 mm, holes 2 mm or
  countersunk, thin gasket.
- A hole or thickness error moves the resonance: +-0.05 mm of drill is about +-0.5 kHz, some 14
  degrees of phase at Q 7.5. Calibrate per mic after assembly.

### What the 32-mic tile must measure
Sweep 10-100 kHz against the reference mic, all 32 mics, gain and phase.

1. **Two hole sizes on one board**, alternating: 16 x 0.6 mm, 16 x 0.8 mm (ring opened on both, so
   only the hole differs). Model: about 3 kHz apart, well above the drill error.
2. **Order the same tile in 1.0 and 1.6 mm.** At 0.6 mm holes the model says 27 against 24 kHz.
3. The absolute resonance at 1.0 / 0.8 settles the datasheet question: 30 kHz (bare reading) or
   36 (curve includes a board). Then refit the model to all four cases.
4. With and without plate and gasket, each on the same mics; one thin and one 2 mm plate.
5. Spread of resonance, Q and phase within one hole size, before and after removing the plate.

## Noise above 20 kHz and the clock
PDM noise shaping pushes quantisation noise up in frequency; only T5838 publishes what that
does above 20 kHz.

T5838 at 4.8 MHz, ultrasonic mode (Figure 10, plot), noise per 5 kHz band = 80 dB SPL - SNR:

| Band centre, kHz | 22.5 | 27.5 | 32.5 | 37.5 | 42.5 | 47.5 | 52.5 |
|---|---|---|---|---|---|---|---|
| Noise, dB SPL | 12.5 | 11 | 11.5 | 14.5 | 21.5 | 29 | 40.5 |

Knowles publishes noise density to 20 kHz only. In SPH0655's low-power mode (768 kHz clock,
Figure 12) the rise starts near 6 kHz: +8 dB at 10 kHz, +15 at 13, +22 at 16. If normal mode
shapes alike, scaled by the clock **(inferred, rough: different mode, T5838 is far worse)**:

| Clock | 40 kHz | 80 kHz | 100 kHz |
|---|---|---|---|
| 4.8 MHz | about at the floor | about +15 dB | about +22 dB |
| 3.072 MHz | about +8 dB | about +40 dB | off the plot |

- **Run at 4.8 MHz.** This also rules out the IM69D / IM70D parts (3.3-3.4 MHz) for the upper band.
- Decimate by 20 to 240 kS/s (or 24 to 200 kS/s, which leaves no transition band at 100 kHz).
  CIC of order 5 or more, then FIR **(inferred: one above a 4th or 5th order modulator)**.
- Expect full sensitivity to about 40-50 kHz, degraded to 80, and 80-100 kHz usable only for
  loud sources until measured. 200 mics add up to 23 dB of array gain against uncorrelated noise.
- LU4H at 40-80 kHz is 3-12 dB more sensitive than SPH0655 except near 36 kHz; whether that is
  less noise in SPL terms is unknown.

## Package, supply, data sharing
All are bottom port, two per data line. Bottom port: mics on the back, a hole in the PCB per mic.

| Part | Size, mm | Pads | Supply, V | Current at 4.8 MHz, typ | PCB hole |
|---|---|---|---|---|---|
| SPH0655LM4H-1 | 3.5 x 2.65 x 0.98 | 5 | 1.65-3.6 | 1.85 mA | 0.6-1.0 mm |
| SPH6855LM4H-1 | 3.5 x 2.65 x 0.98 | 5, same | 1.65-3.6 | 1.85 mA | 0.6-1.0 mm |
| SPH0641LU4H-1 | 3.5 x 2.65 x 0.98 | 5, same | 1.62-3.6 | 0.85 mA at 3.072 | see drawing |
| SPH0641LM4H-1 | 3.5 x 2.65 x 0.98 | 5, same | 1.6-3.6 | 1.15 mA (plot) | 0.6-1.0 mm |
| IM73D122 / IM72D128 | 4 x 3 x 1.2 | 5, own order | 1.62-3.6 | 0.90 mA | 0.8 mm |
| T5838 | 3.5 x 2.65 x 0.98 | 7 | 1.62-1.98 | 0.50 mA | 0.5-1.0 mm |

Pin pitch: see each datasheet's land pattern (Knowles pads 0.725 x 0.522 mm). The CRY8124's
6.3 mm minimum mic spacing leaves room for any of these.

## Price and stock, 2026-12-23
USD each. SPH6855 queried 2026-12-24, the rest 2026-12-23. LCSC code and JLCPCB parts search (all "extended" parts); Digi-Key product pages.

| Part | LCSC | LCSC stock | 100+ | 1000+ | 200 pcs | Digi-Key 100+ (stock) | Status at Digi-Key |
|---|---|---|---|---|---|---|---|
| SPH0655LM4H-1-8 | C22376158 | 2605 (lcsc.com: 1843) | 0.475 | 0.412 | 95 | 1.21 (11,122) | Active |
| SPH6855LM4H-1 | C49322752 | **0** | - | - | - | 1.44; 250+: 1.36 (5,457); about 288 for 200 | Active, 14 weeks |
| SPH0641LU4H-1 | C2879853 | 2133 | 2.19 | 1.99 | 437 | 2.18 (52,805) | Active (1) |
| SPH0641LM4H-1 | C497724 | 4043 | 0.575 | 0.492 | 115 | not carried (2) | "Active" |
| IM73D122V01 | C5563886 | 4027 | 1.62 | 1.46 | 324 | 1.61 (38,560) | Active, 30 weeks |
| IM72D128V01 | C5119248 | 2143 | 2.05 | 1.87 | 410 | not checked | not checked |
| T5838 | C7230692 | **1** | 2.08 | - | - | about 1.44 (3) | Active (3) |
| IM69D128S | C6276231 | 441 | 1.74 | 1.55 | 347 | not checked | |
| IM70D122 | C6061785 | 236 | 1.42 | - | 284 | not checked | |
| IM67D128B | C52052929 | 32 | 1.00 | 0.90 | - | not checked | |
| IMP23ABSU | C3171746 | 152 | 4.51 | - | - | not checked | |

- "-8" is Knowles' 13 in reel suffix (5,900 per reel); C5199154 without it has no stock.
- (1) A Mouser page showed "not recommended for new designs" in a search summary: **unverified**.
- (2) Page 5052769; another Digi-Key listing had about 1,540 (search summary).
- (3) Search summary of a regional Digi-Key page, not the page itself.
- **Mouser: not obtained** (site did not answer).
- LCSC covers 1000 pieces (five builds of 200) of the first choice, the drop-ins and the two
  IM7x parts, but not of T5838 or the parts listed below it.

## Dropped

| Part | Why |
|---|---|
| ICS-41352 | obsolete (Digi-Key); claimed 85 kHz |
| ICS-41350, T3902 | response plotted to 20 kHz; ICS-41350 claims "up to 40 kHz"; dearer than SPH0655 |
| IMP34DT05, MP34DT05-A, MP23DB01HP | clock to 3.25 / 3.072 MHz, response plotted to 20 kHz or less |
| IM69D130, IM67D130A | no ultrasonic curve, 3.3 MHz |
| SPK0641HT4H-1 | top port, curve to 20 kHz or less |
| SPH0644LM4H-1 | no LCSC stock |
| SPH6855LM4H-1 | falls to -3 dB at 40 kHz and -8.5 at 55; no LCSC stock; 3x the price of SPH0655 |
| SPH6655LM4H-1 | automotive, not at LCSC, about $1.44 at Digi-Key, resonance 24 kHz |
| T5848, ICS-43434, ZTS6672 | I2S/TDM |
| MEMSensing MSM261DHP006, Zilltek ZTS6577 | up to 4.8 MHz and cheap, nothing published above 20 kHz |
| LinkMems, Goertek (LCSC stock) | no ultrasonic data looked for beyond the listing: **not checked** |
| AAC | nothing looked at |

## Measure before buying 200
Buy 10-20 SPH0655 and 5-10 each of LU4H, LM4H, IM72D128 or IM73D122. A small FPGA board, an
ultrasonic source and a calibrated 1/8 or 1/4 inch mic as reference.

1. **Spread at resonance** (decides the choice): gain and phase of every sample against the
   reference, 20-50 kHz in fine steps; f0 and Q per unit; again after reflow and at 0 and 40 C.
   Pass if one stored per-mic correction holds phase within about 10 deg **(our suggestion)**.
2. **Response through the real PCB port** with plate, gasket and any dust mesh: see "The port
   through the board". TDK says its audio response ignores the port; ours will not.
3. **Noise density to 100 kHz** at 4.8 and 3.072 MHz, in a quiet box; idle tones.
4. **Smallest detectable tone at 40, 80, 100 kHz** against the reference's SPL.
5. Clipping level at resonance.
6. Scope a shared data line at 4.8 MHz with the real trace length, both mics: time to valid and
   hold after the next edge ("PDM timing").
7. Off-axis response to 60 degrees at 40 and 80 kHz (not published).
