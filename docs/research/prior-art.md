# Prior art: what to reuse

> **A dated record.** Search for open projects, methods and patents, 23 December 2026. **What became of it:** The choice
> of method and many lessons came from here. The patents were listed, not judged. Not kept up.

Searched 2026-12-23. Not exhaustive: web search (US index) plus shallow clones; no code was run.

Tags: **[repo]** read in the cloned repository; **[doc]** read in the page or PDF; **[search]** seen
only in a search result summary, unverified; **(inferred)** our arithmetic or reading.
"Last" = last commit date. [..] refers to "Sources" at the end.

**Bottom line:** nothing open reaches all of 200 mics, 100 kHz and on-device beamforming. The pieces
exist separately: ultrasonic PDM capture at 64 channels, raw-PDM capture at 192, mature offline
beamforming.

## 1. Builds

### Overview
| Build | Mics | Geometry | FPGA / host, link | Band | Frame rate | Last |
|---|---|---|---|---|---|---|
| SonicCam-64 [sc] | 64 SPH0641LM4H-1 PDM | Vogel spiral, 146 mm | Cyclone IV EP4CE10 / PC, Android; USB 2.0 | to 48 kHz (claimed) | ~20 fps (claimed) | 2026-12-21 |
| Ben Wang array [bw] | 192 PDM, MSM261D4030H1CPM | 24 arms x 8, r 35-600 mm | ECP5-25F (Colorlight i5) / GPU; GbE | ~10 kHz | not stated | 2023-02-26 |
| jduanen [jd] | 96 IM72D128 PDM (design) | Underbrink 12x8, 300 mm | XC7A200T / host; GbE (also 5-FPGA, USB) | to 8 kHz | not built | 2026-11-18 |
| Sesenta [se] | 60/tile, SPH0641LU4H-1 | tileable lattice | XC7Z020 | ultrasonic mics | not stated | 2026-11-23 |
| acoustic-warfare [aw] | 4 x 64 ICS-52000 TDM | 8x8 grids | Zybo Z7-20 / PC; UDP | audio, 48.8 kS/s | not checked | 2025-07-06 |
| Pyramic [py] | 48 analog MEMS + ADC | 6 movable bars of 8 | DE1-SoC | audio | not checked | 2021-08-13 |
| fpga_doa [doa] | 16 PDM (part not established) | lines of 4 | ECP5-25F; UDP | audio | capture only | 2026-11-15 |
| hanappu3 [hp] | 8 SPH0641LU4H-1 | ring ~60 mm | STM32H7 DFSDM / PC | ultrasonic | not checked | 2026-11-29 |
| AC-16 [ac16] | 16 ICS-43434 I2S | two rings, r 25/50 mm | Zynq-7020, HDMI touch, on device | audio | not checked | 2026-11-04 |
| HiRIS (paper) [hi] | 1024 SPH0641LU4H-1 | 32x32 grid | 33 x STM32F429; USB | 25-100 kHz | offline | 2024-02 |
| eRTIS (paper) [er] | up to 32 SPH0641LU4H-1 | irregular | STM32F429 + Jetson | 20-80 kHz | not checked | 2025-09 |
| LeakCam600 (closed) [en] | 64 | - | Zynq UltraScale+ (Enclustra XU5) | ultrasound | ~15 fps target | - |

### What is published, and licence
| Build | Published [repo] | Licence |
|---|---|---|
| SonicCam-64 | KiCad, Gerbers, BOM, CPL, CAD, Verilog + bitstream, RP2040 fw, PC + Android apps | **none found** (all rights reserved by default) |
| Ben Wang | KiCad (arm, hub), mech; LiteX gateware; Rust/Triton host, calibration | gateware BSD-2 file (names the upstream author); hardware, host: none found |
| jduanen | KiCad, Gerbers, verified Verilog with testbenches, simulation notebooks | MIT |
| Sesenta | KiCad (array, controller), JLC files; no gateware found | CERN-OHL v2 + GPL-3 per project page [se-h]; no licence file in repo |
| acoustic-warfare | VHDL + testbenches, PS code, PC beamformer, report | MIT (FPGA, zybo-rt-sampler) |
| Pyramic | Altium, FPGA, HPS code | MIT (software), CC BY-SA 4.0 (hardware) |
| fpga_doa | LiteX design, bitstream, host receiver | none selected |
| hanappu3 | firmware, sim, tools, notes (Japanese) | MIT |
| AC-16 | HDL, PetaLinux, boot image, report | MIT for own work; derived from [wz], which has none |
| HiRIS, eRTIS | papers only, no repository found | - |

