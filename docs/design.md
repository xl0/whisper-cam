# Design: what the camera must do and how it is built

State on 2026-12-24. **No hardware exists and nothing is measured**; gateware and host software run
in simulation. This file holds the current state; where an older study disagrees, this wins.
"Proposed" = our working choice, not yet in `PLAN.md` "Decided".

Sources as [file §section]: **ref** = `CRY8124.md`, **arr** = `array.md`, **mic** =
`microphones.md`, **dev** = `device.md`, **host** = `host-options.md`, **fit** = `fpga-fit.md`,
**tile** = `tile-requirements.md`, **test** = `test-plan.md`, **gw** = `../gateware/README.md`,
**sw** = `../host/README.md`, **csv** = `array-208.csv`. "here" = computed for this file.

## Conclusions

- A handheld acoustic camera: 2-100 kHz array, video camera, sources drawn over the picture.
- One array board, 208 PDM microphone positions in a 132 mm disc, 128 fitted first. An ECP5-25F on
  it sends 16-bit 240 kS/s audio over gigabit Ethernet to a QCS6490 running Linux, which beamforms
  on its GPU. Power: an 18 V tool pack in an exchangeable dock, or USB-C; no charging in it.
- **Unknown until a microphone is measured: how weak a sound or leak it finds**, and whether
  anything above 80 kHz is usable.
- Short of the CRY8124 (on paper): 128 microphones not 208, smaller dimmer screen, run time on a
  2 Ah pack, no IP rating, several functions not designed.

## 1. Target specification

Status: **decided** (`PLAN.md`), **simulated**, **calculated**, **estimated**, **open**. The
CRY8124 column is its maker's claims; none is checked by us [ref].

| Item | Ours | CRY8124 | Reason for ours | Status |
|---|---|---|---|---|
| Microphones fitted | 128 first; 96 minimum, 64 bring-up | "200" (marketing; 208 seen) | beats its layout on tones to 60 kHz [arr §4] | decided |
| Microphone positions | 208, 132 mm, spacing >= 6.05 mm | 208, about 132 mm (our measure) | one board for all builds [arr §1] | layout simulated, proposed |
| Part | SPH0655LM4H-1, PDM | not published | 80 kHz curve, price [mic] | open: tile |
| Band | sampled flat to 100 kHz; map usable from about 5 kHz (81 deg beam at 2) | 2-100 kHz (setting range) | [arr §1] [fit "Filters"] | filters simulated; acoustics open above 20 |
| Live map bandwidth | about 10 kHz is enough; full band if the GPU allows | at most 20 kHz (teardown) | `PLAN.md`; [sw "Measured"] | decided / open |
| Field of view | map 94 x 76 deg; camera about 105-113 x 60-70 | camera 94 x 76; map not published | camera is 16:9, shorter than the map [dev §4] | estimated |
| Angular resolution, on axis | 15.9 / 4.0 / 1.6 deg at 10 / 40 / 100 kHz; 1.4 x wider at 45 deg | not published | 132 mm aperture [arr §4] | simulated |
| Dynamic range, plain map | strongest ghost at 45 deg: -17 dB at 10 kHz, -14.6 at 20-60, -11 at 80-100 | not published (slider 0.5-40 dB) | 128 of 208 [arr §4]; wide noise band -18.7 | simulated |
| Dynamic range, sharpened map | source 25 dB under another at >= 6 deg: level within 1.1 dB; none listed below -35 dB | not published | nu = 4 [sw "Sources"], 208 mics, no echoes | simulated |
| Weakest sound (B 2 kHz, 0.1 s) | -5.5 / -2.5 / 9.5 / 17 dB SPL at 20-35 / 50 / 80 / 100 kHz | "28-132 dB SPL", no frequency (marketing) | formula sound, **noise density assumed** [arr §8] | **open**: tile noise, reference mic |
| Weakest leak | open | 0.0022 L/min, 5.6 bar, 10 m; no orifice or band (marketing) | test with 10 and 5 um orifices [test "System"] | **open** |
| Loudest | about 115 dB SPL at 36 kHz; 132.5 at 1 kHz | 132 dB SPL | port resonance eats headroom [mic] | estimated |
| Direction accuracy | 0.5 deg rms or better (pass mark) | not published; sibling +-3 mm at 1 m | [test "System"] | open |
| Distance | focus auto 0.33 m to far; 50 dB SPL source at 1 m, 35 kHz, heard at about 25 m | 0.2-240 m (marketing) | [sw "Focus"] [arr §8] | focus simulated; range estimated |
| Frame rate | 25 maps/s; each focus distance 5 /s | not published (sibling: 25) | [sw "Focus"] | open: ARM CPU and GPU time |
| Latency, sound to screen | open; map window 40 ms, camera 80-130 ms glass to glass | not published | [dev §4] | open: host board |
| Video | 1080p30 USB camera, 120 deg diagonal (IMX291) | 13 MP, 120 deg diagonal | UVC needs no ISP driver [dev §4] | estimated, proposed |
| Screen | 8 in, 1280 x 800, 400 nit, touch; 1000 nit option | 8 in, 1920 x 1200, 600 nit | price, documented [dev §3] | estimated, proposed |
| Run time | 2.4 h on 2 Ah, 5.9 h on 5 Ah (13.0 W) | up to 5 h | common tool pack [dev §2] | estimated; optimistic, see risk 4 |
| Weight | 1.6 kg with 2 Ah, 1.85 with 5 Ah | 1.5 kg | [dev §6] | estimated |
| Size | about 230 x 182 x 65 mm plus grip and pack | 270 x 190 x 51 mm | screen and array set it [dev §6] | estimated |
| Dust, water, drop | splash and dust resistant; **no IP or drop claim** | IP54, 1.2 m drop | mesh, no membrane, printed case [dev §7] | open |
| Temperature | limited by the screen: 0-60 C (outdoor screen -20..70) | -20..+50 C | [dev §3]; host and pack not checked | open |
| Cost, one unit, no pack | $1,050 (128), $1,100 (208) | USD 17,500 (reseller snippet) | [dev §8] | estimated |

