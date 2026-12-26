# Power: rails, protection, start-up and shutdown

**To be reworked: the tool pack and its dock are dropped for a smart battery inside the body, and the 12 V rail may go
(`device.md` 6, `PLAN.md`). Below is the design for the tool pack.**

**Proposed instead** (from datasheets, not drawn or checked in detail):

```mermaid
flowchart LR
  U["USB-C, HUSB238<br/>20 V, 45 W"] --> C["BQ25798<br/>charger, power path"]
  P["2054 smart pack<br/>10-16.8 V"] <--> C
  C --> E["TPS26600<br/>eFuse"] --> M["4 V, 5 A or more:<br/>computer module"]
  E --> F["5 V, 3 A:<br/>array, screen"] --> G["2.2 V: array"]
```

- Goes: dock, cell guard, input mux, 12 V rail, INA226 (the pack has its own gauge, 0x0B on SMBus). Stays: eFuse with its
  TVS on every rail, the always-on STM32G031, 2.2 V.
- Pack (Inspired ND2054QE34, RRC2054): 47-49 Wh, 235 g, 4.25-5 A, protects itself against over- and undervoltage,
  overcurrent, short, heat, imbalance. **The MCU must ask it for its charging voltage and current** and set the charger so.
- 45 W runs the camera and charges it; 30 W still runs it and charges slowly.
- **Forced PWM in charger and converters while listening**: in light-load mode they fall to 25 kHz and below. Rerun
  `agent-loop/power/beats.py` with the new frequencies.
- Pack contacts: five blades, 5 mm apart; TE 5787446-1 (straight) or 5787422-1 (right angle), about $2.50. **SDA and SCL are
  swapped between two datasheets**: links for both ways on the board. Whether the output is live without a signal: bench.
- Take 3 cells too (RRC2040, 36 Wh, 85 x 59 x 22 mm): the only other standard size that fits.
- Not read yet: BQ25798's watchdog, defaults, dead-pack behaviour. Not chosen: the module's converter.

---

2026-12-24. **Designed on paper; nothing built or measured.** Pack choice and budget: `device.md` 2.
Tags: **[S]** sourced (extract in `datasheets/`, or the URL given), **[C]** calculated, **[E]**
estimated. Simulations: `agent-loop/power/`.

## 1. Conclusions

- Pack (15.4-21 V) or USB-C (**15 V only**) -> mux -> 12 V for the Dragon Q6A, 5 V for the rest.
- **A converter failing short** meets a TVS and its own eFuse; the MCU (microcontroller) cuts it off.
- **The DeWalt cells are guarded twice, in the dock**: two BQ7791500 protectors, each with its own
  switch in series in the pack's negative lead. No firmware; no cell voltages are read (4).
- **The array board gets 5 V and 2.2 V**, linear regulators only (PHY: RTL8211FD). No charging.

```mermaid
flowchart TD
  D["dock: fuse, 2 x BQ77915, 2 FETs"] -->|"pack +, pack -, TH"| E["TPS26600 eFuse"]
  C["MCU"] -. "SHDN" .-> E
  U["USB-C, HUSB238, 15 V"] --> M["TPS2121 mux"]
  E --> M
  M -->|"INA226"| B12["TPS62933F 12 V"] --> P12["TPS25947, 13.4 V"] --> Q["Q6A J21"]
  M --> B5["TPS62933F 5 V"] --> P5["TPS25947, 5.5 V"]
  P5 --> S["screen"]
  Q -->|"USB"| K["camera, touch, keys, thermal"]
  P5 --> A33["array: LDOs 3.3, 2.5"]
  P5 --> B22["TPS62A02A 2.2 V"] --> A18["array: LDOs 1.8, 1.1"]
```

## 2. Rails of the array board