### Lessons (what went wrong first)
| From | Lesson |
|---|---|
| Ben Wang [bw] | Only about 50 % of arm boards worked first time, mostly clock-line shorts. They suggest clock series resistors to speed up fault finding, and a better panel and stencil for yield. Dead mics are masked in software. |
| Ben Wang [bw] | Mechanics flexed; final is MDF and zip ties. Wall reflections disturbed calibration (added foam). |
| Ben Wang [bw] | No decimation on the FPGA: 192 raw PDM streams = ~715 Mbit/s. Our 208 at 4.8 MHz would be ~1 Gbit/s raw: does not fit GbE, decimate in the FPGA (inferred). |
| SonicCam [sc] | PDM data is valid up to 100 ns after the clock edge. Their ~63 ns margin at 3.072 MHz assumes latching at the next edge; the gateware latches at 101.7 ns, about 2 ns gross, with the PDM pins unconstrained. At 4.8 MHz next-edge latching leaves ~4 ns before delays. Design the sample instant and constrain it ([review](soniccam-review.md)). |
| SonicCam [sc] | 64 ch at 96 kS/s x 16 bit = 12.7 MB/s already; FT232H tops at 40 MB/s. ~3x our mic count at 2x the rate is ~80 MB/s (inferred). |
| SonicCam [sc] | Clock tree: one 1:8 buffer, 33 ohm per branch. Solid ground plane, parts on one side only. |
| SonicCam [sc] | 40 kHz PSF: highest sidelobe only -8.5 dB (their simulation). It is this layout's first ring, not a law of 64 mics ([review](soniccam-review.md)). |
| SonicCam [sc] | No per-mic gain/phase calibration seen in the host code, only a camera homography. |
| jduanen [jd] | CIC/FIR for 24 channels did not fit an XC7S25; 96 channels use 43.5 % LUT and 96 DSP48 of an XC7A200T (routed, 48 kS/s). |
| jduanen [jd] | 96 mics + clock tree draw ~185 mA typ at 3.3 V; a SOT-23 LDO from 5 V was not enough. Buck pre-regulator, separate LDOs for mics and clock tree. |
| jduanen [jd] | One TCXO for all boards. Multi-FPGA variant was abandoned for one large FPGA (cross-board sample alignment). |
| acoustic-warfare [aw] | AXI4-Lite PL-to-PS moved only ~1.5 arrays; needed AXI4 bursts. Longer cables broke sampling delay; they want automatic per-input delay calibration. |
| HiRIS [hi] | 1024 mics: 65 W, up to 80 C, needed a copper slab. One USB device per node; 3.55 s capture depth. Uncalibrated mic phase makes the measured PSF differ from simulation. |
| Sesenta [se-h] | FPGA PLL could not make 2.4 MHz; used a counter divider. |
| Duffy, CMU, 96 mics [had] | Assembly and debugging dominated; spacing limited it to ~10-15 kHz. |
| fpga_doa [doa] | Keep a packet loss map; their build allows timing failures (`--timing-allow-fail`). |

Also seen: [wz] Zynq acoustic camera (Chinese, no licence), [loud] MIT LOUD (2004, 1020 mics, TDM
chains of two-mic boards). No Chinese oshwhub/Gitee acoustic camera surfaced in search; those sites
were not searched directly.

## 2. Software and algorithms

### Libraries
| Library | Licence | Real time? | Use to us |
|---|---|---|---|
| Acoular [aco] | BSD-3 | Offline pipeline, numba; not an embedded engine | **Reference implementation**: DAS, functional, Capon, MUSIC, DAMAS, CLEAN-SC, CMF, geometry XML, calibration application |
| SpectAcoular [spa] | BSD-3 | Has live sound-device apps | Bench UI for prototypes |
| AcouPipe [acp] | BSD-3-style | No | Synthetic data for training |
| pyroomacoustics [pra] | MIT | No | Room and array simulation |
| ODAS [odas] | MIT, C | Yes, on embedded CPUs | Sound source tracking, not imaging |
| acosolo [aso] | GPL-3 | No | Sparse and gridless methods |
| Cosys Acoustic Imaging Toolbox [cos] | **CC BY-NC-ND 4.0** | CUDA | Read, do not reuse |
| mic_host Triton kernels [bw] | none found | GPU, interactive | Read only |

