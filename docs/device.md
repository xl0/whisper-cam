# The device around the array: screen, camera, power, noise, case, front, thermal

Checked 2026-12-24, quantity 1, USD. Nothing was built or measured.

Tags: **[S:x]** sourced, key in "Sources". **[C]** calculated here. **[E]** estimated, no source.

## 1. Conclusions

| Part | First choice | Price | Alternative | Price |
|---|---|---|---|---|
| Screen | Waveshare **8DP-CAPLCD**: 8 in, 1280 x 800, 400 nit, bonded touch, HDMI [S:ws8w] | $73.99 [S:ws8] | Outdoors: 4D Systems **4DHDMI-80-1280-800-CT-EAR-1000**, 1000 nit [S:4dds] | $124.95 [S:4ddk] |
| Camera | Arducam **B0201**: IMX291 UVC, 120 deg diagonal, M12 [S:b0201] | EUR 63.90 with VAT, "soon in stock" [S:welec] | Arducam AR0234 USB 3, global shutter, 95 deg (narrower: change lens) [S:ar] | $139.99 [S:ar] |
| Battery | **18 V tool pack** you own, in a **Makita LXT dock** first; no charging | $10 dock [C, E]; 2 packs + charger $70-200 [s:gench] [s:mkkit] | DeWalt dock that also charges from USB-C (2.5) | about +$40 [C, E] |
| Charger | the pack's own | $0 | **BQ25756 + BQ77915** on the DeWalt dock only | $6.83 [S:lc] |
| USB-C PD | **HUSB238**, standalone sink, 20 V else 15 V [S:husb] | $0.59 [S:lc] | CH224K [S:ch224] | not checked |
| Power chain | **TPS26600** eFuse, **TPS2121** mux, **TPS62933F** bucks to 12 V and 5 V | about $5 for the four ICs [C] | none picked | |
| Case | Printed shell (MJF PA12 or PETG), finned aluminium on the top edge | about $65 with the grip [E] | Off-the-shelf box with a machined face | not checked |
| Front | 0.5 mm laser-cut steel, 2.5 mm holes, hydrophobic mesh, 0.3 mm gasket sheet | about $30 [E] | Bare board face and mesh only | about $10 [E] |
| Thermal (option) | TOPDON TC001, 256 x 192, USB [S:therm] | about $180 [S:therm] | FLIR Lepton 3.5 + PureThermal 3, 160 x 120 [S:therm] | about $292 [S:therm] |

- **One unit: about $810 with 128 microphones, $855 with 208, without a pack** (section 8); two
  generic packs and a charger add about $70, a genuine kit $125-200. The outdoor screen adds $51.
- **Power: 12.3 W typical (128), 13.4 W with the screen at full, 23.5 W peak**, converters included.
  **2.5 h on a genuine 2 Ah pack, 6 h on 5 Ah**; a generic pack 1.5-5 h.
- **About 230 x 175 x 65 mm plus a grip with the pack at its foot; 1.6 kg with a 2 Ah pack, 1.9 kg
  with 5 Ah** [E] (reference: 270 x 190 x 51, 1.5 kg). Either screen fits.
- **Charging in the camera is safe for no pack through + and - alone**, so not for generic packs.

## 2. Power

The camera runs from a **5S lithium-ion power tool pack** (15-21 V) in a dock, with bucks to 12 V
and 5 V. Decided (`PLAN.md`): many people own such a pack. **Assume the pack is a cheap generic
one**: many builders will have those, and everything that protects the camera and the cells must
then be in the camera. **[s:x]** below means a search summary; that page was not opened.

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
| Conversion and protection | 1.4 | 1.5 | 2.4 | [C]: 12 V and 5 V bucks 92 %, the small rails 85 % more, 0.2 W path [E] |
| **Total, from the pack** | **12.3** | **12.6** | **23.5** | [C] |
| Screen at 100 % (outdoors) | **13.4** | **13.7** | | [C] |

With the 1000 nit screen (up to 7.5 W [S:4dds]; 4.5 W at half [E]): about 14 W typical, 17 W at
full, 27 W peak [C]. Peak current at the lowest pack voltage (15.4 V): 1.5 A, 1.8 A with that
screen, under the 2.23 A limit (2.11 minimum) [C].

**Run time** [C], usable energy taken as 85 % of real capacity at 18 V nominal [E]:

| Pack | Real Wh | 128, typical | Screen at 100 % |
|---|---|---|---|
| **Genuine 2 Ah (the normal case)** | 36 | **2.5 h** | 2.3 h |
| Genuine 5 Ah | 90 | 6.2 h | 5.7 h |
| Generic "6 Ah" that holds 1.1 Ah [S:tb] | 20 | 1.4 h | 1.3 h |
| Generic "6 Ah" that holds 3.9 Ah [S:dwc] | 70 | 4.9 h | 4.5 h |

### 2.2 Which pack

**Shapes.** One dock fits one contact shape. Makita LXT (and its copies), DeWalt 20V MAX (sold as
18V XR in Europe [E]), Milwaukee M18, Bosch 18V, Ryobi ONE+, Parkside X20V, Einhell Power X-Change,
and others (HiKOKI, Metabo). Two alliances share a shape across brands: AMPShare (Bosch, 35+ brands)
and CAS (Metabo, 40+) [s:alli].