The reference also has, and we have **not designed**: leak-rate estimate, PRPD, audio monitoring,
off-screen source marks, 4-channel analog input, fill lights, GPS and mobile data; thermal is an
optional USB module [dev §9]. Software still missing: touch app, video recording, phone web page.

## 2. Block diagram

```mermaid
flowchart TD
  MIC["128 x SPH0655 (208 positions), 1.8 V"]
  BUF["13 x LMK1C1104 1:4 buffers, 1.8 V"]
  FPGA["ECP5 LFE5U-25F<br/>24 MHz osc, 96 MHz inside"]
  PHY["GbE PHY RTL8211FD (proposed)"]
  HOST["QCS6490: Radxa Dragon Q6A"]
  CAM["B0201 UVC camera"]
  LCD["8DP-CAPLCD screen"]
  PWR["carrier: protection, bucks, MCU"]
  SRC["18 V pack in dock, or USB-C PD 15 V, 30 W"]
  FPGA -->|"13 clocks, 4.8 MHz, 1.8 V"| BUF
  BUF -->|"52 nets of 4 mics"| MIC
  MIC -->|"PDM, 2 per line, 9.6 Mbit/s, 1.8 V"| FPGA
  FPGA <-->|"RGMII 125 MHz DDR, 2.5 V"| PHY
  PHY <-->|"GbE UDP, 527 Mbit/s at 128 mics"| HOST
  KEYS["key board and grip controls"]
  CAM <-->|"USB and its 5 V, MJPEG 1080p30"| HOST
  KEYS <-->|"USB keyboard"| HOST
  HOST -->|"HDMI 1280x800 60 Hz"| LCD
  LCD -->|"USB touch"| HOST
  SRC -->|"15-21 V"| PWR
  PWR -->|"12 V, 0.5 A typ, 1.15 A peak"| HOST
  PWR <-->|"UART, host on, JTAG"| HOST
  PWR -->|"5 V"| LCD
  PWR -->|"5 V, 2.2 V; LDOs on the array board"| FPGA
```

PDM falls back to 3.84 MHz (a gateware setting, same board). Samples are 240 kS/s x 16 bit per microphone: 492 Mbit/s
at 128 (527 on the wire, 48,000 packets/s), 799 at 208 (858, 80,000) [gw; 128 here].

## 3. Boards