List of further tools: [bft].

### Algorithms for real-time maps
| Who | Algorithm | Note |
|---|---|---|
| CS Instruments LeakCam600 [en] | Functional beamforming, v = 32 | on FPGA; CPU NEON for the rest, GPU for overlay; ~80 % of logic used |
| SonicCam-64 [sc] | Functional beamforming (Dougherty), eigen-cleaned | Android: top 4 eigenpairs, 16 bins; PC: up to 8, 20 bins. Noise floor from non-dominant eigenvalues; coherence + level squelch |
| jduanen [jd] | DAS, MVDR, MUSIC, CLEAN-SC compared | 16 mics on PC: ~22 ms per frame for DAS; CLEAN-SC 20 iterations ~85 ms |
| HiRIS [hi] | MVDR with spatial smoothing | needs a regular grid |
| Cosys [dmas] | DMAS + coherence factor | 1000 directions on Jetson Orin Nano: DAS 66 ms, DMAS5-CF 719 ms |
| CRY8124, Fluke, FLIR | not published | |

(inferred) With only K snapshots per frame the cross-spectral matrix has rank <= K. Functional
beamforming then needs the K x K Gram matrix or a few dominant eigenpairs, not a 200 x 200
eigendecomposition: cost about K times delay-and-sum. SonicCam's native C code does a truncated
version (`android/jni/soniccam_native.c`, read for its structure only).

### Gas leak rate
| Fact | Source |
|---|---|
| Level depends on orifice size and shape, pressure, gas, angle, distance; no unique flow-to-SPL law | [wn] [frq] |
| Symmetric leaks: little variation around them; level varies strongly with angle for others. Includes distance and length correction factors | [wn] [doc] |
| Fluke method: classify leak type (hose, open end, quick connect, thread), one regression per type from semi-anechoic lab data, output a 0-10 index. No accuracy stated | [frq] [doc] |
| Inputs on CRY8124: gas, pressure, fitting type, distance (auto below 3 m) | [docs/research/CRY8124.md](CRY8124.md) |
| Lab studies: uncertainty above +-50 %, order of magnitude only | [search], [pmc-q] |
| A Fluke ii900 read far below a 36 CFM reference leak in one test | [aeer] [doc], single weak study |
| No vendor read publishes an error bound; no standard for imager quantification found | [search] |

Broadband matters: at 6 bar an open 1/4 inch orifice is louder in the audible band than at 35-45 kHz,
and larger flows add energy above 50 kHz [frq].

### PRPD and mains phase
| Fact | Source |
|---|---|
| CRY8124: user types 50/60 Hz; no phase input mentioned | [docs/research/CRY8124.md](CRY8124.md) |
| Acoustic-only PRPD has no absolute phase or polarity; positive and negative corona cannot be told apart. Hertzinno: fold at the typed frequency, then shift phase to best match a reference distribution (or use a shift-invariant classifier) | [hz] [doc], vendor blog |
| A paper reconstructs PRPD from airborne ultrasound alone and checks it against charge-calibrated HFCT | [ieee-pd] [search]; paywalled |
| Contact PD instruments sell a wireless mains phase reference | [ea] [search] |
| Fluke engineer's white paper: surface discharge is best seen at about 30-50 kHz; phase is "inferred" | [fpd] [doc] |
| Public PRPD image set (corona, surface, internal; ~945+ images) is from electrical measurement on generators, not acoustic | [search], [prpd-gh] |

(inferred) A typed 50 Hz is not enough: grids drift by tens of mHz, and 0.05 Hz turns the pattern
18 deg every second. Estimate the frequency from the pulse train itself, or add a pickup (photodiode
on mains lighting, or electric-field antenna). No open design with either was found. No open
acoustic PD dataset was found either: we would have to record one.

### Calibrating gain, phase, position
| Method | Result | Source |
|---|---|---|
| Speaker playing white noise, moved by hand; all-pairs cross-correlation; gradient descent on source path, mic positions, speed of sound; penalties on position drift and source jerk | Positions end up ~1 mm mean, 5 mm max from the **design**: the size of the correction, not a measured accuracy ([review](soniccam-review.md)) | [bw] [doc] [repo] `cal_model.py` |
| 8384 SPH0641LM4H-1 compared at 1 kHz | 95 % within ~+-0.39 dB, +-0.82 deg | [wij] [search] |
| Reference mic + MEMS ultrasound source, pressure-field phase match (7200-ch array) | details deferred to a later paper | [dlr] [doc] |
| Source + IR LED box that the camera sees and hears, to calibrate overlay | patent US20230052098A1 (section 4) | |
| Distributed nodes located with HTC Vive lighthouses | different problem | [wsc] |