**How common** (weak evidence):
- US retail, units, Q4 2025: DeWalt 19 %, Ryobi 19 %, Milwaukee 13 % (region not stated on the
  page) [S:ob]. A pro readers' poll: Milwaukee, then Makita, then DeWalt [s:ptr].
- Europe, Japan, Australia: **no figures found**. [E]: Bosch, Makita and DeWalt in trade use;
  Parkside and Einhell at home in Europe; Makita in Japan and Australia.
- Generic packs: **Makita LXT copies appear to be the usual one** [E]: most clone teardowns and
  tests found are LXT, and no-name Chinese tools often use that interface. Not measured; no listing
  counts. DeWalt copies also exist [S:dwc], Ryobi ones too [S:ph].

**Price and weight**, 2026-12-24, one pack. Most are search summaries and move weekly.

| Pack | Small (2 Ah, 36 Wh) | Medium (4-5 Ah) | With charger | Weight 2 / 5 Ah |
|---|---|---|---|---|
| Makita LXT | $75-110 [s:mk2] | 5 Ah $83-90 street [s:mk5], $169 list [S:burns]; GBP 53-64 [s:mkuk] | 2 x 5 Ah + rapid charger $178-199 [s:mkkit] | 0.38 / 0.68 kg [S:mknz] |
| DeWalt | $36 [S:dw2], $85 at Home Depot [S:dw2] | GBP 45-50 [S:ts] | 2 x 5 Ah + charger $125-170 [s:dwkit] | 0.41-0.46 [s:dww] / 0.62 [S:ts] |
| Milwaukee M18 | $34 on sale, $119 list [s:mw] | 5 Ah $70-75 on sale, $170 list [s:mw] | 5 Ah + charger $90-135 [s:mw] | about 0.45 [s:mww] / 0.7 [E] |
| Bosch 18V | $51-89 [s:bo] | EUR 53 up [s:bo] | | [E] as DeWalt |
| Ryobi ONE+ | $37 [s:ry] | 4 Ah $55 [s:ry] | | [E] as DeWalt |
| Parkside X20V | EUR 22, 127 x 52 x 84 mm [S:lidl] | 4 Ah EUR 25-35 [s:lidl4]; often sold out | | 0.44 kg [S:lidl] |
| Einhell | not found | 4 Ah EUR 38-85 [s:ein] | | [E] as DeWalt |
| Third-party for LXT | 2 x "3 Ah" $29-43 [s:gen] | 2 x "6 Ah" EUR 35 [S:tb] | 2 packs + charger $65-77 [s:gench] | as genuine shell [E] |

- **The earlier "$87-170 for a Makita 5 Ah"**: $170 is list price. Street is about $85-90, and in a
  kit with a charger each pack costs well under $100.
- Makita compact packs are 113 x 75 x 45 mm (1.5-2 Ah) [S:mknz].

**Generic packs, what is inside** (few samples):

| Sample | Printed | Measured | Inside |
|---|---|---|---|
| LXT copy, AliExpress, 2025, two packs [S:tb] | 6.0 Ah | 1.1 and 1.3 Ah at 10 A to 12.5 V | 10 unmarked cells; board with the yellow connector; no power MOSFET or fuse seen on the photographed side (our reading of the photos) |
| LXT copy, 9 years old [S:tb] | 4.5 Ah | 2.9 Ah | |
| DeWalt copy, 2021 [S:dwc] | 6.0 Ah | 3.9 Ah | cell taps, ID and a 10k NTC to B+ brought out; no power MOSFET mentioned |

- LXT copies generally have no per-cell wiring, so no balancing [S:ph]; replacement boards do not
  monitor cells [S:es]. Others say every clone has some board that stops at a low voltage [S:ph].
- Genuine against copy in a dead short: copies slower to open, some burning (video, second hand)
  [s:pf].
- **Conclusion: assume the pack does nothing**: no cut-off at low voltage or high current, no fuse,
  no balancing, no thermistor, no data.

### 2.3 What is on the contacts, and what the pack does by itself

