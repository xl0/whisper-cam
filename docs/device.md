# The device around the array: screen, camera, power, noise, case, front, thermal

Checked 2026-12-24, quantity 1, USD. Nothing was built or measured.

Tags: **[S:x]** sourced, key in "Sources". **[C]** calculated here. **[E]** estimated, no source.

## 1. Conclusions

| Part | First choice | Price | Alternative | Price |
|---|---|---|---|---|
| Screen | Riverdi **RVT70HSHNWC00-B**: 7 in, 850 nit, bonded touch, HDMI [S:rvt] | $177.68 [S:rvtb] | Newhaven NHD-7.0-HDMI-HR-RSXP-CTU, 940 nit [S:nhd] | about $120-200 [S:nhdp] |
| Camera | Arducam **B0201**: IMX291 UVC, 120 deg diagonal, M12 [S:b0201] | EUR 63.90 with VAT, "soon in stock" [S:welec] | Arducam AR0234 USB 3, global shutter, 95 deg (narrower: change lens) [S:ar] | $139.99 [S:ar] |
| Battery | **RRC2057** smart pack, 2S2P, 49.7 Wh [S:rrc] | about $118 [S:rrcp] | Sony L-series (NP-F970) camera battery | $24-40 third party [S:npf] |
| Charger | **BQ25798** (as before) | $2.85 [S:bq] | SC8886, as the reference | - |
| USB-C PD | **HUSB238**, standalone sink [S:husb] (replaces HUSB311) | $0.59 [S:husblc] | CH224K [S:ch224] | not checked |
| Host supply | **Pack system rail straight into the Q6A's 12 V header**: no boost [S:q6asch] | $0 | 5.0-8.4 V to 12 V boost, if the test fails | about $3 [E] |
| Case | Printed shell (MJF PA12 or PETG), finned aluminium on the top edge | about $60 [E] | Off-the-shelf box with a machined face | not checked |
| Front | 0.5 mm laser-cut steel, 2.5 mm holes, hydrophobic mesh, 0.3 mm gasket sheet | about $30 [E] | Bare board face and mesh only | about $10 [E] |
| Thermal (option) | TOPDON TC001, 256 x 192, USB [S:therm] | about $180 [S:therm] | FLIR Lepton 3.5 + PureThermal 3, 160 x 120 [S:therm] | about $292 [S:therm] |

- **One unit: about $1,030 with 128 microphones, $1,075 with 208** (section 8), against $720 before.
- **Power: 11.6 W typical (128), 13.3 W with the screen at full, 23 W peak.** 3.3-3.9 h.
- **About 210 x 175 x 70 mm, 1.2 kg** [E] (reference: 270 x 190 x 51, 1.5 kg).

## 2. Power

### 2.1 Budget, W

| Load | 128, typical | 208, typical | 208, peak | Basis |
|---|---|---|---|---|
| Q6A: GPU beamforming, camera, Ethernet | 5.0 | 5.0 | 12 | [E] from idle 1.7-2.5, CPU load 6-8, Linpack 10.1 [S:q6apwr] |
| Screen, 50 % (typical) / 100 % | 3.1 | 3.1 | 4.6 | 5 V input [S:rvt] |
| Microphones, 1.85 mA each, 1.8 V, 4.8 MHz | 0.43 | 0.69 | 0.69 | [C] |
| Clock tree | 0.1 | 0.1 | 0.1 | [E] |
| FPGA and Ethernet PHY | 1.0 | 1.0 | 1.3 | [E] |
| Camera | 1.0 | 1.0 | 1.5 | peak 300 mA at 5 V [S:b0201] |
| Audio, sensors, Wi-Fi | 0.3 | 0.3 | 1.0 | [E] |
| Thermal camera | - | - | 0.5 | [E] |
| Conversion, 12 % of all but the Q6A | 0.7 | 0.7 | 1.2 | [E] |
| **Total** | **11.6** | **11.9** | **23** | [C] |
| Screen at 100 % (outdoors) | **13.3** | **13.6** | | [C] |
| Runtime on 45 Wh usable (90 %) | 3.9 h; 3.4 h bright | 3.8 h; 3.3 h | | [C] |

Peak is 3.6 A from a 6.4 V pack [C]: inside the pack's 9.5 A and the charger's 6 A RMS.

