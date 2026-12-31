# CRY8124: what is inside, from a teardown video

> **A dated record.** Notes from a teardown video of the reference, 23 and 24 December 2026. **What became of it:** It
> showed four microphones to a clock, a bare front and an RK3588, which we also have; its converter chips and its
> separate FPGA card we did not take over. Not kept up.

> Pictures (`img/`) are cropped frames of the video, which belongs to The Signal Path. Where they
> do not show, the timestamps lead to the same views.

Source: The Signal Path episode 350, Shahriar's review and teardown of a CRY8124 (43:30, 4K),
<https://youtu.be/kRz14Y0_JNc>. Teardown is [3:58][t238]-[16:25][t985], then accessories, GUI and tests.
Published specs: [`../CRY8124.md`](../CRY8124.md). Images are cropped video frames.

Confidence, kept strictly apart:

- **read**: the marking or silk is legible in a frame and names the part.
- **said**: only the narrator names it.
- **inferred**: our reasoning, a marking code, a package or a web match. Treat as a guess.

## Summary

- 208 digital (PDM) mics on one board, 26 8-channel PDM-to-TDM converters on the same board.
- A separate small FPGA board takes the PCM over two flat cables and feeds the host over a
  differential cable to a socket marked PCIe 2.1.
- Host is an RK3588 plug-in module (Android-like UI) on a main board with power and radios.
- Separate 4-channel analog front end (IEPE) on the array board, for accessory sensors.
- **Where beamforming runs is not shown.** FPGA is the narrator's view; the host is possible.

![all boards](img/all-boards.jpg)

Left to right [3:58][t238]: FPGA board with its three cables, camera on its flex, array board, main board
with the compute module beside its socket.

## Block diagram

Solid: seen on the boards. Dashed: inferred or unconfirmed.

```mermaid
flowchart TD
  MIC["208 PDM mics"] -->|"104 DAT, 52 CLK"| CONV["26x PDM to TDM<br/>(ADAU7118, said)"]
  CONV -->|"2x flat cable"| FPGA["FPGA PG2L50H<br/>+ 32 MB SPI flash"]
  AIN["4x analog in (IEPE)"] --> ADC["2x ESS stereo ADC"]
  ADC -.-> FPGA
  FPGA -->|"J10 PCIE2.1"| SOC["RK3588 module<br/>8 GB LPDDR4X?, 64 GB eMMC"]
  CAM["visible camera"] -->|"J9 MIPI"| SOC
  SOC -->|"J8 LCM, J7 TP"| LCD["display + touch"]
  TH["thermal module"] -.->|"USB-C J4"| SOC
  SOC --- RAD["Wi-Fi/BT, GNSS,<br/>4G/5G slot (empty)"]
  SOC -.- AUD["ES8388 codec, headphone"]
  PD["USB-C J5"] -.-> CHG["SC8886 charger"]
  BAT["2S battery, SMBus"] --- CHG
  CHG -.-> RAIL["buck rails"]
```

## Array board: CRY8120MA-05, 2024.6.11

![component side](img/array-board-component-side.jpg)

Function: mics, PDM capture and the analog front end. Black PCB [4:56][t296].

- Mics sit on the **rear** face (towards the inside of the case, inferred), with most other parts. Each has a
  plated hole through the board: bottom-port mics listening through the PCB [7:00][t420].
- The front face is bare inside a silk circle holding the 208 ports; 4 mounting holes inside the
  array, more at the corners [7:00][t420].
- Central D-shaped cut-out passes the camera [7:00][t420].
- Each mic has one capacitor (CLn / CRn). Designators UL1-UL104 and UR1-UR104, data nets
  DAT1-DAT104, shared clock nets CLKn [7:31][t451].
- Two mics share a data line (L/R stereo PDM); one clock serves two data lines, so four mics
  [7:16][t436], [10:21][t621].
- Converters ring the array, each close to its mics. This keeps PDM traces short [7:31][t451].
- CN1, CN2: two ~50-pin flat-cable sockets to the FPGA board [8:19][t499].
- A white ~10-pin connector at one edge; narrator: the analog signals enter here [8:27][t507] (said).
- Analog strip: 4 channels, two on each face, in silk outlines. Narrator suggests a shield cage
  may have covered it [8:49][t529]. No can is shown.
- U3 `CN5711` plus an unfilled 6-pin header: probably the fill-light LED driver (inferred) [8:19][t499].
- A white smear near the centre; narrator thinks a silk or manufacturing defect, maybe a reject
  unit [7:39][t459].