| Board | On it | Notes |
|---|---|---|
| **Array** | 208 mic footprints, port holes; ECP5-25F (caBGA256), flash, 24 MHz; 13 clock buffers; 1.8 V LDO; PHY and jack | front face bare and flat, all parts behind; FPGA outside the disc; camera hole 15-16 mm |
| **Carrier** | fuse-to-rail protection, HUSB238 (USB-C PD), all bucks, INA226, STM32G031 | brand-neutral; behind the array; sound comes from the host's headphone jack |
| **Keys** | 15 soft keys round the screen, 2 knobs, STM32F072 as a USB keyboard; trigger and stick on a small grip board | quiet switches: clicks are ultrasound |
| **Host** | Dragon Q6A 8 GB (SBC, about 85 x 56 mm); later CM-Q64, when sold | mainline Linux; closed boot firmware accepted [host §3] |
| **Dock** | bought terminals, pack latch, fuse in the + lead; cell guard if the pack has taps | DeWalt first, if its contacts check out [dev §2]; printed part |

What to draw: [`array-board.md`](array-board.md), [`carrier-board.md`](carrier-board.md),
[`controls-board.md`](controls-board.md), [`power.md`](power.md).

- **Array, mechanics** (proposed): 1.0 mm board, 0.8 mm non-plated hole per microphone, ground ring
  opened to 1.2 mm [mic "Choice"]; 145 mm disc with the FPGA on a tab below, 172.5 mm tall; held at
  the rim and four inner points [dev §6].
  Front: 0.5 mm steel, 2.5 mm holes, 32 rayl mesh, 0.3 mm gasket [dev §7].
- **128 build**: rows of csv with `fit` <= 128: 64 data lines, 46 of the 52 clock nets, all 13
  buffers. The gateware does not read unfitted data lines; give each line a pull footprint. Per four microphones: a
  clock resistor and a removable supply link [`architecture-options.md` §7.3].
- **Connectors**: array to carrier: power, JTAG and the temperature sensor on one ribbon. The PHY
  sits next to the FPGA on the array board, so its 125 MHz bus crosses no connector; Ethernet goes to
  the host by cable. Carrier to host: 12 V into `J21`; UART, host on and JTAG to the 40-pin header.
  Host: USB camera, touch and keys, HDMI, RJ45. Dock to carrier: pack +, pack -, thermistor.

| Supply | From | Load, typical / peak | Basis |
|---|---|---|---|
| Pack 15-21 V | 5 A fuse, TPS26600 (2.23 A, off below 15.4 V) | 0.7 A / 1.5 A | 13.0 / 25 W [dev §2] |
| 12 V | TPS62933F, 3 A | 0.5 / 1.15 A | host 5 / 12 W, and over its USB the camera, 1 / 1.5 W |
| 5 V | TPS62933F, 3 A | screen 0.6 / 0.8 A (1000 nit: 1.5) | also feeds the small rails |
| 1.8 V mics, clocks | LDO from 2.2 V, on the array | 128: 0.24 / 0.26 A; 208: 0.39 / 0.42 A, plus buffers | 1.85 typ, 2 max mA each |
| 2.5 V, FPGA aux, RGMII | LDO on the array | 0.07 / 0.15 A | `power.md` 2 |
| 1.1 V core, 3.3 V | LDOs on the array, from 2.2 V and 5 V (`power.md` 2) | FPGA + PHY 1.0 / 1.3 W in all | [dev §2.1]; split open |

Noise rules: forced PWM everywhere, no Class 2 ceramic near microphones, no fan or buzzer, clean
power into the array, no USB on the array board [dev §5].

## 4. Interfaces

| Fixed now | Where |
|---|---|
| Stream and control packets, FPGA address `192.168.77.2`, UDP 5000 | [gw "Control packet", "Stream packets"]; `packet.h` |
| Microphone positions, builds, pairs (changes only for camera fit or tile results) | csv |
| **Channel table**: line, SELECT, clock net per position; ball, buffer and output per line | csv and `array-208-wiring.csv`, both made by `gateware/scripts/wiring.py` |
| Directions: +x right, +y up as the camera sees; csv is the front view, so x is mirrored | [sw "Conventions"] |
| Engine library: capture and beamforming, no screen code | `../host/src/engine/engine.h` |
| Recording `.wcr`, calibration CSV | [sw "Formats"] |
| Line = 8 x buffer + 2 x output + 0/1; csv `clock` = line // 2 = 4 x buffer + output. 13 buffers of 1:4, each over a patch at most 26 mm in radius | [gw "Board interface, array"] |
| A build of N reads the fitted lines in line order, port `i` = i-th of them, all 13 clocks driven: channel `2i` is its SELECT = VDD mic, `2i+1` the GND one. Same rule in constraints, `array.cpp`, `sim.py`; `run.py channels` compares them | [gw] |