### 2.2 The 12 V input is not really 12 V
Read off the Q6A schematic v1.21 [S:q6asch]:
- Header `J21` (12V, GND, power key) goes to net `ADP12V`, which feeds one fitted load: buck `U41`,
  **SY81012, input 3.6-16 V** as wired here [S:sy] (2.7 V needs an external VCC, which the
  board does not give it), enable tied to the input, output 4.2 V system rail.
- The PM7250B charger's input from that net is through `FB4`, marked not fitted.
- USB-C reaches the same net through a switch and a fixed 12 V PD sink (CH224D). We do not use it.
- So a 2S rail (6.0-8.6 V) should run the board directly. **Inferred from a schematic: test it on
  the bench at 6.0 V under load before the carrier is drawn.** Radxa specifies 12 V only; this is
  out of specification.

### 2.3 Why 2S
| Pack | Q6A | Screen | Charger | Verdict |
|---|---|---|---|---|
| **2S, 6.0-8.4 V** | direct | from 5 V buck | BQ25798 | **no boost anywhere** |
| 3S, 9-12.6 V | direct | direct or buck | BQ25798 | nothing gained; fewer small certified packs |
| 4S, 12-16.8 V | **over the buck's 16 V** | direct | BQ25798 | no |

### 2.4 Chain

```mermaid
flowchart LR
  USB["USB-C"] --> PD["HUSB238<br/>15 V"] --> CHG["BQ25798"]
  BAT["RRC2057<br/>2S, SMBus"] <--> CHG
  CHG -->|"SYS 6-8.6 V"| Q6A["Q6A J21"]
  CHG --> B5["5 V buck"] --> P["screen, camera,<br/>thermal"]
  CHG --> B33["3.3 / 1.1 V bucks"] --> F["FPGA, PHY"]
  CHG --> PRE["2.2 V buck"] --> LDO["1.8 V LDO"] --> M["mics, clock buffers"]
```