- Layer count: not shown. Narrator argues that keeping the FPGA's BGA off this board lets it use
  fewer layers and cost less [14:26][t866].

![port side](img/array-board-port-side.jpg)

![mics and converters](img/array-mics-converters.jpg)

![analog front end](img/analog-frontend.jpg)

### Mic port, sealing

- Seen: a plated through-hole per mic [7:00][t420]; a metal front disc with 208 countersunk holes, in a
  ring printed CRYSOUND [1:27][t87].
- Said: a solder ring around the port seals the mic to the PCB, as mic datasheets show [7:00][t420].
- Not seen: any gasket, membrane, mesh or foam between PCB and disc. The case is never shown
  being opened.

![front disc](img/front-disc.jpg)

## FPGA board: AUDIOCARD_PG2L50H_V1.4, 2024/09/20

![FPGA board](img/fpga-board-top.jpg)

Function: collects PCM from the converters, sends it to the host; possibly beamforms.

- Small green board, label `SN:20260422426 / V1.4.4(0x250606)` [14:20][t860].
- J9, J13: 50-pin flat cables to the array, printed "Dedicated FPC PCM transfer" [14:20][t860].
- A 40-pin flat cable printed "FPGA SIDE / Dedicated FPC 100ohm Diff" to main board J10,
  silk `PCIE2.1` [13:28][t808], [15:30][t930].
- JP3 JTAG; JP1, JP2 unfilled headers; 4 LEDs; fuse F1; TVS D1; ferrite beads on the array
  signals [13:28][t808].
- Underside: BGA decoupling and JTAG only [14:20][t860].
- **Shield fence soldered round the board on both faces**; the narrator had removed the cage
  [13:22][t802].

![FPGA underside](img/fpga-board-underside.jpg)

## Main board: CRY8120MB-04, 2024.12.03

![main board](img/main-board-connectors.jpg)

U-shaped, wrapping the compute module. No shield cans seen. PCB maker mark `TVS ... E356097`.

| Ref | Silk | What | Seen |
|---|---|---|---|
| J1 | GF-CORE | 314-pin MXM-style edge socket for the compute module | [15:01][t901] |
| J2 | 4G/5G | M.2, empty here; standoffs marked 4G_AREA, 5G_AREA | [15:01][t901] |
| J3 | WIFI | U.FL antenna | [15:30][t930] |
| J4 | USB2.0 | USB-C, top, accessories | [15:01][t901] |
| J5 | PWRIN/OUT OTG/DP | USB-C, side: power, data, video | [14:39][t879] |
| J6 | I/F | 20-pin board-to-board, destination unknown | [14:39][t879] |
| J7 | TP | touch panel flex | [14:39][t879] |
| J8 | LCM | 40-pin display flex | [15:30][t930] |
| J9 | MIPI CAMERA | 30-pin camera flex | [15:01][t901] |
| J10 | PCIE2.1 | 40-pin flex to FPGA board | [15:30][t930] |
| J11 | GPS | U.FL antenna | [15:30][t930] |
| J12 | DEBUG | TX RX GND | [16:00][t960] |
| J13 | BAT | VBAT VBAT GND GND SMBC SMBD DET: smart battery on SMBus | [14:39][t879] |
| J14 | MCU DEBUG | DIO CLK RST 3V3 GND: SWD for a small MCU | [15:01][t901] |
| J15 | SENSOR | GND 3V3 GND SCL SDA INT: I2C sensor | [15:01][t901] |
| SW1, SW4 | RST, RECOVERY | buttons | [15:01][t901] |
| C162 | | gold supercap, backup power (narrator: backup) | [16:00][t960] |

Back face: push-type card socket marked `SIM` (perhaps SIM + microSD), two `JK 300L` fuses, TVS,
passives [16:18][t978].

![power end](img/main-board-power-end.jpg)

![display and radio end](img/main-board-display-radio-end.jpg)

![back, card socket](img/main-board-back-card-socket.jpg)

## Compute module: GF-RK3588-CM-V1_01

![compute module](img/compute-module.jpg)

Card-edge module with 4 screw holes, plugged into J1: SoC, two LPDDR4X, eMMC, PMIC, crystal
[3:58][t238], [16:00][t960]. Buying it as a module removes the DDR layout from the main board.

## Mechanics, heat, stacking

- Large case (published 270 x 190 x 51 mm), two hand straps, grip cut-outs, no tripod thread; the narrator
  dislikes that and the U-shaped tripod adapter [2:21][t141].