(inferred) On a rigid PCB, positions are known better than 0.1 mm; calibrate complex gain per mic
**per frequency** (port resonance and unit spread above 20 kHz), not positions. The 1 kHz spread says
nothing about 25-100 kHz, and no ultrasonic spread data was found: measure it early.

## 3. Mechanics and acoustics

| Finding | Source |
|---|---|
| eRTIS puts a Gore protective mesh over its mics: measured spectra with and without show practically no attenuation up to 80 kHz (their fig. 5). Part number not given | [er] [doc] |
| eRTIS front: component-free face, mics bottom-ported through the PCB, seals + mesh, anodised Al case | [er] [doc], [hi] |
| ST: in ultrasound keep the path from free field to port as short as possible; they recommend 250 um flex over a thick board; resonance ~30 kHz flex, ~15 kHz standard board (IMP23ABSU) | [st-u] [doc] |
| Port + cavity is a Helmholtz resonator; longer or narrower paths move the peak down | [st-g] [doc], [kn] |
| InvenSense: PCB hole down to 0.25 mm does not matter (audio band) | [ai] [search] |
| Do not plate the acoustic hole (solder wicks in) | [kn-g] [search] |
| Never ultrasonic-clean or air-blow mic ports | [sc] [repo] |
| SonicCam: 0.6 mm hole in 1.6 mm PCB, optional 0.5 mm foam gasket, 5 mm baffle; offers an open-front case to avoid waveguide effects. Effect on response **not measured** | [sc] [repo] |
| AudioMoth users: ~14 dB loss at 40 kHz through a home-made weatherproof box | [am] [search], forum, tiny sample |
| Gore and Nitto vent data found is audio band only | [search] |

(inferred) 1.6 mm PCB + 0.6 mm hole + front volume puts a resonance inside 2-100 kHz. Make a mic test
coupon the first board: PCB thickness, hole size, gasket, mesh, swept to 100 kHz against a reference.
IP54 then comes from a front mesh or membrane bonded as close to the board as possible.

## 4. Patents (reading list, not legal advice; no conclusions drawn)

Status is what Google Patents showed on 2026-12-23; "not checked" = only the search listing was seen
(it began refusing requests). Titles/descriptions shortened.