| Brand | Contacts besides + and - | Low voltage | Over-current | Overcharge, balance | Temperature | Locks itself |
|---|---|---|---|---|---|---|
| Makita LXT | yellow connector: 1-wire data and enable [S:mkp]; **no taps, no NTC** | the tool cuts, told by the pack [s:star] | counted in the pack [S:mkp]; a fusible link in one old pack [S:sev18] | genuine: per-cell measurement readable over data [S:mkp]; old BL1815 no balance wires [S:sev18] | read over data only [S:mkp] | **yes**: dead on a failure code or bad checksum [S:mkp]; charger rejects [S:obi] |
| Milwaukee M18 | J1, J2 data [S:m18] | the tool cuts [S:htg] | [E] tool | BQ76925 + MCU on board, can balance [S:qg]; users say it does not [s:mbal] | over data [S:m18] | logs abuse and "dumb" charges [S:m18]; **no lockout found** |
| DeWalt 20V / 18V XR | **C1-C4 (every cell tap), TH (10k NTC to B+), ID** [S:sev3] [S:sev13] | **none** [S:sev3] | none; tool | some packs bleed-balance [S:sev3], others leave it to the charger [S:sev13] | TH, one sensor on the board | no |
| Bosch 18V | NTC, tool detect [S:gough] | **none seen** [S:gough] | ceramic fuse [S:gough] | board probably balances [S:gough] | NTC contact | not found |
| Ryobi ONE+ | T contacts [s:ryt] | MOSFETs and protection IC in the pack [S:sevry]; threshold not found | the same, plus a necked strip as fuse [S:sevry] | balance wires to the board [S:sevry] | sensor read by the board | has a permanent failure mode [s:ryl] |
| Parkside X20V | T: 10k NTC through a transistor [S:pks] | **pack only signals** (T floats, about 13 V); **no MOSFET** [S:pks] | unknown [S:pks] | maker says balancing [S:lidl] | T | no |
| Einhell PXC | not found | MOSFET in the pack [S:ein23]; threshold not found | the same [E] | one user report of balancing [S:ein25] | NTC between cells [S:ein23] | not found |
| **Generic** | copies the shape; data usually not answering [E] | **assume none** | **assume none** | **assume none** | **assume none** | no |

The user's memory, checked: **DeWalt brings out the cell taps: yes**. **Makita talks to its charger
and can lock: yes.** Milwaukee talks: yes; locking: not confirmed. None of this is a maker's
document; all of it is teardowns and reverse engineering, often of one old pack.

### 2.4 Discharge: what the camera does by itself

Nothing on this list depends on the pack.

| Danger | In the camera |
|---|---|
| Over-discharge | pack disconnected at **15.4 V** under load, back at 16.7 V (3.1 / 3.3 V per cell); warning from 16.5 V. High on purpose: one weak cell hides in the sum |
| Short circuit, over-current | 5 A automotive blade fuse in the dock's + lead (32 V, 1 kA breaking [E] from the MINI series) before any board; eFuse limit 2.23 A |
| Reverse or wrong contacts | eFuse, -60 V |
| A wrong or higher-voltage pack | eFuse cut-off above 22.4 V |
| Inrush and contact bounce as the pack slides in | eFuse output ramp, bidirectional TVS |
| Drain while off | eFuse shut down: 20 uA, plus divider and MCU, about 50 uA [C, E]: 0.2 Ah in six months. **Still: take the pack out to store it** |
| Heat | at 1.5 A a pack built for 20 A dissipates under 1 W [C]: no sensor needed to discharge |

**Recognising a bad pack** (firmware, current monitor on the rail):
- Internal resistance from the camera's own load steps, dV/dI. A good 5S pack with contacts is about
  0.1-0.25 ohm [E]; warn above 0.5, refuse above 1.
- Count the energy out. After one full run, show "this pack gave 19 Wh".
- A sudden fall towards 15.4 V: save and shut down.
- **Cannot be seen**: cell imbalance, a damaged cell that still conducts, a missing thermistor on a
  contact that does not exist. The one-pack-weak-cell case can still drive that cell below 2.5 V.

### 2.5 Charging from USB-C

**Why a generic pack must not be charged in the camera.** A charger on + and - sees only the sum of
five cells. A measured DeWalt pack had one cell group at 0.02 V [S:sev3]. Charged to 20.5 V, the
four others would be pushed to about **5.1 V each** [C]: fire. Imbalance that is less dramatic does
the same more slowly. A genuine pack may protect or balance itself; a generic one is assumed not to,
and the camera cannot tell them apart. There is **no set of conditions** on two terminals that makes
it safe: not low current, not a timer, not a lower voltage. The LXT shape has no cell taps and no
thermistor contact to add them.

**By pack, in one line each**
- **Generic, any shape through + and -: no.**
- Makita genuine: no. Cell voltages could be read over the reverse-engineered data line [S:mkp], but
  only genuine packs answer, and firmware would be the only protection. Use the Makita charger.
- Milwaukee: the same reasoning [S:m18].
- Bosch, Ryobi, Einhell, Parkside: no. No taps outside.
- DeWalt (genuine, or a copy that really brings out taps and NTC): **possible**, with the dock
  below.
- DeWalt FlexVolt: no (not checked).

**What others do**
- Makers sell USB-C chargers for their own packs: DeWalt DCB094, 100 W, with hot/cold delay
  [S:dcb]; Milwaukee 2847-20, 100 W [S:m2847]. They know their pack.
- Hobby boards (IP2368 and the like) put CC/CV on + and - [S:fiz]: exactly the case above.
- Makita's own USB adapters only take power out [s:adp].
- A 2026 recall of 24 / 48 V garden packs with built-in USB-C charging: 34 reports of smoke or fire
  [S:cpsc]. Charging through a port goes wrong even for companies.

**Options**