**BQ25798 fits** (`datasheets/BQ25798.md`): 2S NVDC, 5 A charge, input 3.6-24 V up to 3.3 A,
system rail alive with no software. With the battery alone its converter does not switch: it is a
11 mOhm FET. Three things to design in:
- **HUSB238 instead of HUSB311.** The HUSB311 needs a TCPM stack on the host, so a switched-off or
  flat device would charge at 5 V only. The HUSB238 asks for 15 V on resistors. Set ISET to 1.5 A,
  so that 27 W chargers (our reference's requirement) and larger are accepted [C].
- Charger: watchdog off, **`PFM_FWD_DIS` = 1** (its "out of audio" mode still goes down to 25 kHz
  [S:bqds]), D+/D- detection off, input limit 1.5 A by resistor and raised by the host.
- With 27 W in and 12 W used, about 15 W is left to charge: empty to full in about 3.5 h running,
  2 h switched off [E].

### 2.5 Battery
- **RRC2057**: protection, gauge and thermistor inside; UN38.3 and IEC 62133 listed; swappable;
  off-board chargers exist; `sbs-battery` in Linux should read it. It is the reference's size of
  pack. Costs $118 and comes from distributors only.
- Spares travel as cabin baggage; under 100 Wh needs no airline approval (IATA rule, not
  re-checked here). Shipping a lone pack is dangerous goods: **builders buy it themselves**.
- **Sony L-series**: cheap, everywhere, chargers everywhere, 2S. But no SMBus, third-party packs'
  protection and capacity claims (56-77 Wh in that shell) are unverified, and certificates vary.
- **Loose 18650/21700 cells**: rejected. Protection, balance, temperature and fit become the
  builder's problem. **Tool batteries**: 5S, 18-21 V, too high for the Q6A, large.

## 3. Screen

- **Why this one**: 850 nit and optically bonded (outdoors, bonding matters as much as nits) [E];
  HDMI needs no panel driver and the Q6A's HDMI is in mainline (`host-options.md`); published
  current; 180 x 119 mm sits behind a 132 mm array. Touch is on USB (ILI2132A); it should be
  `hid-multitouch`, **not verified**.
- **Given up**: 1024 x 600 on 7 in, against the reference's 1920 x 1200 on 8 in. No 8 in HDMI or DSI
  module with 600 nit or more, a published datasheet and stock was found.
- **Power**: 4.6 W full, 3.1 W half, 1.8 W backlight off, at 5 V [S:rvt].
- **Mounting**: controller board on its back, 24-25 mm deep in all. Bonded cover glass, taped or
  framed into the shell (-B drawing not seen). Brightness: host PWM into J5; a light sensor input
  exists.

| Other | Brightness | Size, res. | Power full / half | Price | Why not |
|---|---|---|---|---|---|
| Newhaven 7 in (alternative) | 940 nit | 1024 x 600, 190 x 107 x 28 mm | 6 W typ at 5 V [S:nhd] | about $120-200 | deeper, more power, older receiver (TFP401A) |
| Riverdi RVT101HVHNWC00-B | 850 nit | 10.1 in, 1280 x 800, 258 x 169 x 19 mm | 10.9 / 6.1 W at 12 V [S:r101] | $265.61 | 6 W more, a tablet-sized body |
| Waveshare 7 in AMOLED | 800 cd/m2 | 1920 x 1080 | not published | $129.99 [S:amoled] | full-screen brightness and power unknown; burn-in. **Worth buying one to compare** |
| Waveshare IPS, HDMI or DSI | 350-400 where stated | up to 1200 x 1920 | - | $62-106 | not readable outdoors |

- **DSI**: not enabled on the Q6A, and no bright panel with a mainline driver was found.
- **eDP**: the Q6A has no eDP connector, so it is HDMI plus a scaler board, which is what these
  modules are. Not clearly better.

## 4. Camera

- **B0201**: plain UVC, MJPEG 1080p30 (also H.264; YUY2 only 640 x 360) [S:b0201], IMX291 (large
  2.9 um pixels, known for low light), cheap, M12 so the lens can be changed.
- **Field of view** [C]: 120 deg diagonal on 16:9 is about 105-113 deg horizontal, 60-70 vertical.
  The array's useful +-45-60 deg is 90-120 deg. Good horizontally.
- **Fit**: the M12 barrel is about 14 mm [S:m12], so a 15-16 mm hole in the board, inside the 20 mm
  clear circle. The 36-38 mm camera board sits behind, 2 mm or more clear of the rear-face
  microphones; its lens holder must not foul them. **Lens and holder sizes are not published:
  measure one before the array outline is fixed.** Keep the lens face at or just proud of the
  front, or the plate vignettes it. **Seal round the lens**: the hole is otherwise a path for
  converter whine from inside the case to the middle of the array.
- **Formats and latency**: use MJPEG (decode on the CPU, about a quarter of a core [E]). H.264
  adds delay. Expect 80-130 ms glass to glass at 30 fps [E]: measure.
- **Distortion**: OpenCV fisheye model from a checkerboard, after the focus is glued. The map's
  directions are projected through that model, so distortion costs nothing but the calibration.
- **Parallax** [C]: error = atan(offset / range), less whatever is corrected from a known range.

| Camera position | 0.3 m | 0.5 m | 1 m | 3 m | 10 m |
|---|---|---|---|---|---|
| Centre of the array, lens pupil 10 mm behind the mics, 45 deg off axis | 1.3 deg | 0.8 | 0.4 | 0.1 | 0 |
| Below the array, 75 mm off | 14 deg | 8.5 | 4.3 | 1.4 | 0.4 |

The beam is 3 deg at 50 kHz. **Keep the camera in the centre.** Off-centre needs the range, which
the array only measures close up (`array.md` 6).

## 5. Switching noise

The microphones hear 2-100 kHz as sound and as supply ripple. Their supply rejection at these
frequencies is not published.

| Source | Frequency | In band? | Rule |
|---|---|---|---|
| Buck or boost in PWM | 0.3-2 MHz | no | forced PWM everywhere; no part that cannot |
| Same at light load (PFM, skip, burst) | anywhere down to audio | **yes** | never; BQ25798 `PFM_FWD_DIS` = 1 |
| Q6A's input buck | about 1 MHz forced PWM, MODE 62k (table lists 60.4k) [S:sy] | no, if so | listen to it; its PMIC rails are unknown |
| Backlight PWM | 1-10 kHz external [S:r101]; internal unknown | **yes, with harmonics** | **measure first.** Try 100 % duty; external PWM as high as the driver takes; else a DC-dimmed driver |
| LCD line rate, 1024 x 600 at 60 Hz | about 38 kHz, 76 [C] | **yes** | panel capacitors and glass may sing; distance, and it faces away from the array |
| Array UDP stream, 100 MB/s in 1440-byte packets | about 70 kHz [C] | **yes** | FPGA current per packet: pace and decouple so supply ripple does not follow; do not use jumbo frames (11 kHz) |
| USB high-speed microframes | 8 kHz | **yes** | keep USB cables and VBUS filters off the array board |
| Load steps (GPU 25 maps/s, display 60 Hz) | harmonics into kHz | partly | bulk capacitance at each load, not Class 2 ceramic |
| USB-C charger | seen at 22-36 kHz on the reference (`teardown/`) | **yes** | warn in the UI while plugged in; measure without |

Rules for the later layout:
- Array board gets one clean input: LDO at the array, with over 40 dB rejection at 100 kHz [E], fed
  by a small pre-buck at 1 MHz or more. Ferrite and film or C0G/polymer capacitors after it.
- **No Class 2 ceramic near microphones** (their datasheet says so), and none with ripple on it on
  the array board: they are loudspeakers. Molded inductors, saturation well above peak.
- All bucks, the charger and the battery on the carrier, behind the array, never on it.
- No fan, no vibrator, no buzzer.
- Firmware can switch off each source in turn; the array itself is the noise meter. That test goes
  into bring-up.

## 6. Case

```mermaid
flowchart LR
  A["front plate,<br/>gasket, mesh"] --- B["array board 1.0 mm"] --- C["camera, carrier,<br/>Q6A and battery side by side"] --- D["7 in screen"]
```

- **Make**: two-part shell, MJF PA12 ordered as a service, or FDM PETG/ASA at home; heat-set
  inserts; front plate laser-cut; battery bay and door printed. No machining needed for one unit.
- **Size** [E]: width set by the screen (180 + walls), height by the array (132 mm disc, about 145
  mm board) plus the heatsink, depth by camera or battery behind the array plus the screen:
  about **210 x 175 x 70 mm, 1.2 kg** (screen 250 g, battery 230 g, the rest [E]).
- **Grip**: a strap on each side, as the reference; 1/4-20 insert in the bottom for a tripod or a
  pistol grip, which it lacks.
- **Cooling** [C]: array in front and screen behind, so the free faces are the edges. Put a finned
  aluminium extrusion (about 180 x 50 mm) **on the top face**, with an aluminium bar or heat pipe
  to the Q6A's SoC. With fins at 3 times the face area and 8 W/m2K: about 4 K/W, so 5 W average is
  +20 K and a 12 W burst, if held, +48 K [E]. Plume goes up, not in front of the microphones. The
  other 6 W leave through about 0.12 m2 of shell: under 10 K. No fan, no vents near the array.
- **Stiffness** [C]: a 1.0 mm, 140 mm disc held only at the rim sags about 0.7 mm under a 5 N push
  and rings near 150 Hz. `array.md` allows about 0.5 mm of bow. Hold it at the rim **and** four
  inner points, as the reference does. Its own weight bends it by microns.
- **Handling noise**: the board sits on soft silicone washers or grommets (mount resonance a few
  hundred Hz, far below the 2 kHz band edge); no rigid part links the strap anchors to it. Friction
  noise through the air cannot be isolated: keep grips at the back and sides, textured but not
  squeaking.

## 7. Front over the microphones

No membrane with published loss at 20-100 kHz was found. GORE publishes at 1 kHz only, and its
splash grades already lose up to 7 dB there through a 1 mm opening [S:gore].

Loss of a film or mesh alone, normal incidence, 20 log|1 + Z / 830| [C]:

| Layer | 40 kHz | 80 kHz | 100 kHz |
|---|---|---|---|
| Woven mesh, 32 rayl, 25 g/m2 (Acoustex 032 [S:saati]) | 0.3 dB | 0.3 | 0.3 |
| Mesh, 90 rayl | 0.9 | 0.9 | 0.9 |
| Non-porous film, 1 g/m2 | 0.4 | 1.4 | 2.0 |
| Membrane, 5 g/m2 (mass assumed) | 5 | 10 | 12 |

Pores add some resistance and mass at ultrasound, and a cavity behind a layer resonates: neither
is in the table.

- **First version**: 0.5 mm steel with 2.5 mm holes, countersunk if the shop can; hydrophobic mesh
  of 32 rayl behind it; a 0.3 mm gasket sheet with a 2 mm hole per microphone, so that the gap is
  not one shared cavity. `microphones.md` models a 0.5 / 2.5 plate with a 0.3 / 2.0 gasket: the
  resonance stays at 31 kHz.
- **Protection**: splash and dust resistant, **claim no IP rating**. Water held by the mesh blocks
  a port until dry. No membrane. The reference claims IP54 with a plate and no membrane seen.
- **Ports are through the board**: rain that passes the mesh reaches the diaphragm. No conformal
  coat in or near the holes.

**What the 32-microphone tile should try**, same mics, phase and gain 10-100 kHz against bare:

| # | Stack | Question |
|---|---|---|
| 1 | bare | reference |
| 2 | mesh 32 rayl flush; spaced 0.3 and 1 mm | is the loss under 1 dB; what the gap does |
| 3 | mesh about 90-160 rayl | does more resistance damp the 36 kHz peak (a gain, if so) |
| 4 | 0.5 mm plate, 2.5 mm holes, mesh, gasket | the proposed stack |
| 5 | same without the gasket | crosstalk and cavity modes |
| 6 | countersunk 1 mm plate | if stiffness needs more |
| 7 | one ePTFE vent sample | confirm that it is unusable |
| 8 | each, wetted and dried | recovery |

## 8. Cost of one unit

Replaces the estimates in `architecture-options.md` 9 (option A). No shipping, duty, tools or
USB-C charger (about $20). Boards come in fives at least: the spares are not counted.

| Item | 128 mics | 208 mics | Basis |
|---|---|---|---|
| Microphones, SPH0655 | 61 | 99 | $99 per 208 (arch); 128 at the same unit price [C] |
| FPGA | 24 | 24 | arch |
| Clocks, FPGA rails, flash, passives | 40 | 40 | [E], arch |
| Boards and assembly: array, carrier | 125 | 130 | [E], arch |
| Host: Dragon Q6A 8 GB | 184 | 184 | third party; EUR 121 where out of stock (`host-options.md`) |
| Storage (SD, UFS or NVMe) | 20 | 20 | [E] |
| Screen | 178 | 178 | [S:rvtb] |
| Camera | 66 | 66 | [S:welec], converted [E] |
| Battery and its connector | 123 | 123 | [S:rrcp]; connector [E] |
| Charger, PD, converters | 25 | 25 | BQ25798, HUSB238 sourced; rest [E] |
| Carrier: PHY, connectors, sensors, audio | 40 | 40 | [E] |
| Cables: HDMI, USB | 15 | 15 | [E] |
| Heatsink and heat path | 20 | 20 | [E] |
| Printed case | 60 | 60 | [E] |
| Front plate, mesh, gasket | 30 | 30 | [E] |
| Inserts, grommets, straps, tripod insert | 20 | 20 | [E] |
| **Total** | **1,031** | **1,074** | |
| With thermal option | 1,211 | 1,254 | [S:therm] |

Screen, host and battery are $485 of it. A Sony L-series battery saves about $90 (spare parts:
charger-side gauge not included).

## 9. Thermal camera (option only)

A USB-C port on top, as the reference: nothing else in the design depends on it.

| Module | Pixels, rate | Linux | Price |
|---|---|---|---|
| **TOPDON TC001** (Tiny1-C core) | 256 x 192, 25 Hz | UVC; open viewers read temperatures; some controls are vendor USB [S:tcapp] | about $180 [S:therm] |
| InfiRay P2 Pro | 256 x 192 | UVC [S:p2] | $239-279, out of stock when checked [S:therm] |
| **Lepton 3.5 + PureThermal 3** | 160 x 120, under 9 Hz | UVC, open firmware | about $172 + $120 [S:therm] |

Buy TC001 for resolution and price; Lepton for a documented, open module that solders in.

## Not checked

- Anything on hardware. Q6A from 6-8.4 V; its power with our load.
- Screen: -B datasheet and drawing, internal PWM frequency, EDID with the Q6A, touch on Linux,
  live stock, sunlight readability.
- Camera: lens and holder size, horizontal FOV, latency, distortion, stock.
- RRC2057 live price and stock, its thermistor, SMBus against `sbs-battery`, bay drawing.
- Sony L-series: certificates, protection, contact parts. Airline and shipping rules.
- Mesh and plate acoustics; a supplier of adhesive-backed mesh and gasket sheets in ones.
- Thermal modules on the Q6A; export terms (GroupGets asks an end use for thermal cores).
- CH224K, AR0234 and Newhaven beyond the figures shown. PLAN.md and CODE.md not updated here.
- Several prices and the power figures of [S:q6apwr] come from search summaries.

## Sources

Extracts: `datasheets/RVT70HSHNWC00.md`, `B0201.md`, `RRC2057.md`, `HUSB238.md`, `BQ25798.md`.

| Key | Source |
|---|---|
| rvt | https://datasheet.octopart.com/RVT70HSHNWC00-Riverdi-datasheet-155733691.pdf |
| rvtb | https://riverdi.com/product/rvt70hshnwc00-b |
| r101 | https://static.chipdip.ru/lib/757/DOC028757961.pdf (RVT101HVHNWC00-B) |
| nhd | https://newhavendisplay.com/content/specs/NHD-7.0-HDMI-HR-RSXP-CTU.pdf |
| nhdp | https://newhavendisplay.com/7-0-inch-ips-capacitive-hdmi-tft-module/ ; https://www.digikey.com/en/products/detail/newhaven-display-intl/NHD-7-0-HDMI-HR-RSXP-CTU/10229807 (search summary) |
| amoled | https://www.waveshare.com/7inch-fhd-amoled.htm |
| b0201 | https://www.uctronics.com/download/Amazon/B0201.pdf |
| welec | https://www.welectron.com/Arducam-B0201-1080P-Low-Light-Wide-Angle-USB-Camera-Module-with-Microphone-for-Computer_1 |
| ar | https://www.arducam.com/arducam-2-3mp-ar0234-color-global-shutter-usb-3-0-camera-module-without-enclosure.html (search summary) |
| m12 | https://www.arducam.com/product/arducam-90-degree-wide-angle-1-2-3-m12-mount-with-lens-adapter-for-raspberry-pi-high-quality-camera/ (a similar lens, 14 x 16.3 mm; search summary) |
| rrc | https://www.farnell.com/datasheets/3098424.pdf |
| rrcp | Mouser and Sager listings as search summaries; https://www.sager.com/product/rrc2057-rrc-power-solutions-inc/5188797 |
| npf | listings as search summaries; https://www.bhphotovideo.com/c/product/1907096-REG/neewer_66606224_tp_f970_np_f970_lithium_battery.html |
| bq | LCSC C2876593, `datasheets/BQ25798.md` |
| bqds | https://www.ti.com/lit/ds/symlink/bq25798.pdf , 7.3.6.4 |
| husb | https://datasheet.lcsc.com/datasheet/pdf/72674abb911931466c12eb9f8308fbe2.pdf |
| husblc | https://www.lcsc.com/product-detail/C7471904.html |
| ch224 | https://www.lcsc.com/product-detail/USB-ICs_WCH-Jiangsu-Qin-Heng-CH224K_C970725.html |
| q6asch | https://dl.radxa.com/dragon/q6a/hw/radxa_dragon_q6a_schematic_v1.21.pdf , sheets "DC-IN" and "PM7250 reserved" |
| q6apwr | https://sbc.compare/radxa-dragon-q6a , https://sbcwiki.com/news/articles/radxa-dragon-q6a-unboxing-and-first-look/ , https://clemmie.fr/radxa-dragon-q6a-blazing-fast-qualcomm-sbc/ |
| sy | https://uploadcdn.oneyac.com/attachments/files/brand_pdf/silergy/2B/53/SILERGY-SY81012VDC.pdf (Rev 0.9, sha256 eb7aa09ad25076e9e1f79ead5bce38763485f16a6cc20b5d8f99912423b1f121) |
| saati | https://marianinc.com/wp-content/uploads/2024/09/SAATIFIL-ACOUSTEX-RANGE_6.pdf |
| gore | https://www.gore.com/sites/default/files/resources/pdf/2025-08/gore-acoustic-design-guide-tech-en.pdf , figure 19 |
| therm | https://computingforgeeks.com/best-thermal-camera/ (prices checked there 2026-11) |
| tcapp | https://github.com/RWS-HeNa93/thermal-imaging-app |
| p2 | https://hackaday.com/2023/06/19/review-infiray-p2-pro-thermal-camera/ |