| Rail | Feeds | Allowed | Typ / peak | Made by |
|---|---|---|---|---|
| 1.8 V mics | 128 or 208 x SPH0655, 13 x LMK1C1104 | 1.65-3.6 V [S]; keep ±3 % | 128: 0.29 / 0.34 A; 208: 0.45 / 0.52 A | 2 x TPS7A2018, half the array each |
| 1.8 V logic | ECP5 banks 0, 1, 6, 7 | 1.71-1.89 V | 0.01 A [E] | one of the two, through a ferrite |
| 1.1 V core | ECP5 VCC | 1.045-1.155 V [S:ecp5] | 0.25 / 0.4 A [E] | TLV75801 from 2.2 V |
| 2.5 V | VCCAUX, bank 2 (RGMII), PHY RGMII I/O | 2.375-2.625 V [S:ecp5] | 0.07 / 0.15 A [E] | TLV75725 from 3.3 V |
| 3.3 V | PHY, VCCIO3 (24 MHz oscillator, 125 MHz from the PHY, LED) and 8, flash, JTAG | PHY 2.97-3.63 V [S:rtl] | 0.22 / 0.32 A [E] | TLV75733 (DYD) from 5 V |
| 1.0 V | PHY core | 0.95-1.05 V [S:rtl] | inside 3.3 V | the PHY's own LDO |

- **Bank voltages** are the table in `gateware/README.md`, "Banks and their supplies": 0, 1, 6, 7 at
  1.8 V, 2 at 2.5 V, 3 and 8 at 3.3 V; the oscillator at 3.3 V, behind a ferrite. At 208 mics each mic
  regulator carries up to 0.28 A of 0.3 (buffers 6-12, 112 mics at 2 mA).
- **Noise at the microphones**: under 30 uVrms to 100 kHz [E]; TPS7A20: 7 uVrms, 60 dB at 100 kHz [S].
- **Sequence** [S:ecp5][S:rtl]: ECP5 wants VCCIO8 before the core: core LDO's EN from 3.3 V through
  10k and 2.2 uF, so that it waits for 3.3 V even when that rises slowly; LDO start-up (0.5 ms) meets the ECP5 ramp limits. PHY wants 3.3 V rising in
  0.5-100 ms (0.1-0.5 conditionally: **measure**), 100 ms off before the next start (MCU waits 1 s),
  and `PHYRSTB` low until 2.5 V is up: 4.7k down, the gateware holds it 10 ms. Mic LDOs: EN to input.
- **PHY straps**, each through 4.7k [S:rtl]: `CFG_EXT`, `CFG_LDO0` to 3.3 V, `CFG_LDO1` to ground
  (external 2.5 V I/O); `TXDLY`, `RXDLY` to 2.5 V. RTL8211FD is 0-70 C: FDI if hotter.
- **Connector**: 2 x 5 V, 2 x 2.2 V, 8 x GND (plus JTAG; `array-board.md` 6). **Capacitors**: LDO 1 uF in; TPS7A20 1 uF
  out, TLV75x 10 uF out; 0.1 uF at each supply pin [E]; no Class 2 ceramic within 10 mm of a microphone.
  TLV75801: 10k / 10k, 1.10 V [S].
- **Heat at 50 C** [C]: under 50 K rise, but for the 3.3 V LDO, which also carries the 2.5 V: 0.47 A,
  0.8 W at peak, 48-74 K at 60-93 C/W, limit 125 C. Its pad needs copper on two layers and vias.

## 3. Carrier, part by part (schematic values)

**Pack input**: SMBJ24CA to ground (bidirectional; clamps about 39 V, eFuse stands 62) [E].

**TPS26600** (`TPS2660.md`)
- One string from pack + to `RTN`: **2.05 M** to `UVLO`, **39.2 k** to `OVP`, **118 k** to `RTN`.
  On 16.2-17.5 V, off 14.9-16.1 V, overvoltage 21.5-23.4 V [C]; 9.5 uA. A full pack is 21.0 V.
  **No capacitor on this string**: it would slow the overvoltage cut to milliseconds.
- `ILIM` 5.36 k: 2.23 A (2.11-2.35). `MODE` 402 k: current limit, latched. `dVdT` 22 nF.
  `IN` 0.1 uF 100 V, `OUT` 1 uF 50 V. `RTN` is its own copper, not ground. `FLT` unused.
- `SHDN` - 33 k - an open-drain MCU pin (10 uA at most: it reads low [S]).

