# The device around the array: screen, camera, power, noise, case, front, thermal

Checked 2026-12-24, quantity 1, USD. Nothing was built or measured.

Tags: **[S:x]** sourced, key in "Sources". **[C]** calculated here. **[E]** estimated, no source.

## 1. Conclusions

| Part | First choice | Price | Alternative | Price |
|---|---|---|---|---|
| Screen | Waveshare **8DP-CAPLCD**: 8 in, 1280 x 800, 400 nit, bonded touch, HDMI [S:ws8w] | $73.99 [S:ws8] | Outdoors: 4D Systems **4DHDMI-80-1280-800-CT-EAR-1000**, 1000 nit [S:4dds] | $124.95 [S:4ddk] |
| Camera | Arducam **B0201**: IMX291 UVC, 120 deg diagonal, M12 [S:b0201] | EUR 63.90 with VAT, "soon in stock" [S:welec] | Arducam AR0234 USB 3, global shutter, 95 deg (narrower: change lens) [S:ar] | $139.99 [S:ar] |
| Battery | **NP-F (L-series) pack with USB-C** on contacts; first build a USB-C power bank | about $80 [S:neew]; bank $70 [S:ank] | 12 V tool pack module, or a built-in pack (2.5) | $68-125 |
| Charger | none: the pack or bank charges itself | $0 | **BQ25798**, for a built-in pack | $2.85 [S:bq] |
| USB-C PD | **HUSB238**, standalone sink, 12 V or 9 V [S:husb] (replaces HUSB311) | $0.59 [S:husblc] | CH224K [S:ch224] | not checked |
| Host supply | **6-12.6 V rail straight into the Q6A's 12 V header** through two eFuses [S:q6asch] | about $6 [C] | 12 V boost for 2S, if the 6 V test fails | about $3 [E] |
| Case | Printed shell (MJF PA12 or PETG), finned aluminium on the top edge | about $60 [E] | Off-the-shelf box with a machined face | not checked |
| Front | 0.5 mm laser-cut steel, 2.5 mm holes, hydrophobic mesh, 0.3 mm gasket sheet | about $30 [E] | Bare board face and mesh only | about $10 [E] |
| Thermal (option) | TOPDON TC001, 256 x 192, USB [S:therm] | about $180 [S:therm] | FLIR Lepton 3.5 + PureThermal 3, 160 x 120 [S:therm] | about $292 [S:therm] |

- **One unit: about $890 with 128 microphones, $935 with 208** (section 8), against $720 before.
  The outdoor screen adds $51.
- **Power: 11.5 W typical (128), 12.6 W with the screen at full, 22 W peak.** 3.5-3.9 h on 45 Wh
  usable.
- **About 230 x 175 x 65 mm, 1.5 kg** [E] (reference: 270 x 190 x 51, 1.5 kg). Either screen fits.

## 2. Power

### 2.1 Budget, W

| Load | 128, typical | 208, typical | 208, peak | Basis |
|---|---|---|---|---|
| Q6A: GPU beamforming, camera, Ethernet | 5.0 | 5.0 | 12 | [E] from idle 1.7-2.5, CPU load 6-8, Linpack 10.1 [S:q6apwr] |
| Screen, 50 % (typical) / 100 % | 3.0 | 3.0 | 4.0 | 4 W at 5 V [S:ws8w]; at 50 % [E] |
| Microphones, 1.85 mA each, 1.8 V, 4.8 MHz | 0.43 | 0.69 | 0.69 | [C] |
| Clock tree | 0.1 | 0.1 | 0.1 | [E] |
| FPGA and Ethernet PHY | 1.0 | 1.0 | 1.3 | [E] |
| Camera | 1.0 | 1.0 | 1.5 | peak 300 mA at 5 V [S:b0201] |
| Audio, sensors, Wi-Fi | 0.3 | 0.3 | 1.0 | [E] |
| Thermal camera | - | - | 0.5 | [E] |
| Conversion, 12 % of all but the Q6A | 0.7 | 0.7 | 1.2 | [E] |
| **Total** | **11.5** | **11.8** | **22** | [C] |
| Screen at 100 % (outdoors) | **12.6** | **12.9** | | [C] |
| Runtime on 45 Wh usable (90 %) | 3.9 h; 3.6 h bright | 3.8 h; 3.5 h | | [C] |