- Heat: a finned block is built into the top face [1:13][t73], [3:08][t188]. How the SoC couples to it is not
  shown. No fan seen.
- Battery: swappable, behind a quarter-turn door [1:39][t99]. Label: GS2057DH, 7.20 V, 6600 mAh,
  47.52 Wh, charge 8.40 V 3.30 A, `2INR19/66-2` (2S2P cylindrical, inferred) [1:39][t99].
- Side, under a rubber flap: SIM, microSD, 3.5 mm, LED, USB-C [1:39][t99], [1:58][t118].
- Top, under flaps: USB-C (thermal module) and a round multi-pin connector (contact sensor)
  [2:42][t162].
- Stack order front to back, **inferred**: disc, array board, FPGA board, main board, display.

![top](img/top-heatsink-accessory-port.jpg)

![back and side](img/back-battery-side-ports.jpg)

## Parts

Conf is for the part identity. The marking column is what we could actually read.

### Array board

| Marking as read | Likely part | Function | Conf | Seen | Image |
|---|---|---|---|---|---|
| `Y70` / `#520`, 16-pad QFN, x26 | ADI ADAU7118 | 8-ch PDM to I2S/TDM, clocks mics | read [1] | [5:45][t345], [7:38][t458] | [marking][i-y70] |
| not legible, gold can, x208 | Syntiant (ex-Knowles) SPH6855LM4H-1 | PDM mic, bottom port | said, a guess [2] | [9:36][t576] | [mics][i-mic] |
| `ESS` logo, number not legible, x2 | ESS 32-bit stereo ADC | analog channels | said (ESS logo read) [3] | [7:39][t459], [8:19][t499] | [analog][i-ana] |
| `LM334 M` (National), x4 | LM334M | current source, likely IEPE bias | read; use inferred | [9:25][t565] | [analog][i-ana] |
| `KY5150 TI52M A70F/G`, SOIC-8, x4 | TI LP2951-50, 5 V LDO, by its [marking](../../datasheets/unknown-markings.md) | analog supplies (inferred) | read | [8:19][t499] | [analog][i-ana] |
| `2197 TI 46K` | TI OPA2197 | dual op amp | inferred [4] | [8:19][t499] | [analog][i-ana] |
| `CN5711 1933S` | Consonance CN5711 | LED current driver | read; use inferred [5] | [8:19][t499] | [analog][i-ana] |
| `100` inductor, SOT-23s, tantalums | 10 uH + regulators | analog supplies | inferred | [8:19][t499] | [analog][i-ana] |

1. The narrator names it and shows its datasheet ([10:53][t653]). Fits what is on the board: 16 pads, 4
   data lines and 2 clocks per chip, 26 x 8 = 208. `Y70` is its marking code in the
   datasheet's ordering guide (`../../datasheets/ADAU7118.md`).
2. The can measures about 3.5 x 2.7 mm on the frames, matching that part's 3.50 x 2.65 [6]. Many
   mics share this size.
3. 40-pin class QFN. ES9822PRO or ES9842PRO would fit [7]: weak.

The narrator guessed some converters serve only 6 mics ([6:31][t391]). Not so: 26 x 8 = 208 exactly.

### FPGA board

| Marking as read | Likely part | Function | Conf | Seen | Image |
|---|---|---|---|---|---|
| `PANGO PG2L50H 6IFBG484 UNSC2506` | Pango PG2L50H (Logos2), 23 mm BGA | FPGA | read | [13:28][t808] | [board][i-fpga] |
| `winbond 25Q256JVEQ 2546` | W25Q256JVEQ, 256 Mbit | SPI NOR, FPGA image. Narrator says EEPROM | read | [13:22][t802] | [board][i-fpga] |
| `54620 TI` | TI TPS54620, 6 A buck | core or I/O rail | inferred | [13:28][t808] | [board][i-fpga] |
| MPS logo, `3820` (U2, U4) | MPM3820 2 A buck module, by its [marking](../../datasheets/unknown-markings.md) | rails | read | [13:28][t808] | [board][i-fpga] |
| SOT23-5 (U32, U33) | LDOs | rails | inferred | [13:28][t808] | [board][i-fpga] |
| Y1, Y2 unmarked | oscillators | clocks | inferred | [13:28][t808] | [board][i-fpga] |
| `T300` | fuse | input protection | inferred | [13:28][t808] | [board][i-fpga] |

### Compute module