| | What | Cost | Verdict |
|---|---|---|---|
| **a. No charging** | the pack's own charger; USB-C runs the camera | $0 | **first build, and the default for good** |
| **b. DeWalt charging dock** | taps and NTC read in hardware; charger on the dock | about +$40 [C, E] | **final device, opt-in**, after fault tests on the bench |
| c. Any brand, "conservatively" | CC/CV on + and - | about +$15 | **rejected**: see above |

**Recommended.** Ship the first build without charging. Add (b) as a second dock for the final
device. The LXT dock has no charger on it, so **a generic LXT pack cannot be charged by mistake, and
no firmware can change that.** If the packs at hand are generic LXT, charge them in the charger they
came with (and do not trust that charger unattended either).

**The DeWalt dock**
- **BQ7791500** across the taps (`datasheets/BQ77915.md`): 4.20 / 2.90 V per cell, open wire,
  over-current, balancing, FETs in the pack's negative lead. No firmware. It also gives the dumb
  pack a per-cell cut-off on discharge.
- **BQ25756** buck-boost charger (`datasheets/BQ25756.md`): 20.5 V (4.1 V per cell, what DeWalt's
  charger was seen to do [S:sev3]), **1 A** (0.5 C for a 2 Ah pack), safety timer.
- Charging happens only if all of these hold, as transistors in series on its CE pin, so any broken
  wire means off: USB present; protector CHG **and** DSG on (so no cell under 2.9 V, none over
  4.2 V); pack thermistor between about 0 and 45 C (window comparator, powered from USB only);
  MCU enable.
- MCU also stops it on: cell over 4.2 V (via the flags), 15.4 V not reached after pre-charge, 3 h
  for 2 Ah or 7 h for 5 Ah, a thermistor reading that never moves (a fitted resistor).
- A pack with a cell under 2.9 V is refused: recover it in the maker's charger or recycle it.

**Times** [C, E]: 2 Ah about 2.5 h, 5 Ah about 6 h. While the camera runs this needs a 45 W source:
the MCU sets the charger's input limit to the contract less the camera's peak (about 0.9 A into the
pack at 45 W). With 30 W, charge only with the camera off.

**The risk, not softened.** This is a home-built lithium charger, built by strangers from our files,
with no UL or IEC test. A tap wired in the wrong order, a solder bridge, a copy pack with fake taps,
a cell damaged inside, or one sensor far from the hot cell can each end in a fire. The protector
cannot see an internal short forming, and the thermistor reads a circuit board, not the cells.
The dock's instructions must say: not unattended, not overnight, on a non-flammable surface, never a
swollen, dropped or wet pack; the maker's charger is the recommended way. If that warning is more
than the project wants to carry, stop at (a).

### 2.6 Circuit

```mermaid
flowchart TD
  P["pack in dock"] --> F["5 A fuse"] --> E["TPS26600<br/>UVLO, limit, ramp"] --> M["TPS2121<br/>USB first"]
  U["USB-C 15/20 V<br/>HUSB238"] --> M
  M --> R(("rail<br/>15-21 V"))
  R --> B12["12 V buck"] --> Q["Q6A J21"]
  R --> B5["5 V buck"] --> S["screen, camera, thermal"]
  B5 --> L["3.3 / 1.1 / 2.2 V bucks, 1.8 V LDO"]
  U -. "DeWalt dock only" .-> C["BQ25756"] -.-> P
```

| Part | Job | Price (1), LCSC stock | Extract |
|---|---|---|---|
| TPS26600PWPR (C544399) | UVLO 15.4 V, OVP 22.4 V, 2.23 A, reverse, ramp, off switch | $1.54, 5548 [S:lc] | `TPS2660.md` |
| TPS2121RUXR (C485916) | USB above about 13.5 V takes over; 5 us | $0.85, 43778 [S:lc] | `TPS2121.md` |
| 2 x TPS62933FDRLR (C5219272) | 12 V and 5 V, 3 A, forced PWM 500 kHz | $1.13, 3702 [S:lc] | `TPS62933.md` |
| HUSB238_002DD (C7471904) | PD sink: 20 V, else 15 V, at 2 A | $0.59, 17411 [S:lc] | `HUSB238.md` |
| INA226AIDGSR (C49851) | rail voltage and current: gauge, resistance | $0.67, 1118 [S:lc] | |
| STM32G031G8U6 (C432211) | power button, shutdown, warnings, charge control | $1.05, 21488 [S:lc] | |
| HT7533-1 (C347186) | always-on 3.3 V for the MCU, from pack or USB through diodes; 30 V input [E] | $0.05, 210240 [S:lc] | |
| SMBJ24CA (C19077579) | TVS on the pack input (USB side: not picked) | $0.05, 297437 [S:lc] | |
| Littelfuse 0297005.WXNV (C151093) | the fuse, in the dock; holder not picked | $0.10, 8795 [S:lc] | |
| Dock only: BQ25756RRVR (C19272232) | charger | $5.15, 3967 [S:lc] | `BQ25756.md` |
| Dock only: BQ7791500PWR (C2876946) | protector | $1.68, 229 [S:lc] | `BQ77915.md` |
| Dock only: 6 x BSZ097N04LS (C412744) | 40 V FETs, charger and protector | $0.52, 813 [S:lc] | |
| Dock only: LM393 (C67470) | thermistor window | $0.06 [S:lc] | |

