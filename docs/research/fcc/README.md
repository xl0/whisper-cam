# FCC filings of CRY8120 series (208 mics) and CRY8024 (64 mics): what is inside

> **A dated record.** What the public filings of the reference and of its small sister show, 23 and 24 December 2026.
> **What became of it:** Background; it confirmed the 208 microphones. Not kept up.

> Pictures (`img/`) are the applicant's photographs, from the public filing. Where they do not
> show, the source table says where to find them.

- CRY8120: digital (PDM) MEMS mics (see Array), 26 peripheral QFNs, Pango PG2L50H on its own card, an SoM
  on a carrier. 208 mic packages counted, matching the render (`../../cry8124-array-from-render.csv`).
- CRY8024: newer 64-channel phone-sized sibling, Pango PG2L25H, MYiR RK3576 SoM.
- **read** = legible in the photo or report; **inferred** = our deduction. Markings are never
  completed from expectation. Photos are the applicant's, cropped; a few are upscaled.

## Sources
From https://apps.fcc.gov/oetcf/eas/reports/GenericSearch.cfm, grantee code 2BM2S, "Detail".
File URL: `https://apps.fcc.gov/eas/GetApplicationAttachment.html?id=<id>` (refused when opened
directly; follow the link from the exhibit list). PDFs in `.local/fcc/`, fetched 2026-12-23/24.
CRY8120 = FCC ID 2BM2S-CRY8120SERIES, granted 2025-02-27; CRY8024 = 2BM2S-CRY8024, 2026-06-29.

| Id | File (`.pdf`) | sha256 |
|---|---|---|
| 8077761 | cry8120-internal-photos | `4fdaff9401d239dd4b13dec3496f56715c276098e9453e8c35eb9f5614f97ef7` |
| 8077760 | cry8120-external-photos | `14b967194f2deac25ddd61fd72225f5c648a6bd3acf0d098c05e19c088aca7d7` |
| 8077763 | cry8120-difference-description | `3170bd819515d450ac844f36325877b9fca22418442f74e3d2b903ddf936addb` |
| 8077802 | cry8120-label-location | `a9418b0e9ae9116c000f32a19f70d0e4ff620e8bb700085a6b43ce4924a67fbf` |
| 8077759 | cry8120-test-setup-photos | `c28c336ff376af6bc457b6f954768a2710db1c646775a2e49726a6c88a8bb3d9` |
| 8077754 | cry8120-bt-wifi-antenna-report | `21c2e7a0411dd7377472d21e4648bac50db0f420c9a3902b4ca181677214ed13` |
| 8077803 | cry8120-sar-report | `7545cdd78a42987236da3ed7b9056cb2ad4a3048973ebde8991bbb35e997b1fc` |
| 8077654 | cry8120-wifi5g-report-1-41 | `ebbf2e44a40e6d576db0978e2243e69c8e75a442cf882fd7da4c53c9a907f6cb` |
| 8077762 | cry8120-user-manual | `4b79c86947e0024401376011265901dbb5d5ac208e0066b2341c98f28e7090a9` |
| 9424122 | cry8024-internal-photos | `9f1a5751a19212c827d790c8d22b5025de722fbb41b8dbf21626319a4362582a` |
| 9424121 | cry8024-external-photos | `d181d37228f8d26f81f98103580cc281a43d04ee1c3b517a6f1e7216b555c0f7` |
| 9424119 | cry8024-difference-description | `8be069b0e23a0519811968f4182cd4500d7107c6900262104eb63b817ec2cc7f` |
| 9424138 | cry8024-antenna-spec | `d6b8438b8406c916ad485a34e381ddcfcf5386d6eeba8f0e4b8cb7a59a245788` |

Not fetched: four other 5 GHz report parts, DFS report, attestations and other cover letters, the
CRY8120's 2.4 GHz/BT applications (separate exhibit lists), CRY8024 RF, SAR and manual. Block
diagram, schematics, operational description and BOM are not public.

## CRY8120: stack and interconnect
Front (array face) to back (screen):

| Layer | What | Joins to |
|---|---|---|
| Front shell | white hole disc, camera hole, one rubber gasket per mic | |
| Array board `CRY8120MA-05`, 2024.6.11 | mics, 26 QFNs, analog front end, 4 fill LEDs | 2 x FFC to audio card; 8-way lead to the analog input socket (inferred) |
| Audio card `AUDIOCARD_PG2L50H_V1.?`, 2024/07/11 | FPGA; rides over the array board | 1 x FFC to carrier |
| Carrier `CRY8120MB-03`, 2024.06.17 | U-shaped round the battery bay; SoM socket, radios, power, I/O | |
| SoM | SODIMM-like edge socket `J4 GF-CORE`; under an alloy plate and finned heatsink | carrier |
| Small boards | TF card + 3.5 mm jack; 2-post board on a coloured lead to `J15 SENSOR` | carrier |