With the 1000 nit screen (up to 7.5 W [S:4dds]; 4.5 W at half [E]): about 13 W typical, 16.5 W at
full (2.7 h), 26 W peak [C].

Peak is 3.6 A from a 6.2 V pack [C]: inside the eFuse limit of 4.5 A (2.4) and the 10 A a maker
claims for an NP-F pack. With the 1000 nit screen 4.2 A: little margin to the limit.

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

### 2.3 One input, 6-12.6 V: the battery is a module
| Source | Q6A, 3.6-16 V | Needs in the camera |
|---|---|---|
| **2S pack, 6.0-8.4 V** (NP-F, built-in) | direct, **out of spec, to be tested** | screen from the 5 V buck |
| **3S pack, 9-12.6 V** (12 V tool packs, built-in) | direct | the same |
| **USB-C, 9 or 12 V** from a power bank or charger | direct | HUSB238 |
| 4S, V-mount, up to 16.8 V | **over 16 V** | a buck |
| 5S, 18 V tool packs, up to 21 V | **over 16 V** | a buck |

The carrier takes 6-12.6 V and does not care what makes it. It has no charger: a module brings its
own, or the built-in variant adds one. If the Q6A fails at 6 V, 2S needs a 12 V boost (about $3 [E])
and 3S does not.

### 2.4 Chain

```mermaid
flowchart LR
  USB["USB-C"] --> PD["HUSB238<br/>12 V, else 9 V"] --> E1["eFuse<br/>priority"]
  MOD["battery module<br/>2S or 3S"] --> E2["eFuse<br/>UVLO, limit"]
  E1 --> R(("rail<br/>6-12.6 V"))
  E2 --> R
  R --> Q6A["Q6A J21"]
  R --> B5["5 V buck"] --> P["screen, camera,<br/>thermal"]
  R --> B33["3.3 / 1.1 V bucks"] --> F["FPGA, PHY"]
  R --> PRE["2.2 V buck"] --> LDO["1.8 V LDO"] --> M["mics, clock buffers"]
```

- **eFuses**: two TPS25947 (TPS259470: 2.7-23 V, 5.5 A, 28 mOhm, blocks reverse current) [S:tps],
  about $1.3 each [S:tpslc]. USB-C has priority through their `AUXOFF` pin (datasheet 8.2.5), so a
  plugged cable stops the drain on the battery; battery changes then need no shutdown.
- **Undervoltage** [C] from [S:tps]: 1 Mohm on top, 215k below on the carrier: off at 6.2 V, on at
  6.8 V (2S). A 3S module adds 348k in parallel: off at 9.3 V, on at 10.2 V. Current limit 4.5 A
  (750 ohm) [S:tps].
- **HUSB238** (`datasheets/HUSB238.md`), set to 12 V and 2.5 A: 12 V from a bank that has it, else
  9 V, which every 27 W source should offer [C]. Never above the rail's limit.
- A current and voltage monitor (INA219 class) for the gauge and a clean shutdown [E].
- **Parts**: about $6 with the HUSB238 [C, E], against charger, PD and pack electronics before.
- **BQ25798 only for a built-in pack** charged in the camera. It does 2S or 3S by the `PROG`
  resistor: 8.2k or 13.7k at 750 kHz [S:bqds] (`datasheets/BQ25798.md`). Then: watchdog off,
  `PFM_FWD_DIS` = 1, D+/D- detection off. With 27 W in and 12 W used, 3.5 h to full while running
  [E]. It does not charge tool packs: their protection and cell taps belong to their chargers.