- **Power path.** Plugging USB-C moves the load off the pack; pulling it moves it back in
  microseconds, as long as a pack is in. So: USB-C alone runs the camera with no pack; packs swap
  with USB-C in, without shutdown. Without USB-C a swap means a shutdown; no bridge cell or
  supercapacitor.
- **Sources** [s:pd]: above 27 W a source offers 15 V, above 45 W also 20 V. **Needed: 30 W or
  more**; 45 W to charge while running. 27 W and smaller give 9 V: ignored, and the screen says so
  if the camera is on a pack. No pack and a weak source: the MCU keeps the bucks off.
- **12 V rail.** The Q6A's `J21` takes it straight to its own buck (SY81012, 3.6-16 V [S:sy])
  [S:q6asch]: as Radxa specifies. The pack rail must never reach it: a failed 12 V buck puts 21 V
  there. A 16 V clamp plus the eFuse is [E], to be designed with the schematic.
- **Gauge.** From voltage under known current, plus energy counted since the pack went in. The pack
  gives no state of charge; cell chemistry is unknown, so show bars and minutes, not percent.
- **Margins that are thin**: TPS2121 is rated 22 V (24 absolute) against a 21 V pack and a 20 V USB
  source: see its extract.

### 2.7 The dock

The carrier is brand-neutral. A **dock** is a printed part with bought terminals, the fuse, and for
DeWalt its board. To the carrier: pack + and -; the charging dock adds USB power, ground, charge
enable and I2C.

**First: Makita LXT.** It is the shape the generic packs most likely have, needs only + and -, has
cheap terminal blocks (about $1, or $13-16 with a shell and leads [s:term]), and its genuine packs
are good ones. Second: DeWalt, for charging. Others: contributions; Parkside and Einhell need only +
and -.

- **Terminals**: bought, never printed or bent from strip. The DeWalt dock needs all eight contacts:
  a charger's replacement terminal block (DCB112/115 type, aftermarket [s:dwt]), not the two-blade
  adapter shells sold everywhere. **Fit and price not checked.**
- **Retention**: the pack's own rails and latch, which the dock must copy. A camera swung by its
  grip must not shed 0.7 kg: print in PA12 or PETG, four screws into the frame, test by dropping a
  dummy.
- **Short circuit**: contacts recessed so that a coin or key cannot bridge them with the pack off; a
  wall between + and -; fuse within a few cm of the + contact; wires in sleeves; nothing metal in
  the pack well. At 21 V, creepage is not the issue (0.5 mm on a dry board is plenty [E]); water and
  metal debris are: keep 5 mm or more between terminals and open downwards so water drains [E]. **A
  pack outdoors is not IP rated: claim nothing.**
- **Copies of packs vary** in rail fit [E]: leave the latch adjustable.

**Where 0.4-0.7 kg goes** [E, C]. Body 1.2 kg with the dock and grip, 8 in screen facing the user.
- **Proposed: the pack is the foot of a pistol grip under the body**, as on a drill, sliding in from
  behind. It counterweights: with the body's weight 12 cm above the hand and the pack 8 cm below,
  the combined centre is 4-7 cm above the hand [C]. It adds no depth, and the camera can stand on
  it.
- On the back: adds 45-65 mm to the depth, moves the weight towards the face and tips the wrist.
- Keep side strap anchors for two hands. Mock it up with a printed shell and a weight before design.

**Patents and names** (public sources; not legal advice, no search of claims)
- Milwaukee's battery adapter patent US7183745: expired (Google's assumption, anticipated 2021)
  [S:pat].
- Makita has sued a seller of replacement packs over patents and marks [s:kas]; Milwaukee won a
  large verdict on battery-pack patents [s:snap]. Neither is about printed docks; **shape and design
  patents on the rails were not checked**.
- Names: "fits Makita LXT packs" is descriptive use. No logos, no brand colours, no "Makita" in a
  product or file name that suggests endorsement. Do not ship third-party CAD without its licence.

### 2.8 Rejected

| Alternative | Why not |
|---|---|
| USB-C power bank | decided for tool packs; a cable or holder, auto-off at low load, a second converter. It still works through the USB-C port, if it gives 15 V |
| Sony NP-F (L-series) pack | 2S: 12 V would need a boost; fewer people own them |
| 12 V tool packs (M12, Bosch 12 V) | 3S; same protection doubts; fewer owners than 18 V |
| Built-in pack with charger | no good pack found in ones; no swapping in the field |