| Number | Owner | Status shown | What it covers |
|---|---|---|---|
| US11099075B2 | Fluke | active | acoustic imaging with distance-based focus / parallax correction |
| US11209306B2 | Fluke | active | portable acoustic imager that extracts and analyses acoustic parameters |
| US11762089B2 | Fluke | active | acoustic imager with audio feedback |
| US10587970B2 | Noiseless Acoustics | active | handheld acoustic camera, touch screen, overlay (the FLIR Si line's partner) |
| US20230052098A1 | Noiseless Acoustics | granted (family) | external calibrator with sound source and IR LED |
| US11428599B2 | Distran | active | leak testing of an enclosure: ultrasound emitter inside, array + camera outside |
| US12306069B2 | Distran | not checked | detection with regions of interest (EP4145100A1: granted) |
| US20210080340A1 | Distran | not checked | determining an acoustic detector's sensitivity |
| WO2015101915A2 | Distran | not checked | acoustic transducer array device |
| US12158396B2 | Prosaris | active | ultrasonic leak location with multiple arrays and a mobile device |
| CN112017688B | CRYSOUND (兆华电子) | not checked | an acoustic imaging method |
| CN114994607A | CRYSOUND | not checked | acoustic imaging with zoom |
| CN114964650A | CRYSOUND | not checked | gas leak alarm from acoustic imaging |
| CN114741652A | CRYSOUND | not checked | deconvolution high-resolution acoustic imaging |
| CN114624689B | CRYSOUND | not checked | distance to the source by acoustic focusing |
| CN114859194B, CN111736050B | CRYSOUND | not checked | non-contact partial discharge detection / evaluation |
| CN115604628A | CRYSOUND | not checked | filter calibration from frequency response |
| EP2227679B1 | SDT | not checked | handheld data collector/analyser (not an imager) |
| EP1599708B1 | GFaI (inventors Heinz et al.) | expired | acoustic map over a reference photo: the basic overlay |
| US5979239A | NASA | expired | ultrasonic leak imaging system with video camera |

None found for Hikmicro or FLIR itself by name: the searches were shallow, not evidence of absence.

## 5. Name check

What exists, not a trademark opinion. PyPI and npm: exact name. GitHub: repositories with the word in
the name (API count). Domains: whether DNS resolves (a name without DNS may still be registered).

| Name | PyPI / npm | GitHub | Domains resolving | Products and companies nearby | Crowding |
|---|---|---|---|---|---|
| Noctule | free / free | 33, small; one Uniden radio scanner logger | com, dev, net | no audio or test product found; a bat species, so common in bat-detector text | low |
| Tyto | taken / taken | 529 | com, io, org, net | TytoCare (handheld medical camera + stethoscope), Tyto Robotics (test stands), ai-coustics "Tyto" audio model | **high**, overlaps audio, imaging, test |
| Earshot | taken (voice activity detector) / free | 427, incl. a 7.7k-star sound-effects tool and the VAD | com, dev, org, net | several audio apps (podcast, transcription, headset control) | **high**, all audio |
| Hisscope | free / free | 0 | none | nothing found (nearest: hearScope otoscope) | **none** |
| whisper-cam | free / free | 57 by search, none exact-relevant; "whispercam": 4 | whispercam.com only | a GameMaker library, a software camera tool; "Whisper" reads as OpenAI's speech model (inferred) | low, but misleading |

**Hisscope** is clearly the emptiest; no need for more. If a spare is wanted:

| Spare | PyPI / npm | GitHub | Domains resolving |
|---|---|---|---|
| Hisscam | free / free | 0 | none |
| Hissight | free / free | 0 | com |
| Sonowl | free / free | 0 | com |

## What we should reuse (by value)

1. **SonicCam-64's microphone board and bring-up hooks** [sc]: mic footprint, decoupling, clock
   tree, frame counter, test pattern, mic toggle mask, time-multiplexed CIC, functional beamforming
   with eigen cleaning. Not its PDM capture timing, edge assignment or decimator: the published
   gateware swaps the mics of every data line and its tests did not see it
   ([review](soniccam-review.md)). No licence: learn from it, do not copy files; ask the author
   for one.
2. **Acoular** [aco] (BSD-3) as the reference for every on-device algorithm, and its geometry XML as
   our array format. Simulate the array and PSF with it before layout.
3. **Functional beamforming** [en] [sc] as the first real-time map beyond delay-and-sum: a commercial
   leak camera and an open build both use it.
4. **Ben Wang's self-calibration** [bw] (reimplement; host code has no licence), extended to complex
   gain per frequency band. Also their LiteX/ECP5 gateware (BSD-2) if a small open FPGA flow matters.
5. **jduanen's MIT Verilog** [jd]: PDM sampler, CIC + FIR, packetiser, testbenches; its resource
   numbers size our FPGA: ~208/96 x 2 (sample rate) means multiplier time-sharing or a bigger part
   (inferred).
6. **Gore-type front mesh, component-free face, short acoustic path** [er] [st-u], verified on our
   own coupon.
7. **acoustic-warfare's** (MIT) Zynq PL-to-PS DMA and simulated-array test bench [aw].
8. **Leak estimate**: copy the CRY8124 input set and Fluke's per-leak-type regression [frq]; show a
   class or range, not a precise flow. Collect our own calibrated orifice data.
9. **PRPD**: fold at an estimated, not typed, mains frequency; offer a manual or shift-invariant
   phase; consider a cheap optical or E-field pickup.

## Not checked
- Full text of [ieee-pd], [wij], [pmc-q]; vendor manuals for how Fluke/FLIR/Hikmicro handle phase.
- Patent claims; patent status where marked; a proper database search per owner.
- Gateware of [se], [wz], [ac16] beyond the README; no synthesis or run of anything.
- Unread: MEMS-array leak localisation paper (PMC12116075); FPGA array theses seen in search.
- Infineon AN557 (acoustic design) refused fetching.
- Social handles, trademark registers, app stores for the names (beyond what search showed).

## Sources
Papers and PDFs kept in `.local/papers/prior-art/`. Clones in `~/.cache/checkouts/github.com/`.

- [sc] https://github.com/jlcjak/sonic_camera (ad686fb)
- [bw] https://benwang.dev/2023/02/26/Phased-Array-Microphone.html ;
  https://github.com/kingoflolz/mic_gateware , /mic_hardware , /mic_host
- [jd] https://github.com/jduanen/Acoustic-Camera (0447d13)
- [se] https://github.com/Iari-Lab/OpenAcousticCamera ;
  [se-h] https://hackaday.io/project/192750-sesenta-open-source-tileable-acoustic-camera
- [aw] https://github.com/acoustic-warfare/FPGA-sampling , /zybo-rt-sampler ; report
  https://github.com/acoustic-warfare/Beamforming/blob/main/Ljudkriget.pdf
- [py] https://github.com/LCAV/Pyramic
- [doa] https://github.com/cHrup3k/fpga_doa
- [hp] https://github.com/hanappu3/acoustic-camera
- [ac16] https://github.com/rk-3588/zynq-acoustic-visual-inspection
- [wz] https://github.com/wzwyz/ZYNQ-based-acoustic-camera
- [hi] https://arxiv.org/pdf/2402.13110
- [er] https://arxiv.org/pdf/2509.10029
- [en] https://www.enclustra.com/en/projects/real-time-acoustic-imaging-for-industrial-gas-leak-detection/
- [had] https://hackaday.com/2020/08/10/acoustic-camera-uses-many-many-microphones/
- [loud] https://groups.csail.mit.edu/cag/mic-array/papers/weinstein-TM642.pdf
- [aco] https://github.com/acoular/acoular ; [spa] https://github.com/acoular/spectacoular ;
  [acp] https://github.com/adku1173/acoupipe ; [pra] https://github.com/LCAV/pyroomacoustics
- [odas] https://github.com/introlab/odas ; [aso] https://github.com/gilleschardon/acosolo
- [cos] https://github.com/Cosys-Lab/Acoustic-Imaging-Toolbox ; [dmas] https://arxiv.org/pdf/2511.09165
- [bft] https://github.com/eac-ufsm/beamforming-tools
- [wn] https://acoustics.asn.au/conference_proceedings/AAS2008/papers/p36.pdf
- [frq] https://media.fluke.com/59fd1d6c-cae7-484c-b744-b106007618af_original%20file.pdf
- [pmc-q] https://www.sciencedirect.com/science/article/abs/pii/S0263224112001893
- [aeer] https://www.lidsen.com/journals/aeer/aeer-06-02-024
- [hz] https://hertzinno.com/blog-detail/why-hertzinno-acoustic-cameras-can-measure-prpd-from-hertzinno
- [ieee-pd] https://ieeexplore.ieee.org/document/11731817/
- [ea] https://eatechnology.com/australia/resources/blogs/high-voltage/pd-faq-phase-locking/
- [fpd] https://media.fluke.com/c28f78b1-513a-42e2-ad73-b106006eae53_original%20file.pdf (Chinese)
- [prpd-gh] https://github.com/emiresenov/PRPD-Classification
- [wij] https://research.tue.nl/en/publications/characterization-of-mems-microphone-sensitivity-and-phase-distrib/
- [dlr] https://arxiv.org/pdf/2405.03322 ; [wsc] https://arxiv.org/pdf/2506.19612
- [st-u] ST AN5522, https://www.st.com/resource/en/application_note/an5522-ultrasound-behavior-and-guidelines-of-analog-imp23absu-mems-microphone-stmicroelectronics.pdf
- [st-g] ST AN4427, https://www.st.com/resource/en/application_note/dm00103201-gasket-design-for-optimal-acoustic-performance-in-mems-microphones-stmicroelectronics.pdf
- [kn] Knowles SiSonic design guide,
  https://media.digikey.com/pdf/Data%20Sheets/Knowles%20Acoustics%20PDFs/SiSonic_Design_Guide.pdf ;
  [kn-g] same guide, hole-plating remark as summarised by search
- [ai] https://invensense.tdk.com/wp-content/uploads/2015/02/Recommendations-for-Mounting-and-Connecting-InvenSense-MEMS-Microphones.pdf
- [am] https://www.openacousticdevices.info/group/support-forum/discussion/ed9fc3fe-727b-456a-a91f-1080fcc5f977
- Patents: https://patents.google.com/patent/<number>