| Marking as read | Likely part | Function | Conf | Seen | Image |
|---|---|---|---|---|---|
| `Rockchip RK3588 SBFYA37NR 2452` | RK3588 | host SoC | read | [3:58][t238] | [chips][i-cmm] |
| `FORESEE FLXC2004G-N1`, x2 | LPDDR4X, 4 GB each | RAM | read; size inferred [8] | [3:58][t238] | [chips][i-cmm] |
| `SanDisk SDINBDA4-64G` | 64 GB eMMC | storage | read | [3:58][t238] | [chips][i-cmm] |
| `Rockchip RK8..` | RK806 | PMIC | inferred | [16:00][t960] | [module][i-cm] |

### Main board

| Marking as read | Likely part | Function | Conf | Seen | Image |
|---|---|---|---|---|---|
| `AP6256` | Ampak AP6256 | Wi-Fi 5 / BT module | read | [3:58][t238] | [radio][i-rad] |
| `ATGM336H` + QR (U14) | Zhongkewei ATGM336H | GNSS module | read | [15:30][t930] | [boards][i-all] |
| `SOUTHCHIP SC8886QDER` | SC8886 | buck-boost NVDC charger | read [9] | [14:39][t879] | [power][i-pwr] |
| `DTM4420` x4 + `2R2` | dual MOSFETs + inductor | charger power stage | inferred | [14:39][t879] | [power][i-pwr] |
| `311 BLA` small QFN (U34) | Hynetek HUSB311BLA | USB-C PD port control | inferred [10] | [14:39][t879] | [power][i-pwr] |
| `RT6365 GSP` x2 | Richtek RT6365GSP, 5 A buck | main rails | read [11] | [15:01][t901] | [main][i-main] |
| `82053 D31B4P` (U1) | Powlicon PL82053 buck, by its [marking](../../datasheets/unknown-markings.md) | rail | read [12] | [15:01][t901] | [main][i-main] |
| `4302` or `1302`, soft, SOT23-6 (U30, U35) | TI TPS54302 buck, by its [marking](../../datasheets/unknown-markings.md) | rails | inferred | [14:39][t879] | [power][i-pwr] |
| `ES 8388` | Everest ES8388 | audio codec, headphone | read | [14:39][t879] | [power][i-pwr] |
| `L233K.. GD ARM` (U33) | GigaDevice GD32L233 | housekeeping MCU | inferred | [15:01][t901] | [main][i-main] |
| `SD2058` | SD2058 | RTC | inferred | [16:00][t960] | [boards][i-all] |
| `IM706` | IM706 | supervisor / watchdog | inferred | [16:00][t960] | [boards][i-all] |
| `UM3232EESE` | RS-232 transceiver | debug UART | inferred | [16:00][t960] | [boards][i-all] |
| `UM3204UE` | 4-bit level shifter | logic levels | inferred | [15:01][t901] | [main][i-main] |
| `CHAL 5PEW`, `530H BET` | TVS | input protection | inferred | [14:39][t879] | [power][i-pwr] |

Camera module: on a black flex [3:58][t238]; no marking visible.

## Signal chain

1. **Mic**: digital PDM, two per data line on opposite clock edges [10:21][t621]. If the SPH6855 guess
   holds: 68 dB(A) SNR, 130 dB SPL overload, 1.1-4.8 MHz clock, resonance 24 kHz [9:36][t576]-[10:50][t650].
   So most of the 2-100 kHz band is far outside its flat audio response.
2. **Capture**: converter clocks its 8 mics, decimates, outputs PCM as TDM [5:45][t345], [10:43][t643].
3. **Sample rate**: not shown. The spectrogram axis ends at 96 kHz and the FFT at 100 kHz, so
   about 192-200 kS/s (inferred) [24:23][t1463], [33:40][t2020].
4. **Link budget** (inferred): 208 x 192 kS/s x 16 bit = 640 Mbit/s raw. One PCIe 2.x lane
   carries that easily, so the FPGA need not reduce the data at all.
5. **Beamforming**: not shown. Narrator: most likely FPGA, perhaps also FFT, an app processor
   being poorly suited [13:45][t825]-[14:10][t850]. For the FPGA being only a capture card: silk
   "AUDIOCARD", cable "PCM transfer", a mid-size part, raw data fits the link (all inferred).
6. **Host**: UI, overlay, recording, reports, radios. GUI looks Android [18:03][t1083].
7. **Display**: flex J8 and touch J7; panel not shown.
8. **Camera**: MIPI flex straight to the main board, through the array's centre [3:58][t238].
9. **Thermal**: external USB-C module, 640 x 512, manual focus [3:05][t185]-[3:51][t231].
10. **Analog**: 4 channels to the ESS ADCs; narrator: unrelated to the array, for accessories
    [8:27][t507]. How the ADC data reaches the FPGA is not traced (inferred: over CN1/CN2).