### 2.5 Battery

Extra cost: what one builder pays beyond a carrier without any of it, with the $6 input stage.
Hours at 12 W [C]; usable energy taken as 90 % of rated (power bank 85 %, 5S 84 %) [E]. In C and D
a charger (about $50) and a dock are [E].

| Option | Extra cost | Hours | Weight, size | For | Against |
|---|---|---|---|---|---|
| A. Built-in pack + BQ25798 | about $91 [C] | 3.6 (47 Wh) | 280 g, 74 x 57 x 38 [S:ten] | charges in the camera | no good pack found in ones |
| **B. NP-F pack with USB-C** | about $96; plain pack about $58 + charger | 3.5 (47 Wh) to 5.7 (76 Wh claimed) | 380 g, 70 x 39 x 84 [S:neew] | cheap, swaps, many makers, charges itself | 2S: Q6A test; claims unverified |
| C. M12 or Bosch 12 V | about $200; $31 if owned | 2.4 (3 Ah), 4.9 (6 Ah) | 6 Ah: 385 g Bosch [S:bosch]; stem in the grip | 3S, near Radxa's 12 V; best grip | cut-off not to be trusted; one brand |
| D. 18 V tool pack + buck | about $160; $24 if owned | 6 (5 Ah) | 0.6-0.7 kg [S:lxt] | people own them; long | heavy, buck, same protection doubt |
| **E. USB-C power bank** | about $76; $6 if owned | 5 (72 Wh) | 431 g, 158 x 74 x 26 [S:ank] | nothing to design; certified product | cable, noise unknown, auto-off |
| F. V-mount | about $175 [E] | 3.8 (50 Wh) | 340 g [S:vb50] | good USB-C output | over 16 V; price |

**Recommended**
- **First build: E.** No battery or charger in the camera: a bank on a cable or in a holder.
- **Final: B**, an NP-F contact plate on the same input. A pack with its own USB-C port needs no
  charger; any other L-series pack fits too. C stays possible as a second printed module.
- Not swappable (A) loses the second half of a working day: after 3-4 h it is on a cord. Running
  from USB-C while charging solves that at a desk; in the field it means a power bank, which is E.
- **No bridge battery or supercapacitor**: 20 s at 12 W from 12 to 7 V needs about 5 F at 12.6 V
  [C], series cells with balancing. Swap with USB-C plugged, or shut down.

**Tool packs and protection.** No measurement or full teardown of any 12 V pack's cut-off was found.
- Milwaukee: the tool cuts off, not the pack, says one article, without measurements [S:m12p].
- Makita and Bosch: sources contradict each other; Bosch's forum evidence is 18 V [S:boschp].
- Parkside 20 V: the pack flags low voltage on a signal pin and leaves the cut to the load [S:pks].
- So **assume none**: the module needs the undervoltage cut-off and current limit above, a fuse
  (about 7 A), and no charging. This sees the pack, not the cells: one weak cell can still go low,
  and the pack's thermistor is not read. NP-F protection is a maker's claim only (10 A [S:npfa]).

**A: packs sold one at a time** (none found with PCM, thermistor, UN38.3 and 50 Wh together)
- Tenergy 3S2P, $77, 47.5 Wh: PCM (9.0 V, 6.5 A), thermistor on request, UN38.3 not listed [S:ten].
- 2S2P 21700, 72 Wh, $68-84 (Nexus), $125 (MaxAmps, states UN38.3): thermistor not confirmed
  [S:21700]. RS PRO 2S2P 7 Ah, GBP 75 [S:rsp].
- RRC2057 stays the certified fallback: $118, SMBus gauge, `datasheets/RRC2057.md`.

**The rest**
- **B**: Neewer NW-F970U, 76 Wh claimed, USB-C 45 W both ways, $80 [S:neew]; Sony's own is 47 Wh
  [S:sony]; plain third-party packs about $42 [S:npf]. Own printed plate with two contacts, about
  $10 [E]. One user measured 55-57 Wh from packs labelled 47.5 [S:kf]; no lab test found.