**Air travel**, from 2027: 18 spare batteries and two power banks per passenger, up to 100 Wh each,
in the cabin [S:iata]; a 5 Ah tool pack is 90 Wh. **Safety**: builders buy finished packs, never
cells.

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
| 12 V and 5 V bucks, TPS62933F | 500 kHz, fixed, no spread spectrum [S:tpsb] | no | only the F variant: the others skip pulses or go down to 30 kHz |
| Same at light load (PFM, skip, burst) | anywhere down to audio | **yes** | never; the small rail bucks too |
| Charger on the DeWalt dock, BQ25756 | 400 kHz; **PFM by default** at the end of charge [S:bq756] | **yes if left** | MCU clears `EN_PFM` or feeds a SYNC clock; do not trust maps while charging until measured |
| Pack protector balancing | switches about every 0.5 s [S:bq779] | no | only above 3.8 V per cell; listen for its edges |
| Q6A's input buck | about 1 MHz forced PWM, MODE 62k (table lists 60.4k) [S:sy] | no, if so | listen to it; its PMIC rails are unknown |
| Backlight PWM | not published | **yes, with harmonics** | **measure first.** Try 100 % duty; external PWM as high as the driver takes; else a DC-dimmed driver |
| LCD line rate, 1280 x 800 at 60 Hz | about 51 kHz, 102, at the HDMI timing [C] | **yes** | panel capacitors and glass may sing; distance, and it faces away from the array |
| Array UDP stream, 100 MB/s in 1440-byte packets | about 70 kHz [C] | **yes** | FPGA current per packet: pace and decouple so supply ripple does not follow; do not use jumbo frames (11 kHz) |
| USB high-speed microframes | 8 kHz | **yes** | keep USB cables and VBUS filters off the array board |
| Load steps (GPU 25 maps/s, display 60 Hz) | harmonics into kHz | partly | bulk capacitance at each load, not Class 2 ceramic |
| USB-C charger | seen at 22-36 kHz on the reference (`teardown/`) | **yes** | warn in the UI while plugged in; measure pack-only |

Rules for the later layout:
- Array board gets one clean input: LDO at the array, with over 40 dB rejection at 100 kHz [E], fed
  by a small pre-buck at 1 MHz or more. Ferrite and film or C0G/polymer capacitors after it.
- **No Class 2 ceramic near microphones** (their datasheet says so), and none with ripple on it on
  the array board: they are loudspeakers. Molded inductors, saturation well above peak.
- All bucks and protection on the carrier, the charger on its dock, the pack in the grip: all behind
  the array, never on it.
- No fan, no vibrator, no buzzer.
- Firmware can switch off each source in turn; the array itself is the noise meter. That test goes
  into bring-up.

## 6. Case

```mermaid
flowchart LR
  A["front plate,<br/>gasket, mesh"] --- B["array board 1.0 mm"] --- C["camera, carrier,<br/>Q6A side by side"] --- D["8 in screen"]
  C --- G["grip below,<br/>dock and pack at its foot"]
```

- **Make**: two-part shell, MJF PA12 ordered as a service, or FDM PETG/ASA at home; heat-set
  inserts; front plate laser-cut; dock and grip printed. No machining needed for one unit.
- **Size** [E]: width set by the screen (199 for the wider one + walls), height by the array (132 mm
  disc, about 145 mm board) plus the heatsink, depth by camera behind the array plus the screen:
  about **230 x 175 x 65 mm** without the grip. The pack no longer sits inside.
- **Weight** [E]: screen 400 g, the rest of the body 720 g, dock and grip 100 g: **1.2 kg bare**,
  plus 0.38 kg (2 Ah) or 0.68 kg (5 Ah) [S:mknz]: **1.6 / 1.9 kg**. Leave room for a right-angle
  HDMI and USB plug behind the screen.
- **Grip**: a pistol grip under the body with the pack at its foot (2.7), a strap anchor on each
  side as the reference, and a 1/4-20 insert for a tripod.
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
USB-C charger (30 W or more, about $20). Boards come in fives at least: the spares are not counted.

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
| LXT dock: terminals, fuse, printed part | 10 | 10 | [s:term] [S:lc] [E] |
| Protection, PD, converters, MCU | 18 | 18 | 2.6: ICs $7 sourced; inductors, passives, small rails [E] |
| Carrier: PHY, connectors, sensors, audio | 40 | 40 | [E] |
| Cables: HDMI, USB | 15 | 15 | [E] |
| Heatsink and heat path | 20 | 20 | [E] |
| Printed case and grip | 65 | 65 | [E] |
| Front plate, mesh, gasket | 30 | 30 | [E] |
| Inserts, grommets, straps, tripod insert | 20 | 20 | [E] |
| **Total, pack and charger owned** | **812** | **855** | |
| With two generic packs and charger (+$70) | 882 | 925 | [s:gench]; quality unknown (2.2) |
| With a genuine kit, 2 x 5 Ah and charger (+$199) | 1,011 | 1,054 | [s:mkkit] |
| DeWalt charging dock instead (+$40) | 852 | 895 | [C, E] |
| With thermal option, pack owned (+$180) | 992 | 1,035 | [S:therm] |

Screen, host and dock are $268 of it.

## 9. Thermal camera (option only)

A USB-C port on top, as the reference: nothing else in the design depends on it.

| Module | Pixels, rate | Linux | Price |
|---|---|---|---|
| **TOPDON TC001** (Tiny1-C core) | 256 x 192, 25 Hz | UVC; open viewers read temperatures; some controls are vendor USB [S:tcapp] | about $180 [S:therm] |
| InfiRay P2 Pro | 256 x 192 | UVC [S:p2] | $239-279, out of stock when checked [S:therm] |
| **Lepton 3.5 + PureThermal 3** | 160 x 120, under 9 Hz | UVC, open firmware | about $172 + $120 [S:therm] |