11. **Power**: USB-C PD into J5, SC8886 charger, 2S pack, bucks on the main board; FPGA board has
    its own regulators. IEPE needs a supply above the pack voltage, so a boost should exist
    somewhere (inferred, not found).
12. **Radios**: Wi-Fi/BT module, GNSS module, empty M.2 for a modem, two U.FL.

## The array

**208 mics, not 200. Layout matches the render.** Three independent checks:

- The built-in mic self test draws 208 dots, "Number of anomalies: 0" [18:43][t1123]. 205 are detected
  on one frame, the other 3 sit under the mouse cursor and show on another [18:47][t1127].
- Board designators: UL1-104 plus UR1-104 [7:31][t451]; 26 converters x 8 channels [6:08][t368].
- Geometry against [`cry8124-array-from-render.csv`](../../cry8124-array-from-render.csv):
  - GUI dots: all 208 match one-to-one, rms 0.07 mm, max 0.16 mm after scaling. The GUI view is
    mirrored in x (seen from behind) [18:43][t1123].
  - Board photo: 207 of 208 matched by a perspective fit, rms about 0.15 mm [3:58][t238].
- Size: from the same photo, using the 23 mm RK3588 and FPGA packages as a ruler, the array is
  about 125 mm against 131 mm from the render (inferred, +-5 %) [3:58][t238].
- The on-screen microscope scale bar disagrees with these by about 1.3x. Do not use it.

![mic self test](img/mic-selftest-208.jpg)

## Measured behaviour

Conditions: two bench speakers on an AWG (ch1, ch2), ordinary lab, not anechoic, distance "a few
metres" at most and never stated; screen captured over Wi-Fi with the PC software [25:08][t1508]. One
speaker is weaker (magnet damage) [28:12][t1692]. Nothing is quantified: no angle error, no frame rate.

| Test | Result | Seen |
|---|---|---|
| 4 kHz sine, wide band | poor, source placed wrongly | [26:16][t1576] |
| 4 kHz sine, narrowed band | much closer, still offset; about 40 dB SPL, threshold 20 | [26:40][t1600] |
| 4 kHz square, band at 20 kHz | 5th harmonic lands almost on the speaker | [27:30][t1650] |
| Both speakers, tones | both found, level difference visible | [28:12][t1692] |
| Noise, 10 and 30 kHz wide | auto frequency selection finds both | [29:21][t1761] |
| Noise 100 kHz wide, 100 mVrms each | weak one under 20 dB threshold; 150 mV matches them | [30:50][t1850] |
| Pan to edge of view | tracks; drops one now and then very near the edge | [31:56][t1916] |
| Focus circle | ignores sources outside it | [32:43][t1963] |
| One source AM gated 1, 2, 3 Hz | follows the gating, Steady off | [33:50][t2030] |
| Same at 4 Hz | looks continuous | [34:35][t2075] |
| Steady on | little visible difference | [34:57][t2097] |
| Multiport USB-C charger | DC/DC noise found, band about 22-36 kHz, about 12 dB | [40:16][t2416] |
| Compressed air leak at a tube tee | inaudible; found across the room in ~26-46 kHz | [41:25][t2485] |

- **Update rate**: FFT panel is very fast; narrator notes localisation is a separate, unstated
  rate [22:51][t1371]. The AM test only bounds how fast the picture changes, through a Wi-Fi view.
- **Resolution**: not measured. UI allows an analysis band at most 20 kHz wide [24:00][t1440]; no
  localisation below 2 kHz, and poor near it [23:38][t1418].
- **Multiple sources**: 1-5 or unlimited points [19:49][t1189]; two shown.
- **Ghosts**: reflections and fading with tones [25:53][t1553], [26:16][t1576]; occasional sound bouncing off
  the instrument itself [17:36][t1056]. No sidelobe test.
- **Artefacts**: the off-screen indicator showed things with no sound [21:43][t1303].
- **Distance**: designed for metres; the visible camera cannot focus close [39:08][t2348].

![4 kHz, offset spot](img/test-4khz-offset.jpg)

![two sources, one gated](img/test-two-sources-am.jpg)

![gas leak](img/test-gas-leak.jpg)

### GUI functions seen