- **C, D**: M12 6 Ah about $120 [S:m12b]; Bosch GBA 6 Ah GBP 73 [S:bosch]; Makita 5 Ah $87-170
  [S:lxt]. Printed docks or bought terminal adapters ($12-50). Own adapter: say "fits", no logos,
  patents **not checked**.
- **E**: e.g. Anker A1383, 72 Wh, 12 V and 9 V at 3 A, $70 [S:ank]. Banks switch off below some
  tens of mA [S:anka], so only when the camera sleeps. Plugging another device into a bank can
  drop the output [S:pbr]: use it alone. Its converter is a second noise source: measure.
- **Noise**: A, B and C put cells straight on the rail; D and E add a converter.
- **Supply in five years** [E]: NP-F, tool platforms and banks should last; a given pack listing (A)
  may not. **Safety**: builders buy finished packs, never cells.
- **Transport**: from 2027, two power banks and 18 spare batteries per passenger, up to 100 Wh
  each, cabin only, banks not recharged on board [S:iata]. Shipping a lone pack is dangerous goods:
  builders buy it themselves.

## 3. Screen

Two 8 in, 1280 x 800 IPS modules with the same 172.2 x 107.6 mm active area: HDMI in, touch over
USB, optically bonded, powered by 5 V. One case takes either. Extracts in `datasheets/`.

| | **8DP-CAPLCD** (normal) | **4DHDMI-80 ... -1000** (outdoors) | RVT70HSHNWC00-B (former choice) |
|---|---|---|---|
| Price, stock, 2026-12-24 | $73.99 at the maker, listed in stock [S:ws8] | $124.95, 10 at DigiKey [S:4ddk]; EUR 117.02, 4-8 weeks [S:texim] | $177.68 [S:rvtb] |
| Size, resolution | 8 in, 1280 x 800 | 8 in, 1280 x 800 (panel is 800 x 1280) | 7 in, 1024 x 600 |
| Brightness, maker's figure | 400 nit | 1000 nit | 850 nit |
| Outline, depth, mm | 194 x 119, about 14 [C from S:ws8d] | 198.6 x 124.2, 17 | 180 x 119, 24-25 |
| Power full / half | 4 W / about 3 W [E] | up to 7.5 W (1.5 A) / about 4.5 W [E] | 4.6 / 3.1 W [S:rvt] |
| Brightness from the host | DDC/CI, `ddcutil` [S:ws8w] | datasheet says "DDC", OSD button board | PWM wire |
| Operating temperature | **0 to 60 C** | -20 to 70 C | -20 to 70 C |
| Video, touch plugs | HDMI, USB-C | mini HDMI, USB-C | HDMI, USB-C |

- **Why the Waveshare**: $104 less than the Riverdi, larger, sharper, thinner, documented (drawing,
  STEP, EDID). Indoors 400 nit is enough.