**HUSB238** (`HUSB238.md`): `VSET` 14 k (15 V), `ISET` 10.5 k (2 A). VBUS: SMBJ16A, 4.7 uF 35 V.
A source without 15 V at 2 A gets its best lower voltage (**12 V** if offered at 2 A): the MCU keeps
the converters off below 13.5 V with no pack. A non-negotiating 20 V source may burn the SMBJ16A.

**TPS2121** (`TPS2121.md`): `IN1` USB, `IN2` pack.
- `PR1` 100 k / 10 k from USB, `CP2` 17.4 k / 10 k from an MCU pin (1.2 V while running), **0.1 %**:
  USB wins above 13.1-13.9 V [C], so 12 V never does and 14.25 V always does.
- `OV1` 1.6 M / 100 k (USB cut at 18 V); an MCU pin drives it high through a 1N4148W to **disconnect
  USB**. `OV2` to ground. `ILIM` 31.6 k (3.5 A). `SS` 100 nF. `IN2` 1 uF 50 V.
- `OUT`: 47 uF 35 V polymer, then a 10 mOhm 2512 shunt for the INA226. With the camera off and no
  pack it follows the PD step to 15 V with no soft start, up to 1.4 A [C]: **try several chargers**.

**12 V and 5 V: TPS62933F** (`TPS62933.md`), `SS` 33 nF (5 ms), `BST` 100 nF, `EN` 100 k to ground
and an MCU pin, input 2 x 10 uF 50 V + 0.1 uF.

| | `RT` | R top / bottom | L, saturation 5 A or more | Ripple, peak | Output | TVS |
|---|---|---|---|---|---|---|
| 12 V | 22.1 k: 920 kHz | 140 k / 10 k = 12.0 V | 8.2 uH | 0.7 A p-p, 1.4 A at 1 A | **6 x** 22 uF **35 V** | SMBJ15A |
| 5 V | 34.0 k: 620 kHz | 52.3 k / 10 k = 4.98 V | 6.8 uH | 0.9 A p-p, 2.8 A at 2.3 A | 3 x 22 uF 25 V | SMBJ6.0A |

- `RT` interpolated from the datasheet's points [C].
- **Feed-forward, across the top feedback resistor**: 12 V **150 pF C0G in series with 68 k**; 5 V
  **100 pF C0G**, with a place for a series resistor (0 Ohm). Loop: below. The 12 V ceramics must keep
  20 uF at bias (TI: 5 uF of each 22 uF 35 V 1206 at 12 V).
- **Why these frequencies** (`beats.py`, ±10 %): no product up to order 3 of the three converters
  falls in 0-100 kHz. **Remaining**: 3 x 920 - 2400 (order 4); 3 x 620 - 2 x 920 and 4 x 620 - 2400
  (order 5); the Q6A's converters, frequencies not well known.
- **Against the 4.8 / 3.84 MHz mic clock**: 2 x 2400 - 4800 (order 3, the 2.2 V converter); from order
  5: 4 x 920 - 3840, 5 x 920 - 4800, 6 or 7 x 620. A **ferrite footprint before each mic LDO**; listen.
- 12 V off-time on a 14.25 V source is 156 ns, the limit 140 [C]: a long cable may lower its frequency.

**TPS259470A after each** (`TPS25947.md`): `EN` 470 k to `IN`, `ITIMER` open, 0.1 uF in.
`dVdT` **3300 pF**: about 0.5 V/ms, under 0.2 A into the capacitors below; open, it would ask 4 A and
restart. The MCU ignores the eFuse signals for 40 ms after `EN`.
`FLT` and `AUXOFF` of both, all four open drains, wired to one MCU pin with 100 k to 3.3 V
(overvoltage shows on `AUXOFF`, not on `FLT`).

| | `OVLO` divider, **0.1 %** | Cuts at | `ILM` | `OUT` |
|---|---|---|---|---|
| 12 V | 102 k / 10 k | 13.25-13.7 V | 1.65 k: 2.0 A | **100 uF 25 V polymer** |
| 5 V | 35.7 k / 10 k | 5.41-5.59 V | 750 Ohm: 4.4 A | **330 uF 6.3 V polymer**, ESR 15 mOhm or less |

**2.2 V: TPS62A02A** (`TPS62A02.md`), forced PWM 2.4 MHz: 267 k / 100 k (2.20 V), 1.0 uH (saturation
3 A or more), 10 uF in, 2 x 22 uF out, `EN` to `IN`.