- Scenes: general, partial discharge, gas, thermal, mechanical, valve [19:00][t1140].
- Points, palette, dynamic range slider 0.5-40 dB (3.0 shown) [20:07][t1207]; threshold -40..120 dB
  [31:17][t1877]; focus circle and blanking [20:53][t1253]; Steady, auto frequency,
  off-screen, monitor [21:21][t1281].
- Bandwidth 2-48 or 2-100 kHz [22:29][t1349].
- Pinnable panes: waveform, spectrum, spectrogram, PRPD, thermal, camera [24:23][t1463].
- Mic self test, checking each digital mic [18:29][t1109]; authorization management [18:43][t1123].

## Narrator: theory and criticism

Explanations:

- 200+ PDM mics straight into an FPGA needs too many wires; converters on the array fix that
  [5:21][t321]-[6:08][t368].
- Irregular spiral spreads sidelobes: less dynamic range, fewer false targets than a regular
  grid [11:29][t689]-[12:40][t760].
- Aperture sets the low-frequency limit [12:56][t776].
- Separate FPGA board keeps the big array board cheap [14:26][t866].
- A large aperture and wide band let you find a leak from far off and then close in [41:47][t2507].

Criticism:

- No tripod thread [2:21][t141].
- Visible camera could be better; they think newer hardware changed it [17:36][t1056].
- Active auto frequency band is invisible when the FFT pane is closed [29:43][t1783].
- Thermal: only side by side, no overlay with sound; views misaligned; narrower field
  [36:26][t2186]-[37:12][t2232].
- Alarm box hidden behind a UI bar [39:30][t2370]. Pane autoscaling inconsistent [33:50][t2030].

![thermal split view](img/thermal-split-view.jpg)

## What this means for our design

Judgement, not observation.

- **Copy the partition.** PDM stays on the array board, next to the mics; only TDM and power
  leave it. The fine-pitch FPGA and the host are separate, so each can be respun alone.
- **208 channels = 26 identical 8-ch cells**, each with two clocks. Lay out one and repeat.
- **Converters are a choice, not a need.** An FPGA with 104 spare inputs could take PDM directly;
  for 26 chips they buy short PDM runs, 26 data lines to the FPGA instead of 104, and no
  decimation logic in it. Decide after checking FPGA I/O and cost.
- **Check the converter clock limits first**: 100 kHz needs about 192 kS/s, which pins PDM rate,
  decimation and TDM slot width. 8 slots x 32 bit at 192 kHz is 49 MHz; a search result gives the
  ADAU7118 a 24.576 MHz BCLK maximum (confirmed: `../../datasheets/ADAU7118.md`), so 16-bit slots.
- **Mic choice is open.** Pick on measured response to 100 kHz, matching and phase, not on
  their guess.
- **Decide where to beamform before picking the FPGA.** Option A: FPGA only captures and streams
  raw PCM (about 80 MB/s), host GPU does the maths. Cheap to develop, raw recording for free.
  Option B: FPGA beamforms. Start with A, leave FPGA headroom.
- **Use a compute module.** Even a commercial vendor did.
- **Skip for a first version**: analog IEPE front end, 4G, GNSS, contact sensor.
- **Easy win over this product**: overlay thermal on acoustic with a calibrated alignment; show
  the chosen frequency band; add a tripod thread.
- **Plan early** what the video never shows: front seal, membrane, heat path, EMI shielding.

## Datasheets to fetch

In order. The first five decide the architecture.

| # | Part | Why |
|---|---|---|
| 1 | Analog Devices ADAU7118 | clock, decimation, TDM limits; marking code; alternatives |
| 2 | Syntiant SPH6855LM4H-1 | candidate mic: ultrasonic response, clock modes, port drawing |
| 3 | Pango PG2L50H (Logos2 DS04001) | resources, I/O count, PCIe: sizes our FPGA |
| 4 | Rockchip RK3588 | PCIe lanes, GPU/NPU, camera, display |
| 5 | An off-the-shelf RK3588 module exposing PCIe | what to buy; this one's maker is unknown |
| 6 | ESS ES9822PRO / ES9842PRO | only if we keep analog inputs |
| 7 | TI OPA2197, TI LM334 | IEPE front end |
| 8 | Southchip SC8886 | 2S charger with power path |
| 9 | Hynetek HUSB311 | USB-C PD |
| 10 | Richtek RT6365, TI TPS54620 | rails |
| 11 | Ampak AP6256, ATGM336H | radios, if wanted |
| 12 | Everest ES8388 | headphone monitor |
| 13 | Winbond W25Q256JV | FPGA boot flash |

Item 5: the module silk says only `GF-RK3588-CM-V1_01`.