- **Lost against the Riverdi**: half the brightness; the cold and hot ends (0-60 C); an industrial
  datasheet and supply promise; 14 mm of width; weight (406 g against 255 g, maker's figures).
- **The bright one is worth it for outdoor work**: cheaper than the Riverdi and brighter, for 3.5 W
  and $51 more than the Waveshare. 4D Systems sells through DigiKey and RS.
- **Test on arrival, none verified**: `ddcutil` through the Q6A's DP to HDMI bridge (RA620); touch
  as `hid-multitouch`; EDID (the 4D panel may come up as portrait: rotate in the compositor);
  brightness; backlight PWM.

**How much light** [C]. Contrast seen = (L + R E/pi) / (L/1200 + R E/pi): L screen luminance, E
illuminance, R reflectance. Taken: E 2,000 lux overcast, 20,000 shade under a clear sky, 110,000
sun [S:lux]; R 12 % with an air gap, 4.5 % bonded, 1.5 % bonded with anti-reflective (AR) film
[S:refl] [S:dmod]. Text needs about 3:1, comfortable outdoor use 5:1 [S:dmod].

| Light, surface | 400 nit | 600 (reference) | 850 | 1000 |
|---|---|---|---|---|
| Overcast, air gap | 6 | 9 | 12 | 14 |
| Overcast, bonded | 15 | 22 | 30 | 35 |
| Shade, air gap | 1.5 | 1.8 | 2.1 | 2.3 |
| **Shade, bonded** | **2.4** | 3.1 | 4.0 | **4.5** |
| **Shade, bonded + AR film** | **5.2** | 7.2 | 9.8 | **11** |
| Sun, bonded | 1.3 | 1.4 | 1.5 | 1.6 |
| Sun, bonded + AR film | 1.8 | 2.1 | 2.6 | 2.9 |

- So: 400 nit does under cloud, is marginal in open shade and useless in sun. **An AR film (about
  $10 [E], none picked) does as much as 2.5 times the backlight**; a matte anti-glare film only
  spreads the reflection. 1000 nit with the film is the outdoor build.
- The model is all-diffuse. Glass mirrors: held facing the user it mostly shows their own dark
  body (better than the table), and a mirrored sun or bright sky is worse.
- **Sun hood**: keeping direct sun off the glass moves the sun rows to the shade rows. Against the
  sky it does less: a top lip 30 / 50 / 80 mm deep hides 13 / 27 / 44 % of it from the middle of
  the screen [C]. A printed, clip-on part.

**Backlight**: no maker publishes the PWM frequency. 100 % duty has no PWM. The Waveshare wiki shows
where to solder an external PWM [S:ws8w].

**Rejected**
- **Bare panel + generic HDMI board + touch**: not cheaper at quantity 1 and not repeatable (search
  summaries [S:kits]): 8.2 in, 450 nit, board, no touch about $120; 10.1 in, 1000 nit, touch about
  $157; 8 in HDMI touch $45, no nit figure.
- **Tablet or phone spares**: the driver kits found do not carry the touch (iPad), no brightness
  figures, supply of pulled parts.
- **Camera field monitors** (7 in, 2000-2200 nit, $250-370): 16-20 W, and the touch works the
  monitor's own menu; no touch output to a host was found (search summaries [S:field]).
- **Cheap 8 in HDMI monitors** (Elecrow and others): 220-300 nit (search summaries).
- **Waveshare 7 in (7EP-CAPLCD)**: 350 nit [S:ws7]. **7 in AMOLED**, 800 nit, $129.99 [S:amoled]:
  power and full-screen brightness not published, burn-in.
- **4DHDMI 7 in, 1000 nit**: also exists [S:4dds]; no reason over the 8 in.

**DSI, later**: mainline has drivers for the Radxa Display 8 HD and the Waveshare 8 in DSI-Touch-A
[S:lin]; Radxa OS drives the former on the Q6A [S:q6adsi]. To do on mainline: device-tree overlay
(DSI and PHY, panel, backlight, touch), then debug. It would drop the scaler board, but these
panels are 300 and 400 nit [S:q6adsi8] [S:wsdsi]: nothing gained outdoors.

**eDP**: the Q6A has no eDP connector, so it is HDMI plus a scaler board, which is what these
modules are.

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
| Same at light load (PFM, skip, burst) | anywhere down to audio | **yes** | never; BQ25798 `PFM_FWD_DIS` = 1 if fitted |
| Q6A's input buck | about 1 MHz forced PWM, MODE 62k (table lists 60.4k) [S:sy] | no, if so | listen to it; its PMIC rails are unknown |
| Backlight PWM | not published | **yes, with harmonics** | **measure first.** Try 100 % duty; external PWM as high as the driver takes; else a DC-dimmed driver |
| LCD line rate, 1280 x 800 at 60 Hz | about 51 kHz, 102, at the HDMI timing [C] | **yes** | panel capacitors and glass may sing; distance, and it faces away from the array |
| Array UDP stream, 100 MB/s in 1440-byte packets | about 70 kHz [C] | **yes** | FPGA current per packet: pace and decouple so supply ripple does not follow; do not use jumbo frames (11 kHz) |
| USB high-speed microframes | 8 kHz | **yes** | keep USB cables and VBUS filters off the array board |
| Load steps (GPU 25 maps/s, display 60 Hz) | harmonics into kHz | partly | bulk capacitance at each load, not Class 2 ceramic |
| USB-C charger or power bank | seen at 22-36 kHz on the reference (`teardown/`) | **yes** | warn in the UI while plugged in; measure battery-only |

Rules for the later layout:
- Array board gets one clean input: LDO at the array, with over 40 dB rejection at 100 kHz [E], fed
  by a small pre-buck at 1 MHz or more. Ferrite and film or C0G/polymer capacitors after it.
- **No Class 2 ceramic near microphones** (their datasheet says so), and none with ripple on it on
  the array board: they are loudspeakers. Molded inductors, saturation well above peak.
- All bucks, eFuses and the battery on the carrier, behind the array, never on it.
- No fan, no vibrator, no buzzer.
- Firmware can switch off each source in turn; the array itself is the noise meter. That test goes
  into bring-up.

## 6. Case

```mermaid
flowchart LR
  A["front plate,<br/>gasket, mesh"] --- B["array board 1.0 mm"] --- C["camera, carrier,<br/>Q6A and battery side by side"] --- D["8 in screen"]
```

- **Make**: two-part shell, MJF PA12 ordered as a service, or FDM PETG/ASA at home; heat-set
  inserts; front plate laser-cut; battery contacts and bay printed. No machining needed for one unit.
- **Size** [E]: width set by the screen (199 for the wider one + walls), height by the array (132 mm
  disc, about 145 mm board) plus the heatsink, depth by camera or battery behind the array plus the
  screen: about **230 x 175 x 65 mm, 1.5 kg** (screen 400 g, NP-F pack 380 g, the rest [E]). Leave
  room for a right-angle HDMI and USB plug behind the screen. An NP-F pack is
  39 mm thick: whether it fits behind the array is **not checked**; else it hangs under the case.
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
| Screen | 74 | 74 | [S:ws8]; outdoor screen +$51 [S:4ddk] |
| Camera | 66 | 66 | [S:welec], converted [E] |
| Battery (NP-F, USB-C) and contacts | 90 | 90 | [S:neew]; contacts [E] |
| Input stage, PD, converters | 22 | 22 | TPS25947, HUSB238 sourced; rest [E] |
| Carrier: PHY, connectors, sensors, audio | 40 | 40 | [E] |
| Cables: HDMI, USB | 15 | 15 | [E] |
| Heatsink and heat path | 20 | 20 | [E] |
| Printed case | 60 | 60 | [E] |
| Front plate, mesh, gasket | 30 | 30 | [E] |
| Inserts, grommets, straps, tripod insert | 20 | 20 | [E] |
| **Total** | **891** | **934** | |
| With thermal option | 1,071 | 1,114 | [S:therm] |

Screen, host and battery are $348 of it. A power bank for the first build instead of the NP-F pack
and contacts is $20 less, or $90 less if one is at hand.

## 9. Thermal camera (option only)

A USB-C port on top, as the reference: nothing else in the design depends on it.

| Module | Pixels, rate | Linux | Price |
|---|---|---|---|
| **TOPDON TC001** (Tiny1-C core) | 256 x 192, 25 Hz | UVC; open viewers read temperatures; some controls are vendor USB [S:tcapp] | about $180 [S:therm] |
| InfiRay P2 Pro | 256 x 192 | UVC [S:p2] | $239-279, out of stock when checked [S:therm] |
| **Lepton 3.5 + PureThermal 3** | 160 x 120, under 9 Hz | UVC, open firmware | about $172 + $120 [S:therm] |

Buy TC001 for resolution and price; Lepton for a documented, open module that solders in.

## Not checked

- Anything on hardware. Q6A from 6-12.6 V; its power with our load.
- Screen: everything on the bench: brightness, PWM frequency, DDC/CI through the RA620, EDID, touch
  on Linux, sunlight, AR film. Power at half brightness is estimated. 4D's mini HDMI cabling.
  Shipping and duty from Waveshare. Field monitors' and marketplace kits' pages were not opened.
- Camera: lens and holder size, horizontal FOV, latency, distortion, stock.
- Battery: NP-F certificates, real capacity, protection trip and contact parts; the Neewer figures
  and most prices are search summaries. Tool packs' cut-off, on a bench. Power banks' noise and
  port behaviour. TPS25947 priority circuit and inrush; HUSB238 falling back to 9 V on a real
  source. Whether an NP-F pack fits the case. RRC2057 live price. USD from GBP and AUD.
- Mesh and plate acoustics; a supplier of adhesive-backed mesh and gasket sheets in ones.
- Thermal modules on the Q6A; export terms (GroupGets asks an end use for thermal cores).
- CH224K and AR0234 beyond the figures shown. PLAN.md and CODE.md not updated here.
- Several prices and the power figures of [S:q6apwr] come from search summaries.

## Sources

Extracts: `datasheets/8DP-CAPLCD.md`, `4DHDMI-80.md`, `RVT70HSHNWC00.md`, `B0201.md`,
`RRC2057.md`, `HUSB238.md`, `BQ25798.md`.
Listings quoted as "search summary" were not opened.

| Key | Source |
|---|---|
| ws8 | https://www.waveshare.com/8dp-caplcd.htm |
| ws8w | https://www.waveshare.com/wiki/8DP-CAPLCD |
| ws8d | https://files.waveshare.com/wiki/8DP-CAPLCD/8DP-CAPLCD.pdf (drawing, sha256 in the extract) |
| 4dds | https://resources.4dsystems.com.au/datasheets/4dhdmi/4DHDMI_Datasheet_R_1_7.pdf , 4.6 |
| 4ddk | https://www.digikey.com/en/products/detail/4d-systems-pty-ltd/4DHDMI-80-1280-800-CT-EAR-1000/28394392 |
| texim | https://catalogue.texim-europe.com/product/Display-and-Touch-Solutions/Display-Panels/TFT-LCD-Display/detail/4DHDMI-80-1280-800-CT-EAR-1000-4DS |
| rvt | https://datasheet.octopart.com/RVT70HSHNWC00-Riverdi-datasheet-155733691.pdf |
| rvtb | https://riverdi.com/product/rvt70hshnwc00-b |
| lux | https://en.wikipedia.org/wiki/Daylight |
| refl | https://riverdi.com/blog/what-makes-a-monitor-sunlight-readable (a vendor) |
| dmod | https://www.displaymodule.com/blogs/knowledge/sunlight-readable-tft-displays-nits-brightness-contrast-anti-glare (a vendor) |
| kits | eBay 405438018112, 176669986422; ronboelectronics.en.made-in-china.com (search summaries) |
| field | https://feelworld.ltd/products/feelworld-l7-7-inch-2200nits-touchscreen-dslr-camera-field-monitor-aluminium-housing-4k-hdmi-in-out ; https://neewer.com/products/neewer-f700-7-camera-field-touch-screen-monitor-66605230 (search summaries) |
| ws7 | https://www.waveshare.com/wiki/7EP-CAPLCD |
| lin | `panel-jadard-jd9365da-h3.c` in https://github.com/torvalds/linux/tree/master/drivers/gpu/drm/panel |
| q6adsi | https://docs.radxa.com/en/dragon/q6a/hardware-use/mipi-dsi |
| q6adsi8 | https://docs.radxa.com/en/accessories/display/lcd-8-hd/lcd-8-hd-product |
| wsdsi | https://www.waveshare.com/8-dsi-touch-a.htm (search summary) |
| amoled | https://www.waveshare.com/7inch-fhd-amoled.htm |
| b0201 | https://www.uctronics.com/download/Amazon/B0201.pdf |
| welec | https://www.welectron.com/Arducam-B0201-1080P-Low-Light-Wide-Angle-USB-Camera-Module-with-Microphone-for-Computer_1 |
| ar | https://www.arducam.com/arducam-2-3mp-ar0234-color-global-shutter-usb-3-0-camera-module-without-enclosure.html (search summary) |
| m12 | https://www.arducam.com/product/arducam-90-degree-wide-angle-1-2-3-m12-mount-with-lens-adapter-for-raspberry-pi-high-quality-camera/ (a similar lens, 14 x 16.3 mm; search summary) |
| rrc | https://www.farnell.com/datasheets/3098424.pdf |
| neew | https://neewer.com/products/neewer-nw-f970u-10500mah-np-f970-replacement-battery-pd-fast-charging-66607772 ; B&H (search summary) |
| sony | https://www.sony.ca/en/electronics/handycam-camcorders-batteries-chargers/np-f970 (search summary) |
| kf | https://www.kentfaith.com/reviews_17146?page=4 , a user's test (search summary) |
| npfa | https://www.pbtech.co.nz/product/CAASMR04469/SmallRig-NP-F970-USB-C-Rechargeable-Camera-Battery (search summary) |
| ten | https://power.tenergy.com/at-tenergy-li-ion-18650-10-8v-4400mah-rechargeable-battery-pack-w-pcb-3s2p-47-52wh-5-7a-rate/ |
| 21700 | https://nexusbatterysystems.com/collections/21700-packs ; https://maxamps.com/products/li-ion-10000-2s1p-7-2v-battery-pack (search summary) |
| rsp | https://uk.rs-online.com/web/p/rechargeable-battery-packs/2602989 (search summary) |
| m12b | https://www.homedepot.com/p/Milwa.../300069523 and Zoro, 48-11-2460 (search summary) |
| bosch | https://www.bosch-professional.com/gb/en/products/gba-12v-6-0ah-1600A00X7H (search summary) |
| lxt | listings of Makita BL1850B as search summaries; https://www.toolnut.com/products/makita-bl1850b-18v-lxt-5-0ah-battery |
| m12p | https://www.howtogeek.com/why-you-shouldnt-use-power-tool-battery-adapters-with-milwaukee/ |
| boschp | https://www.rc-network.de/threads/schutz-von-bosch-akkupacks.721807/ ; Makita: https://www.printables.com/model/19968 (search summary) |
| pks | https://positron96.gitlab.io/projects/parkside-battery-protection |
| ank | https://service.anker.com/product-description/a085g00000GjEw8AAF ; price: TechRadar (search summary) |
| anka | https://service.anker.com/article-description/What-is-Trickle-Charging-Mode (search summary) |
| pbr | https://forum.gl-inet.com/t/slate-7-reboots-power-drop-when-anything-else-plugged-into-powerbank/66782 (search summary) |
| vb50 | https://www.bhphotovideo.com/c/product/1858099-REG/smallrig_3579b_vb50_mini_v_mount_battery.html (search summary) |
| iata | https://www.cined.com/flying-with-batteries-2027-iata-power-banks-100-wh-18-spare-batteries/ |
| tps | https://www.ti.com/lit/ds/symlink/tps25947.pdf (SLVSFC9C, sha256 8f96de389903091650d4f462dcfad3210071c3ae7093623a7978f34baf8a65b4) |
| tpslc | https://www.lcsc.com/product-detail/C3662799.html , TPS259470ARPWR (search summary) |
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