Buy TC001 for resolution and price; Lepton for a documented, open module that solders in.

## Not checked

- Anything on hardware. The Q6A's power with our load.
- Screen: everything on the bench: brightness, PWM frequency, DDC/CI through the RA620, EDID, touch
  on Linux, sunlight, AR film. Power at half brightness is estimated. 4D's mini HDMI cabling.
  Shipping and duty from Waveshare. Field monitors' and marketplace kits' pages were not opened.
- Camera: lens and holder size, horizontal FOV, latency, distortion, stock.
- Power: nothing built or simulated. All divider and timing values; TPS2121 voltage margin and USB
  hot-plug; eFuse with contact bounce; 16 V clamp on the 12 V rail; fuse holder and breaking
  capacity; HT7533 datasheet; inductors; efficiency figures.
- Packs: **no pack was opened or measured by us.** Put the packs at hand on a bench first: capacity,
  resistance, what stops at low voltage, what is on each contact, cells inside.
- Pack facts are teardowns of a few, often old, models. Current DeWalt, Bosch, Einhell and Milwaukee
  boards, any Ryobi threshold, Einhell contacts: not established.
- DeWalt dock: terminal block fit, taps on current and copy packs, two FETs in the pack's negative
  lead with a charger, protector behaviour as contacts make in any order, every fault case.
- Prices and most weights are search summaries. Regional popularity outside the US: nothing found.
- Patents on rail shapes and docks; no claim was read.
- Mesh and plate acoustics; a supplier of adhesive-backed mesh and gasket sheets in ones.
- Thermal modules on the Q6A; export terms (GroupGets asks an end use for thermal cores).
- CH224K and AR0234 beyond the figures shown.
- Several prices and the power figures of [S:q6apwr] come from search summaries.

## Sources