## Not visible or uncertain

- Display, touch panel, inside of the case, how boards are screwed together.
- Gasket, membrane, mesh, IP sealing, heat path, EMI cans (removed or never shown).
- PCB layer counts and thickness.
- Mic part (marking unreadable); ADC part number (frame stacking did not help).
- J6, camera module.
- Flex pinouts, mic clock, sample rate, bit depth, what the PCIe link actually carries.
- Where beamforming and FFT run; algorithm; frame rate; angular resolution.
- 4G modem (not fitted), any microphone or speaker for voice notes.
- Silk and markings in the tables come from video frames: check small codes before ordering.

## Open against `../CRY8124.md`

Observed values are now in that file, tagged [teardown]. Still open:

- Sample rate and bit depth; frame rate; raw or `.cdat` export.
- UI bandwidth: doc's manual says 2-50 kHz, narrator reads 2-48 kHz [22:29][t1349]. Not checked on
  screen.
- Phantom power on the analog input: published, no supply identified.

## Web checks

Searches only; no datasheets fetched. Numbers match the [n] in the parts tables.

- [4] `2197` marking: <https://www.digikey.com/en/products/detail/texas-instruments/OPA2197IDR/6175210>
- [5] <https://www.lcsc.com/product-detail/C35634.html>
- [6] <https://www.digikey.co.uk/en/products/detail/syntiant/SPH6855LM4H-1/26812491>
- [7] <https://www.esstech.com/products-overview/analog-to-digital-converters/>
- [8] sibling FLXC2004G-30 is 4 GB:
  <https://www.digikey.com.au/en/products/detail/lexar-enterprise/FLXC2004G-30/23567825>
- [9] <https://www.we-online.com/en/components/icref/southchip/SC8886S-SC8886S-Demo-Buck-Boost>
- [10] <https://www.lcsc.com/product-detail/C7471922.html> (marking itself not confirmed)
- [11] <https://www.lcsc.com/product-detail/C3024482.html>
- [12] <https://atta.szlcsc.com/upload/public/pdf/source/20240906/A01B65BBFCF440F5E16979D0837C5C03.pdf>
- ADAU7118 (BCLK limit, 16-lead package): <https://www.analog.com/ADAU7118>