- Carrier FPC silkscreens: `PCIE2.1`, `MIPI CAMERA`, one for the LCD (`J8 LCM`), touch (`J7 TP`).
  The audio-card FFC going to `PCIE2.1` is inferred from position: PCIe 2.1 from FPGA to SoM.
- Camera: in the centre of the array, on a black bracket, own flex marked `AS-AA558A831M14-63`
  (5/S uncertain) to `J9 MIPI CAMERA` (route inferred).
- Shields: the two radio module cans are off in one close-up; no other can seen. The finned heatsink sits in the case's top edge, open to outside air.

| | |
|---|---|
| ![open](img/8120-open.jpg) | ![array installed](img/8120-array-installed.jpg) |
| ![front](img/8120-front.jpg) | ![shell and gaskets](img/8120-front-shell-gaskets.jpg) |

![carrier top](img/8120-mainboard-top.jpg)
![carrier bottom: SIM holder, keys](img/8120-mainboard-bottom.jpg)

## CRY8120: microphone array
| Item | Value | Basis |
|---|---|---|
| Mic packages | **208** | read: counted by colour blobs, checked on the overlay |
| Layout | same as the render CSV: all 208 match one to one, rms 0.18 mm, max 1.1 mm | our fit (homography; scale is still the render's, +-3 %) |
| Package | small rectangular metal lid, one passive beside each | read |
| Port | bottom port, sound through the PCB and a gasket per mic | inferred: lids face away from the shell, holes on the far side |
| Interface | PDM, two mics a data line | not legible here; silkscreen `DAT`, `CLK`, `UL`, `UR` in the video: `../teardown/README.md`. These photos alone had suggested analog |
| Converters | 26 identical QFNs on the rim, passives in clusters beside each | read (count); 8 channels each inferred from 26 x 8 = 208; PDM to TDM, by the video |
| Rest of the board | analog section with repeated op-amp / IC blocks, red diodes, 8-way connector | read; a 4-channel external input front end is inferred |

![mics](img/8120-array-mics.jpg)
![count: green = mic, red/corner = screw hole; one mic merged with the top-left hole](img/8120-array-mic-count.jpg)
![front side of the array board, with the 4 LEDs](img/8120-array-front-side.jpg)
![analog input socket and its lead](img/8120-analog-input-lead.jpg)

## CRY8120: parts
| Marking | Likely part | Function | Photo | Confidence |
|---|---|---|---|---|
| `PANGO PG2L50H`, `FBG484` | Pango Logos2 FPGA | array capture | [card](img/8120-audio-card-top.jpg) | read |
| `AP6256`, `L317B03A`, `2348` | AMPAK AP6256 | Wi-Fi ac + BT module, `J3 WIFI` | [radios](img/8120-wifi-gnss-antennas.jpg) | read; maker inferred |
| `ATGM336H`, 中科微电子 | Zhongkewei GNSS module | GNSS, `J11 GPS` | [radios](img/8120-wifi-gnss-antennas.jpg) | read |
| `AT6558` | GNSS SoC inside that module | | [open module](img/8120-wifi-gnss-uncanned.jpg) | read |
| unreadable | 26 x PDM to TDM converter, see the video | mic data | [mics](img/8120-array-mics.jpg) | inferred |
| unreadable | SPI flash (`U9`) | FPGA configuration | [card](img/8120-audio-card-top.jpg) | inferred |
| silkscreen `4G/5G` | M.2 socket, **empty** | optional modem | [carrier](img/8120-mainboard-top.jpg) | read |
| silkscreen `SIM` | SIM holder, fitted | | [bottom](img/8120-mainboard-bottom.jpg) | read |
| gold can, unreadable | supercapacitor or coin cell | RTC / swap hold-up | [carrier](img/8120-mainboard-top.jpg) | inferred |
| `GS2057DH`, 7.20 V, 6600 mAh, 47.52 Wh, `2INR19/66-2` | 2S2P 18650-size pack (from the IEC code); 8.40 V, 3.30 A max charge | swappable battery | [battery](img/8120-battery.jpg) | read |
| `CRY2630-TF_AUDIO-IF-V1_00` | board shared with a "CRY2630" | TF card, headphone | [board](img/8120-tf-headphone-board.jpg) | read |

![audio card back](img/8120-audio-card-back.jpg)

Connectors on the carrier: 2 x USB-C (`USB2.0` at one), white multi-way battery lead, `J13 DEBUG`,
`RECOVERY`, power and function keys, system LED.

### Antennas
| Antenna | Detail | Basis |
|---|---|---|
| BT/Wi-Fi | FPC dipole, Sunsky, 38.9 x 9.7 mm, `27100100`, coax to U.FL-type `J3` | read ([photo](img/8120-bt-wifi-antenna.jpg), report) |
| GNSS | ceramic patch on a small green board at the case edge, coax to `J11` | read; "patch" inferred |
| LTE main 64.6 x 39.2 mm, aux 48 x 16.1 mm | in the antenna report only; not seen in the unit | read |

BT/Wi-Fi gain: 1.96 dBi max at 2.4 GHz, 2.25 dBi max at 5 GHz; efficiency about 36-53 %; series
match 0 ohm, shunts not fitted. SAR report places it at the left edge seen from the back.

## CRY8024: what it is, and how it differs
A 64-channel pocket acoustic camera shaped like a rugged phone (about 16 x 9 cm, from the ruler),
with camera and 2 LEDs; USB-C on the bottom. Declared variants: CRY8021, CRY8022, CRY8023,
CRY8025, MPAC64, MPAC64-ADV (colour and name only).

| | CRY8120 | CRY8024 |
|---|---|---|
| Mics | 208 | 64 (`64CH`; 64 counted by designators/blobs) |
| Array board | `CRY8120MA-05`, rectangle | `CRY8002MA_64CH-V02`, 20250822, about 5 cm disc + tab |
| Converters | 26 QFNs | 8 QFNs; silkscreen `BCLK`, `FSYNC`, `SDATA1..4`: TDM converters, 8 ch each (inferred) |
| FPGA board | `PG2L50H`, about 55 x 40 mm | `PCIEDAQ_PG2L25H_64CH_V100`, 2025/12/9, about 80 x 37 mm, `PG2L25H` |
| Array to FPGA | 2 x FFC | 1 x flex, 34-way `J10` |
| FPGA to host | FFC, PCIe (inferred) | 15-way FFC `P3`, PCIe (inferred from board name) |
| Host | SoM in edge socket, unidentified | soldered MYiR `MYC-LR3576-32E4D-220-C` (RK3576) on `CRY8020MB_V04`, 20260109 |
| Radio | AP6256, GNSS, SIM/M.2 | one module (marking unreadable); no GNSS or SIM seen |
| Battery | 2S2P, 47.5 Wh, swappable | 1S pouch `566070`, 3900 mAh, 3.85 V, 15.015 Wh, internal |
| Cooling | finned heatsink to outside | small heatsink on SoM, inner metal plate |

CRY8024 parts, all read unless said: `cxmt CXDB5CCBM` (DRAM), `Rayson RS70B32G4 -S15G` (eMMC),
`Rockchip RK806S-5` (PMIC), `winbond` SPI flash on the FPGA board (number unreadable). The SoC is
under thermal paste; RK3576 is inferred from the SoM part number.
Antenna: "PCB antenna", gain table identical digit for digit to the CRY8120 report's BT/Wi-Fi one.

| | |
|---|---|
| ![front](img/8024-front.jpg) | ![open](img/8024-open.jpg) |
| ![array](img/8024-array.jpg) | ![main board](img/8024-mainboard.jpg) |
| ![FPGA board](img/8024-daq-top.jpg) | ![FPGA board back](img/8024-daq-back.jpg) |
| ![SoM without can](img/8024-som-uncanned.jpg) | ![battery](img/8024-battery.jpg) |

**Where beamforming runs (inferred, not proven).** Neither FPGA board has a memory chip besides
the boot flash, on either side, and the CRY8024's is named `PCIEDAQ`: PCIe data acquisition. That
points to an FPGA that only captures, with the host doing the maths. It is not proof: the delay
lines for one array are short enough to fit in an FPGA's internal RAM.

## From the CRY8120 reports
| Item | Value |
|---|---|
| Declared series | CRY8124 (tested), 8121, 8122, 8123, 8125, 8128, MPAC208, MPAC208-IECEx: "no difference except the name" |
| Versions tested | hardware V1.1, software V2.00 |
| Radio | Wi-Fi 2.4 GHz b/g/n (HT20/40), 5 GHz a/n/ac to 80 MHz; BT "5.0" (we have 5.2 as published) |
| Max conducted, 5 GHz | 10.55 / 11.60 / 13.17 / 12.02 dBm (UNII-1 / 2A / 2C / 3) |
| SAR | 0.28 W/kg body-worn max; TCT, report TCT250113E013 |
| Power in tests | 7.2 V battery, or "DC 5V" from adapter; support units: none |
| Adapter shipped | Xinspower PN453I, USB-C, 5/9/12/15 V at 3 A, 20 V at 2.25 A, 45 W |
| Clock frequencies | none found (text search of the 5 GHz part 1-41 and SAR reports) |
| Labs | TIRT (RF), TCT (SAR) |

Note: internal photos show a unit with an empty modem socket, and the filing has no cellular grant.

## Not visible or uncertain
- Mic part number, sensitivity; ADC part number; sample rate; any clock.
- SoM of the CRY8120 (SoC, RAM, storage): plate and heatsink not removed; its label unreadable.
- Carrier power ICs, USB and audio parts; `U9` flash; audio card revision digit after `V1.`.
- FFC way-counts on the CRY8120 (silkscreen suggests 50 on the two array flexes, not certain).
- Whether all 208 mics are used in beamforming (the datasheet says 200).
- Board thicknesses, layer counts, mic-to-gasket stack height.
- Dimensions from ruler photos are perspective-affected: +-10 %.