Extracts: `datasheets/8DP-CAPLCD.md`, `4DHDMI-80.md`, `RVT70HSHNWC00.md`, `B0201.md`,
`HUSB238.md`, `TPS2660.md`, `TPS2121.md`, `TPS62933.md`, `BQ25756.md`, `BQ77915.md`
(`BQ25798.md`, `RRC2057.md`: reference, not used).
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
| pks | https://positron96.gitlab.io/projects/parkside-battery-protection |
| iata | https://www.cined.com/flying-with-batteries-2027-iata-power-banks-100-wh-18-spare-batteries/ |
| husb | https://datasheet.lcsc.com/datasheet/pdf/72674abb911931466c12eb9f8308fbe2.pdf |
| ch224 | https://www.lcsc.com/product-detail/USB-ICs_WCH-Jiangsu-Qin-Heng-CH224K_C970725.html |
| q6asch | https://dl.radxa.com/dragon/q6a/hw/radxa_dragon_q6a_schematic_v1.21.pdf , sheets "DC-IN" and "PM7250 reserved" |
| q6apwr | https://sbc.compare/radxa-dragon-q6a , https://sbcwiki.com/news/articles/radxa-dragon-q6a-unboxing-and-first-look/ , https://clemmie.fr/radxa-dragon-q6a-blazing-fast-qualcomm-sbc/ |
| sy | https://uploadcdn.oneyac.com/attachments/files/brand_pdf/silergy/2B/53/SILERGY-SY81012VDC.pdf (Rev 0.9, sha256 eb7aa09ad25076e9e1f79ead5bce38763485f16a6cc20b5d8f99912423b1f121) |
| saati | https://marianinc.com/wp-content/uploads/2024/09/SAATIFIL-ACOUSTEX-RANGE_6.pdf |
| gore | https://www.gore.com/sites/default/files/resources/pdf/2025-08/gore-acoustic-design-guide-tech-en.pdf , figure 19 |
| therm | https://computingforgeeks.com/best-thermal-camera/ (prices checked there 2026-11) |
| tcapp | https://github.com/RWS-HeNa93/thermal-imaging-app |
| p2 | https://hackaday.com/2023/06/19/review-infiray-p2-pro-thermal-camera/ |
| alli | toolcompatibility.com and pyrodice.de guides to AMPShare and CAS |
| ob | https://openbrand.com/newsroom/blog/power-tools-market-trends-infographic |
| ptr | https://www.protoolreviews.com/who-makes-the-best-tools/ |
| mk2 | zoro.com, detailing.com listings of BL1820B |
| mk5 | walmart.com/ip/909385261 and /c/brand/makita-usa-batteries |
| burns | https://www.burnstools.com/bl1850b-18v-lxt-li-ion-battery-5-0ah |
| mkuk | pricespy.co.uk, powertoolsuk.co.uk listings (some years old) |
| mkkit | slickdeals.net deals 20297118, 20363685, Oct-Nov 2026 |
| mknz | https://www.makita.co.nz/products/compare/batteries-18v-li-ion/ |
| dw2 | https://slicehardware.com/power-tool-battery-deals/dewalt-20v-max-2-ah-battery-dcb203-price-history-and-deals-2/ (prices of 2026-12-16) |
| ts | https://www.toolstoreuk.co.uk/dewalt-dcb184-18v-xr-5ah-li-ion-battery/p1842 |
| dwkit | tools.woot.com and walmart.com, DCB205-2CK |
| dww | gexpro.com, icecat.biz listings of DCB203 |
| mw | trackpin.co and camelcamelcamel.com, 48-11-1820, 48-11-1850, 48-59-1850, Dec 2026 |
| mww | retailer listings of 48-11-1820 |
| bo | autoblog.com deal (April 2026), ebay.de listings |
| ry | toolbatteryprices.com, Dec 2026 |
| lidl | https://www.lidl.de/p/parkside-20v-2-ah-akku-pap-20-b1-mit-cell-balancing/p100391931 |
| lidl4 | lidl.de PAP 20 B3 listings; giga.de |
| ein | https://geizhals.at/einhell-power-x-change-werkzeug-akku-18v-4511396-a1619226.html (July 2026) |
| gen | walmart.com/ip/1038870881 and other listings |
| gench | budgetbuzz.deals listings of LXT-compatible 2-packs with charger, Nov-Dec 2026 |
| tb | https://techbotch.org/blog/fake-makita-batteries/ (German, Nov 2025); https://www.eevblog.com/forum/dodgy-technology/aliexpress-makita-batteries-18v-fake/ |
| dwc | https://www.experimental-engineering.co.uk/2021/12/15/dewalt-clone-18v-battery-pack-teardown/ |
| ph | https://www.pistonheads.com/gassing/topic.asp?h=0&f=207&t=2063822 (forum, also page 2) |
| es | https://endless-sphere.com/sphere/threads/5s-20a-bms-boards-for-makita-batteries-clones-worth-installing.119959/ (forum) |
| pf | https://www.projectfarmreviews.com/posts/tool-battery-scam |
| mkp | https://github.com/rosvall/makita-lxt-protocol |
| obi | https://github.com/mnh-jansson/open-battery-information , discussion 141 and issue 110 |
| star | makitatools.com product pages on "Star Protection" |
| sev18 | https://www.sevarg.net/2020/01/18/makita-and-rayovac-battery-pack/ |
| sev3 | https://www.sevarg.net/2016/09/11/dewalt-20v-max-30ah-battery-pack/ |
| sev13 | https://www.sevarg.net/2017/05/13/dewalt-20v-max-13ah-and-18v-nano/ |
| sevry | https://www.sevarg.net/2017/05/21/ryobi-one-lithium-nicd-tool-battery/ |
| ryt | https://www.diyelectriccar.com/threads/ryobi-18v-lithium-battery-internals-and-charging.202243/ |
| ryl | search summary of Ryobi board teardowns |
| m18 | https://github.com/mnh-jansson/m18-protocol (README, m18.py) |
| qg | https://quagmirerepair.com/blogs/projects/milwaukee-m18-battery-reverse-engineering |
| mbal | diysolarforum.com thread 112405 and others |
| htg | https://www.howtogeek.com/why-you-shouldnt-use-power-tool-battery-adapters-with-milwaukee/ (no measurements) |
| gough | https://goughlui.com/2026/12/22/tested-teardown-bosch-18v-starter-set-pba-18v-4-0ah-w-c-battery-al-1830-cv-charger/ |
| ein23 | https://assortedtechstuff.wordpress.com/2023/12/11/einhell-ozito-power-x-change-battery-pack-teardown/ |
| ein25 | https://assortedtechstuff.wordpress.com/2025/09/20/einhell-ozito-power-x-change-battery-pack-teardown-2025-update/ |
| dcb | https://www.dewalt.com/product/dcb094k/usb-charging-kit ; manual N884410 (sha256 dcc88faf963aefdd2b81e188565fcd52a7102126c0b1fc1b65edf390cfe4a479) |
| m2847 | https://www.milwaukeetool.com/products/details/m18-top-off-charger-power-supply/2847-20 |
| fiz | https://github.com/FranzImsch/parkside-adapter |
| adp | search summary of Makita ADP05 / ADP15 pages |
| cpsc | https://www.cpsc.gov/Recalls/2026/Greenworks-Tools-Recalls-24V-and-48V-Kobalt-Yard-Power-Tools-with-USB-C-Batteries-Due-to-Risk-of-Serious-Injury-from-Fire-Hazard |
| lc | LCSC product data, `https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=C...`, 2026-12-24 |
| pd | TI SSZTB41 (search summary) |
| tpsb | `datasheets/TPS62933.md` |
| bq756 | `datasheets/BQ25756.md` |
| bq779 | `datasheets/BQ77915.md` |
| term | eBay, Amazon, AliExpress listings of LXT terminal blocks and adapters |
| dwt | Amazon and AliExpress listings of DCB112/115 terminal holders |
| pat | https://patents.google.com/patent/US7183745 |
| kas | scribd.com/document/340420043, Makita v. Kastar complaint |
| snap | dailyreporter.com, 2017, Milwaukee v. Snap-on |