[t73]: https://youtu.be/kRz14Y0_JNc?t=73
[t87]: https://youtu.be/kRz14Y0_JNc?t=87
[t99]: https://youtu.be/kRz14Y0_JNc?t=99
[t118]: https://youtu.be/kRz14Y0_JNc?t=118
[t141]: https://youtu.be/kRz14Y0_JNc?t=141
[t162]: https://youtu.be/kRz14Y0_JNc?t=162
[t185]: https://youtu.be/kRz14Y0_JNc?t=185
[t188]: https://youtu.be/kRz14Y0_JNc?t=188
[t231]: https://youtu.be/kRz14Y0_JNc?t=231
[t238]: https://youtu.be/kRz14Y0_JNc?t=238
[t296]: https://youtu.be/kRz14Y0_JNc?t=296
[t321]: https://youtu.be/kRz14Y0_JNc?t=321
[t345]: https://youtu.be/kRz14Y0_JNc?t=345
[t368]: https://youtu.be/kRz14Y0_JNc?t=368
[t391]: https://youtu.be/kRz14Y0_JNc?t=391
[t420]: https://youtu.be/kRz14Y0_JNc?t=420
[t436]: https://youtu.be/kRz14Y0_JNc?t=436
[t451]: https://youtu.be/kRz14Y0_JNc?t=451
[t458]: https://youtu.be/kRz14Y0_JNc?t=458
[t459]: https://youtu.be/kRz14Y0_JNc?t=459
[t499]: https://youtu.be/kRz14Y0_JNc?t=499
[t507]: https://youtu.be/kRz14Y0_JNc?t=507
[t529]: https://youtu.be/kRz14Y0_JNc?t=529
[t565]: https://youtu.be/kRz14Y0_JNc?t=565
[t576]: https://youtu.be/kRz14Y0_JNc?t=576
[t621]: https://youtu.be/kRz14Y0_JNc?t=621
[t643]: https://youtu.be/kRz14Y0_JNc?t=643
[t650]: https://youtu.be/kRz14Y0_JNc?t=650
[t653]: https://youtu.be/kRz14Y0_JNc?t=653
[t689]: https://youtu.be/kRz14Y0_JNc?t=689
[t760]: https://youtu.be/kRz14Y0_JNc?t=760
[t776]: https://youtu.be/kRz14Y0_JNc?t=776
[t802]: https://youtu.be/kRz14Y0_JNc?t=802
[t808]: https://youtu.be/kRz14Y0_JNc?t=808
[t825]: https://youtu.be/kRz14Y0_JNc?t=825
[t850]: https://youtu.be/kRz14Y0_JNc?t=850
[t860]: https://youtu.be/kRz14Y0_JNc?t=860
[t866]: https://youtu.be/kRz14Y0_JNc?t=866
[t879]: https://youtu.be/kRz14Y0_JNc?t=879
[t901]: https://youtu.be/kRz14Y0_JNc?t=901
[t930]: https://youtu.be/kRz14Y0_JNc?t=930
[t960]: https://youtu.be/kRz14Y0_JNc?t=960
[t978]: https://youtu.be/kRz14Y0_JNc?t=978
[t985]: https://youtu.be/kRz14Y0_JNc?t=985
[t1056]: https://youtu.be/kRz14Y0_JNc?t=1056
[t1083]: https://youtu.be/kRz14Y0_JNc?t=1083
[t1109]: https://youtu.be/kRz14Y0_JNc?t=1109
[t1123]: https://youtu.be/kRz14Y0_JNc?t=1123
[t1127]: https://youtu.be/kRz14Y0_JNc?t=1127
[t1140]: https://youtu.be/kRz14Y0_JNc?t=1140
[t1189]: https://youtu.be/kRz14Y0_JNc?t=1189
[t1207]: https://youtu.be/kRz14Y0_JNc?t=1207
[t1253]: https://youtu.be/kRz14Y0_JNc?t=1253
[t1281]: https://youtu.be/kRz14Y0_JNc?t=1281
[t1303]: https://youtu.be/kRz14Y0_JNc?t=1303
[t1349]: https://youtu.be/kRz14Y0_JNc?t=1349
[t1371]: https://youtu.be/kRz14Y0_JNc?t=1371
[t1418]: https://youtu.be/kRz14Y0_JNc?t=1418
[t1440]: https://youtu.be/kRz14Y0_JNc?t=1440
[t1463]: https://youtu.be/kRz14Y0_JNc?t=1463
[t1508]: https://youtu.be/kRz14Y0_JNc?t=1508
[t1553]: https://youtu.be/kRz14Y0_JNc?t=1553
[t1576]: https://youtu.be/kRz14Y0_JNc?t=1576
[t1600]: https://youtu.be/kRz14Y0_JNc?t=1600
[t1650]: https://youtu.be/kRz14Y0_JNc?t=1650
[t1692]: https://youtu.be/kRz14Y0_JNc?t=1692
[t1761]: https://youtu.be/kRz14Y0_JNc?t=1761
[t1783]: https://youtu.be/kRz14Y0_JNc?t=1783
[t1850]: https://youtu.be/kRz14Y0_JNc?t=1850
[t1877]: https://youtu.be/kRz14Y0_JNc?t=1877
[t1916]: https://youtu.be/kRz14Y0_JNc?t=1916
[t1963]: https://youtu.be/kRz14Y0_JNc?t=1963
[t2020]: https://youtu.be/kRz14Y0_JNc?t=2020
[t2030]: https://youtu.be/kRz14Y0_JNc?t=2030
[t2075]: https://youtu.be/kRz14Y0_JNc?t=2075
[t2097]: https://youtu.be/kRz14Y0_JNc?t=2097
[t2186]: https://youtu.be/kRz14Y0_JNc?t=2186
[t2232]: https://youtu.be/kRz14Y0_JNc?t=2232
[t2348]: https://youtu.be/kRz14Y0_JNc?t=2348
[t2370]: https://youtu.be/kRz14Y0_JNc?t=2370
[t2416]: https://youtu.be/kRz14Y0_JNc?t=2416
[t2485]: https://youtu.be/kRz14Y0_JNc?t=2485
[t2507]: https://youtu.be/kRz14Y0_JNc?t=2507
[i-y70]: img/converter-marking-y70.jpg
[i-mic]: img/array-mics-converters.jpg
[i-ana]: img/analog-frontend.jpg
[i-fpga]: img/fpga-board-top.jpg
[i-cmm]: img/compute-module-markings.jpg
[i-cm]: img/compute-module.jpg
[i-rad]: img/main-board-display-radio-end.jpg
[i-all]: img/all-boards.jpg
[i-pwr]: img/main-board-power-end.jpg
[i-main]: img/main-board-connectors.jpg