**Not fixed:**
- Connector types, temperature sensor, MCU-to-host link, how the FPGA is
  reprogrammed in a closed case. PDM balls are a starting point (FPGA below the disc, banks 0, 1,
  6, 7 at 1.8 V; all supplies: [gw "Banks and their supplies"]): layout may move them, in `wiring.py`, then rerun it and the tests.

## 5. Risks, in order of what they would cost us

| # | Risk, and cost if true | Test that settles it | When |
|---|---|---|---|
| 1 | Port resonance, spread, noise above 20 kHz: model says 36 kHz can land at 19-33 with board and plate [mic]. Array respin, narrower band, another mic | tile questions 1-3, 5, 6, 8 [test] | tile |
| 2 | PDM timing: 0 ns at the next edge, 5 ns window with a worst-case mic at 4.8 MHz [mic]. Then 3.84 MHz (noisier) or one mic per line (new array) | scan the sample point; pass: 15 ns common window. **The tile runs at 3.3 V over a ribbon, the camera at 1.8 V**: repeat on the array | tile, then first array |
| 3 | Assembly yield of 208 bottom-port mics; 8 % faults seen elsewhere. Spares, rework, split boards | tile: 224 mics, pass 0-1 fault [test 7]; then 128-array | tile |
| 4 | QCS6490 GPU: full band needs 40-60 % **if** as efficient as a laptop GPU [sw]; CPU side unmeasured; the 5 W host budget assumed 10-20 % busy [host §6] [dev §2.1]. Narrower band, shorter run time, hotter case, or another host | `host/bench.py` on a Q6A with camera, screen, Ethernet: GPU share, CPU ms, wall power, 30 min | host board, now |
| 5 | Echoes: simulated (`../host/README.md` "Echoes"): fine for noise, ghosts for tones, merged with the source below about 4 deg. Not simulated: scattering, diffraction round the case, sound from behind | recordings near walls | tile |
| 6 | Screen backlight, LCD lines (51 kHz), UDP packets (70 kHz at 208; 48 at 128, here), USB charger in the band | screen and bucks next to a microphone board; switch each off [dev §5] | tile + bought screen |
| 7 | Front plate and mesh: no published loss at ultrasound; water in a port. Weaker protection than planned | tile stacks [dev §7] [test 6]. **The plates listed in [tile] omit the proposed 0.5 mm stack and mesh: add** | tile |
| 8 | Camera fit: hole 16 mm, first mics at radius 10; lens and holder sizes unpublished. Layout change | buy the camera, measure | now |
| 9 | No calibrated reference: no dB SPL, leak limit or rate | used 1/4 in mic, about $1500-1900 setup [test] | with tile |
| 10 | Q6A: DSI not needed, but Wi-Fi needed out-of-tree drivers [host §3]; phones need it | on the board | host board |

## 6. Order of work

**Neither board (now):**
- The channel table (section 4); unfitted-line handling; pinout checked by place and route.
- Echoes in the simulator; CPU time of the source list; video recording, app toolkit, web page.
- Buy a Colorlight i5 and Ethernet adapter: run the gateware on silicon without microphones.
- Buy camera and screen: measure lens, brightness, backlight PWM, touch.
- Power (`power.md`): the dock shape, its terminals and packs on the bench [dev §2.7].

**Host board (Dragon Q6A), no KiCad needed:** risks 4 and 10; 799 Mbit/s for an hour from a second
machine; latency; DDC brightness; 12 V input. Freeze host module, case and battery size after.

**32-microphone tile** (schematic complete in [tile]; drawing waits for KiCad work to resume): risks
1, 2, 3, 6, 7; microphone part, hole, board thickness, front, clock rate, band and sensitivity rows
of section 1, and 128 against 208. **The array board is not ordered before these.**

**After the array:** self-calibration with an air jet (0.11 rad rms simulated [test]), camera
alignment, system tests, then carrier integration and case. Charging in the camera: not now.