**INA226**: across the shunt, 3.3 V, I2C with 4.7 k pull-ups.

**Loop and start with the capacitors behind the eFuses** [C] (`loop.py`: TI's model, SLUAAG4; against
TI's bench it reads -1 to +7 degrees at five points, so 50 may be 43, and 12 too low at the sixth).
Lowest phase margin over all tolerances, ESR, load, 0-100 uF
more downstream, eFuse on or off; in brackets with the converter's gain 30 % off (our guess):

| | Capacitors and resistors above | Without feed-forward, 3 ceramics |
|---|---|---|
| 12 V | **53** (46) | 31 (26) |
| 5 V | **50** (41) | 41 (34) |

- Typical parts, full load: 70-98 degrees (12 V), 72-88 (5 V). The polymer is still capacitive at the
  7-15 kHz crossover: the eFuse and ESR do not hide it. **No evaluation board needed**; load steps on
  the first board, with the footprints to tune.
- Start: soft start 4-6 ms into the ceramics, then the eFuse at 0.6 V/ms: under 0.3 A into the rest.

### A converter failing short while it runs
The Q6A's `J21` goes straight to its SY81012 buck: 16 V maximum, 17 V absolute [S:q6a]. The eFuse
opens after its overvoltage delay (1.2 us **typical, no maximum**); the inductor then rings into the
output capacitors, which is what the TVS is for. `buck_short.py --worst`, 128 corners, with the delay
at 3 us, the saturated inductor down to 10 %, a 23.4 V source behind 0.05 Ohm:

| Worst peak | eFuse `IN` (28 V abs) | eFuse `OUT` | needs at `OUT`, effective | without the TVS |
|---|---|---|---|---|
| 12 V rail | 27.0 V | 15.3 V (Q6A 16) | 47 uF | `IN` 34.7 V |
| 5 V rail | 14.1 V | 5.8 V (3.3 V regulator 6.0) | 220 uF | `IN` 34.4 V |

- **The fitted capacitors are part of the protection**: the 100 and 330 uF keep their minimum with 20 %
  tolerance; capacitance behind a cable is not counted. ESR adds about 0.1 V [E]. Check load steps.
- Assumed: the low-side switch never helps, no wiring inductance (nothing under 1 us is shown).
- Then the TVS sits on the pack's 21 V (17-43 W). The MCU sees the eFuse signal and within ms sets
  `SHDN` low, converters off, USB off, red light, latched. With a dead MCU the TVS fails
  short and the pack eFuse limits and latches.
- Screen and camera limits are unpublished. A second fault (eFuse shorted too) is not covered. Cover
  the Q6A's own USB-C, which reaches the same node.

## 4. Cell guard (DeWalt dock)

**Two identical channels, no firmware.** Each BQ7791500 watches all five cells and drives its own
N-FET; the FETs are in series between cell B- and `PACK-`, the camera's ground. Either one cuts.
The first design (one protector, a BQ76920 read by the MCU, a start-up test) against this one:

| | Protector + monitor + MCU | **Two protectors (chosen)** |
|---|---|---|
| Parts, dock to carrier | 2 ICs, 2 transistors, test firmware; 7 wires | 2 ICs, 2 FETs, 2 zeners; **3 wires** |
| Cost of those [C] | $4.07 | $3.86 |
| One fault | covered; most are found at the next start | covered; **a dead channel stays hidden** until tested |
| Lost | | cell voltages: gauge, warning before a weak cell cuts, start-up proof |
| Risks | firmware, I2C, balance switches, wrong build | both channels alike: one wrong idea hits both |

**Recommended: two protectors.** Strangers can build and test it with a supply and resistors.

**Dock board** (fuse in `PACK+`, holder, two channels); 1 % resistors:
- **Each tap, shared**: 1 k **0.5 W** from the contact, 0.1 uF between neighbouring nodes, a BAT54 from
  B- to each node above B- (3 x BAT54A), so no pin goes more than a diode below ground. A shorted
  capacitor or clamp draws 2-21 mA (0.44 W).
- **Each BQ7791500** (`BQ77915.md`): `VC5`..`VC0` on the nodes; its own `VDD` 1 k from B+, 1 uF 50 V.
  `VSS`, `SRP`, `SRN`, `CTRC` to B-; `CTRD` 100 k to B-, and a **test button** from B+ through 470 k
  to it (2.7-3.7 V; it switches off above 2.04 V [S]). `CBI` open (**balancing off**), `CCFG` open (5 cells).
  `LD` 470 k to B- (under-voltage recovers on voltage alone, 3.3 V). `VTB` - 10 k - `TS` - 10 k - B-.
  `PRES` from `VDD` 4.7 M / 2.2 M. `CHG`, `CBO`, `LPWR`, `OCDP` open.
- **FETs** (NCE6050KA, 60 V, 20 mOhm): `Q1` source B-, drain `MID`; `Q2` source `MID`, drain `PACK-`.
  Each gate 15 k from its `DSG` and 1 M to its source. **`Q2` also has two 15 V zeners back to back,
  gate to source**: its source is not the protector's ground. One zener would leak mA around `Q1` if
  `Q2` shorted. Test pads B-, `MID`, `PACK-`.
- **Nothing else joins cell B- to the carrier** (screws, shields); keep B- and `PACK-` copper apart.
- A short of the pack wires blows the 5 A fuse; the FETs carry it easily [E]. Coat the board.

| Dock connector (keyed, 4 ways) | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| Signal | `PACK+` | not fitted | `TH` | `PACK-` |

One short between neighbours (3-4) or one open wire gives a dead camera or a refused thermistor.

### Single faults

| Fault (one at a time) | What happens | Noticed by |
|---|---|---|
| One protector cannot switch off (itself, `DSG` stuck high); one FET shorted | the other channel guards | the test buttons |
| One channel does not sense a cell (`VCx`, `CCFG` solder) | the other channel guards | **only the dock test (6)** |
| `Q2` zener shorted or missing | dead camera, or nothing to see: the gate is unprotected | diode test at build |
| Test button stuck or wet | that channel is off: dead camera | at once |
| One protector dead or stuck low; FET open; gate resistor open | camera dead or the 1 M turns the FET off | at once |
| Tap contact or resistor open | open wire in both: off within 30 s [S] | the camera stops |
| Tap capacitor or clamp shorted | a cell reads empty: off; 2-21 mA from some cells while the pack stays in | take the pack out |
| Water or solder: neighbouring taps | cell reads wrong, low side of one: off | the camera stops |
| Water or metal: B- to `PACK-` | **both switches bypassed** | dock test; spacing and coating |

- Open wire is a 30-175 nA sink per part [S]; the other part's input leaks up to ±100 nA [S] on the
  same node: **bench an open tap**, and tap contacts made and broken in every order. At insertion `DSG`
  comes on at once [S]: a bad cell is cut after 1 s, an open tap after up to 30 s.
- The protectors cut at 2.9 V a cell with no warning: an unbalanced pack can drop the computer before
  the MCU's 16.3 V halt. Cells are loaded equally (balancing off; BAT54 leakage, 2 uA at worst).
- **Test buttons, before a day's work**: hold one, press power: the camera must not start. Then the
  other. It proves driver and FET of each channel, with no firmware, but not the sensing of cells.
- The 15.4 V cut is no backstop for one weak cell: the others can hold the pack above it.
- **Makita dock**: `PACK+`, `PACK-`, fuse; no taps, so no cell guard beyond the MCU's 16.3 V.

**Drain with the pack left in, off** [C, E]: about 60 uA (eFuse 20, protectors and `PRES` 22, `UVLO`
string 9.5, `TH` 3.8, MCU and regulator 6, TVS 1): **0.27 Ah in six months**. Take the pack out to store.
**Not in that sum**: the rail signals' 100 k to 3.3 V, if the unpowered eFuses hold the pin low
(about 25 uA; **measure**, and pull up from a rail if so), and after a rail fault `USB off`, which
stays driven (27 uA through its 100 k).

## 5. Microcontroller, power-on and shutdown

**STM32G031G8U6** (UFQFPN28), supplied by a **TPS7B8133** (`TPS7B81.md`) through a BAV70 from pack +
and USB; 1 uF 50 V in, 2.2 uF out. In Stop 1 when off (option bit `IWDG_STOP` cleared, or the
watchdog wakes it), with the ADC, INA226 and TMP102 shut down. Firmware, the serial protocol and the
choices made where this section is silent: `../firmware/power/README.md`.

| Pin | Signal and circuit |
|---|---|
| PA0 | button to ground, internal pull-up (wake) |
| PA1 | spare |
| PA4, PA5, PA6 | `TH` to ground 4.7 M / 820 k, 10 nF; pack eFuse output 470 k / 68 k, 10 nF (the pack's voltage); VBUS 470 k / 82 k |
| PC6 | pack eFuse `SHDN` through 33 k (open drain); **driven low first thing at every boot** |
| PA2, PA3, PA7 | UART to 40-pin 18 and 16 (UART6; 100 ohm in PA2's line, 1 k in PA3's; ground 14; 8 and 10 are the boot console); host on: 100 k from the Q6A's 3.3 V (pin 1), 1 M to ground |
| PB0, PB1 | 12 V and 5 V converter `EN` |
| PC14, PA15 | rail eFuse signals (in); USB off (out, `OV1`; PC13-15 must not source current [S]) |
| PB3, PB4 | NTC test current (2N7002, 2.2 k from `TH`); host power key (2N7002 on `J21` pin 3); **both gates 100 k down** |
| PA8; PB6, PB7 | `CP2` divider; I2C1 to INA226 (A0, A1 to ground: 0x40) and the array's TMP102 (0x48) |
| PB5, PB8; PA13, PA14 | LED red, green by the button; programming header |

Pins exist on this package with these functions (ST DS12992 p.33, 36-39). PB2 does not.
- **NTC**: 10 k to B+ in the pack [S:dw]; a 50 ms pulse every 2 s (the pin's RC is 7 ms), R = 2.2 k x
  (Vidle / Vpulsed - 1), both read at `TH` (same divider: its tolerance drops out) [C]. Warn at 55 C,
  halt at 60 (beta 3435 [E]); pin leakage may cost a few K. A dock with no `TH` wire (Makita) needs
  `ntc off` typed once, or it does not start on the pack.
- **Pack voltage is read at the eFuse's output** (PA5), plus 0.15 ohm x the INA226's current while the
  pack feeds (the eFuse's typical; 0.08-0.25 leaves about 0.15 V at 1.5 A). It is there only with
  `SHDN` released, which is when it is judged. Pin leakage (±70 nA worst, DS12992) is 0.03 V here.
  Without the INA226 the pack reads low by the drop, about 0.2 V: warning and halt come that much
  early, and there is no gauge current, minutes, resistance or weak-pack halt.
- **Press** (0.3 s): `SHDN` released, pack at 16.3 V or more at the eFuse's output (it may not turn
  on below 17.5 V: then it reads nothing), or USB at 13.5 V or more. 5 V on; 100 ms; 12 V on; if the
  host's 3.3 V is not there 3 s later, pulse its power key 200 ms (**measure** how long the Q6A takes:
  if more than 3 s, the pulse may switch it off). A weak source and no pack: red blink.
- **Rail signals**: one pin for both, low until the 12 V eFuse is up: expected good 200 ms after the
  start, then low for 2 ms latches.
- **Short press when on**: "halt" over UART, a host service runs `poweroff`; when the host's 3.3 V
  falls (or after 30 s) 12 V and 5 V off, `SHDN` low. **Hold 6 s**: off at once.
  5 V stays off 1 s before a restart. A short press is 0.3-6 s, acted on at release.
- **Host's 3.3 V falls with nothing asked** (it shut itself down): off after 5 s, so that a reboot
  may pass (**measure** whether pin 1 drops in one). A host that never comes up: stays on.
- **Pack low**: warn below 17 V; halt after 5 s below **16.3 V** (the
  eFuse may cut anywhere up to 16.1 V, and may not turn on below 17.5 V).
- **eFuse output gone while running**: converters off, latched, so a recovering pack does not cycle
  the host. A new press starts again. **Pack pulled** without USB: power stops at once; the
  filesystem must survive that.
- **A latched fault** (this or the rail signals) shows red for a minute, then dark: the pack may be
  nearly empty. A short tap shows it again.
- **Gauge** (INA226 and pack voltage): bars and minutes; warn above 0.5 ohm, halt above 1 [E] (it
  takes a load step to measure, so it cannot refuse the start).
- **USB or pack** is inferred from VBUS (13.5 V up, 13 V down), not read from the mux, whose own
  threshold is 13.1-13.9 V: between them the pack rules may be off while the pack feeds.

## 6. Test each unit

Two bench supplies (limit 0.5 A), multimeter, five 100 ohm resistors and a spare, two 1 k **1 W**.
Stop at the first wrong value. No screen, array or computer board until step C4.

**A. Dock alone.** Resistor string on the six contacts, 19 V across it, 1 k from `PACK+` to `PACK-`.
1. Output 19 V.
2. Clip `Q1` out (B- to `MID`), which leaves channel 2. 100 ohm across each of the **five** resistors in
   turn (that "cell" reads 2.1 V): output under 1 V within 2 s, back when removed. Lift each of the
   **four** inner tap leads in turn: under 1 V within 30 s.
3. Move the clip to `MID`-`PACK-` (channel 1) and repeat step 2. Remove the clip: 19 V.
4. Hold each test button: output gone. Dock unpowered, ohmmeter B- to `MID` and `MID` to `PACK-`: neither
   near 0 (a clip left on, or a shorted FET, hides a channel). Diode-test both zeners.
   Repeat A after water or a repair, and once a year: only it proves that every cell is watched.

**B. Carrier, unpowered.** Ohmmeter and eye: `ILIM`, both `ILM`, both `OVLO`, `OV1`, `PR1`, `CP2`
resistors; each TVS fitted, right type and way round; polymer capacitors 100 and 330 uF.

**C. Carrier powered**, dock not connected, MCU not programmed (test points on every node named).
1. Pack input, 1 k on the eFuse output. Raise from 14 V: output at 16.2-17.5 V. Lower: gone at
   14.9-16.1 V. Raise: gone at 21.5-23.4 V. Do not exceed 24 V.
2. At 18 V, converter `EN` to 3.3 V: 11.7-12.3 V, 4.9-5.1 V, then 2.2 V; **12 V on pin 1 of the
   `J21` plug, ground on pin 2**.
3. Power off, `EN` to ground, 1 k on each rail eFuse output. Second supply into the **12 V converter
   output**, raise from 12 V: eFuse output gone at 13.25-13.7 V, do not pass 14.5 V. The same on 5 V:
   gone at 5.4-5.6 V, do not pass 6.0 V. **A rail that does not cut is not used.**
4. Program. 19.0 V on the pack input, **10 k from `TH` to it**, serial adapter on 40-pin header pins
   16, 18, 14 with its 3.3 V on the host-on line (PA2 is silent without). Press; once green, type
   `cal <mV read on the multimeter>` (accepted only while on; stored). Dock, pack: press, green.
   USB-C charger alone: starts. Then screen and array; measure 5 V. Last, the Q6A.

## 7. Worst cases [C unless said]

| Case | Check |
|---|---|
| Full pack 21.0 V | eFuse cut-off 21.5 minimum; TPS2121 22 V recommended, 24 absolute; converters 30 V |
| USB 15 V +5 % = 15.75 V | under `OV1` 18 V; attach is at 5 V [E] |
| Pack plug ringing | TVS 39 V; eFuse 62, MCU regulator 45. Guard ICs (36 V) behind their filters; FETs 60 V |
| Pack reversed | eFuse blocks; `SHDN` (33 k) limits the current into its `RTN`-referred pin |
| 15.4 V, peak 25 W | 1.62 A, limit 2.11 minimum. 1000 nit screen: 29 W, 1.87 A |
| USB 14.25 V, peak | 1.75 A of 2 A. **1000 nit screen at peak: 2.0 A, the whole contract** |
| 50 C: 5 V converter at 2.3 A | about 1 W, 60 K rise at 60 C/W (TI's board): 110 C of 125. **At 3 A (1000 nit peak) over 125 C: rework the 5 V rail before fitting that screen** |

## 8. Parts (LCSC, 2026-12-24: price of one, stock)

| Part | Qty | $ | Stock | Extract |
|---|---|---|---|---|
| TPS26600PWPR C544399; TPS2121RUXR C485916; HUSB238_002DD C7471904 | 1 each | 1.54, 0.85, 0.59 | 5548 up | `TPS2660.md`, `TPS2121.md`, `HUSB238.md` |
| TPS62933FDRLR C5219272; TPS259470ARPWR C3662799 | 2 + 2 | 1.13, 1.48 | 3702, 6034 | `TPS62933.md`, `TPS25947.md` |
| TPS62A02APDDCR C25687169; TPS7A2018PDBVR C963430 | 1 + 2 | 0.23, 0.25 | 1830, 29390 | `TPS62A02.md`, `TPS7A20.md` |
| TLV75801PDRVR C2876308; TLV75725PDBVR C2872563; TLV75733PDYDR C22399950 | 1 each | 0.30, 0.23, 0.30 | **290**, **750**, 13690 | `TLV75x.md` |
| BQ7791500PWR C2876946 (dock) | 2 | 1.68 | **229** | `BQ77915.md` |
| NCE6050KA C96013; BZT52C15 C19077412 (dock) | 2 + 2 | 0.23, 0.02 | 36575 up | `NCE6050KA.md` |
| STM32G031G8U6 C432211; TPS7B8133DRVR C2876250 | 1 + 1 | 1.05, 1.31 | 21488, **182** | `TPS7B81.md` |
| INA226AIDGSR C49851; 2N7002 | 1 + 2 | 0.67 | 1007 up | |
| SMBJ15A C188412; SMBJ6.0A C19077560; SMBJ24CA C19077579; SMBJ16A C353386 | 1 each | 0.05 | 51730 up | |
| BAT54A C181199; BAV70; 1N4148W | 3 + 1 + 2 | 0.02 | | |
| Littelfuse 0297005.WXNV C151093; 10 mOhm 2512 C5375464 | 1 + 1 | 0.10, 0.05 | 8795, 227900 | |

ICs about $18 [C]. RTL8211FD-CG (C2687133, $2.33, 10677) replaces the RTL8211F-CG ($1.27).
Inductors, capacitors, connectors: values above, parts chosen with the layout.

**Charging** is not in the camera. Never through + and - alone (one dead cell group, seen [S:dw], puts
5.1 V on the others); with the taps possible (`datasheets/BQ25756.md`, about $40 [E]).
Sources: **ecp5** Lattice FPGA-DS-02012-3.4; **rtl** `datasheets/RTL8211F.md`; **q6a**
https://dl.radxa.com/dragon/q6a/hw/radxa_dragon_q6a_schematic_v1.21.pdf p.28; **q6adoc**
https://docs.radxa.com/en/dragon/q6a/hardware-use/power-header and `.../pin-gpio`; **dw**
https://www.sevarg.net/2016/09/11/dewalt-20v-max-30ah-battery-pack/ and 2017/05/13. TVS values are
LCSC listing data.

## Reviewed

A reader who had not seen the reasoning checked it three times against the datasheets (23, 13 and 7
findings, all worked in). Verdict: **the schematic can be drawn from it**.
- Found right: eFuse modes and start-up; mux modes; the protector's variant and pins; off-time, LDO
  headroom, FPGA and PHY sequencing; simulation and beat frequencies reproduce; MCU pins exist.
- The second reader's findings on the cell monitor, its test and its wires are gone with the monitor.
- The two-protector guard: gate drive holds in every state, no single fault opens both channels
  except water across both switches, and the two cannot hide an open tap from each other.
- Since then, not seen by that reader: the converters' loop with 100 and 330 uF behind them (3) and the
  changes from it. The 12 V result was computed a second time, separately, and agrees. Nothing has to
  be measured before layout.
- Only a bench settles: **DeWalt's contacts** and their order; open-tap detection with two protectors;
  converter-short peaks and eFuse delay; buck load steps and mic tones; PD with real chargers; NTC; Q6A
  (starts on 12 V, halt, UART, boot current against 2 A); FPGA and PHY currents; noise; temperatures.
  Looked at by nobody: ESD, EMC, connector ratings.
