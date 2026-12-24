# Power: rails, protection, start-up and shutdown

2026-12-24. **Designed on paper; nothing built, simulated or measured.** Pack choice and budget:
`device.md` 2. Tags: **[S]** sourced (datasheet extract in `datasheets/`, or the URL given), **[C]**
calculated, **[E]** estimated.

## 1. Conclusions

- Pack (15.4-21 V) or USB-C (**15 V only**) -> mux -> 12 V for the Dragon Q6A, 5 V for the rest.
  No charging.
- **Each converter output has its own eFuse**: 12 V cut at 13.4 V, 5 V at 5.6 V. A converter that
  fails short cannot put pack voltage on the host, screen or array.
- **The array board gets 5 V and 2.2 V** and only linear regulators: no inductor near the
  microphones (the PHY is the LDO version, RTL8211FD). One small 2.2 V buck sits on the carrier.
- **Cell guard: a BQ7791500, no firmware**, better than the MCU reading the taps (4).
- USB-C is asked for 15 V, not 20: it keeps the mux inside its 22 V rating, and 30 W is enough.
- Losses are higher than assumed before: **13.0 W typical at 128 microphones** (was 12.3): the
  linear regulators on the array cost 0.8 W [C]. A 3.3 V buck on the carrier would win back 0.3 W.

```mermaid
flowchart TD
  D["dock: fuse, cell guard"] -->|"pack +"| E["TPS26600 eFuse"]
  D -.-> C["guard logic, MCU"]
  C -. "SHDN" .-> E
  U["USB-C, HUSB238, 15 V"] --> M["TPS2121 mux"]
  E --> M
  M -->|"INA226"| B12["TPS62933F 12 V"] --> P12["TPS25947, 13.4 V"] --> Q["Q6A J21"]
  M --> B5["TPS62933F 5 V"] --> P5["TPS25947, 5.6 V"]
  P5 --> S["screen, camera, thermal"]
  P5 --> B22["TPS62A02A 2.2 V"]
  P5 --> A33["array: LDOs 3.3, 2.5"]
  B22 --> A18["array: LDOs 1.8, 1.1"]
```

## 2. Rails of the array board

| Rail | Feeds | Allowed | Typ / peak | Made by | Basis |
|---|---|---|---|---|---|
| 1.8 V mics | 128 or 208 x SPH0655, 13 x LMK1C1104 | 1.65-3.6 V [S]; keep ±3 % | 128: 0.29 / 0.34 A; 208: 0.45 / 0.52 A | 2 x TPS7A2018, half the array each | mics 1.85 typ, 2 max mA [S]; buffers and data lines [E] |
| 1.8 V VCCIO (mic banks) | PDM data in, clocks out | 1.14-3.465 V, same as mics | under 0.05 A | the same, through a ferrite | [E] |
| 1.1 V core | ECP5 VCC | 1.045-1.155 V [S:ecp5] | 0.25 / 0.4 A | TLV75801 from 2.2 V | 77 mA static typ [S:ecp5], rest [E] |
| 2.5 V | VCCAUX, RGMII bank, clock bank, PHY RGMII I/O | 2.375-2.625 V [S:ecp5] | 0.07 / 0.15 A | TLV75725 from 3.3 V | 16 mA static VCCAUX [S:ecp5], rest [E] |
| 3.3 V | PHY analog and digital, VCCIO8, flash, 24 MHz, JTAG | PHY 2.97-3.63 V [S:rtl] | 0.2 / 0.3 A | TLV75733 (DYD) from 5 V | [E] |
| 1.0 V | PHY core | 0.95-1.05 V [S:rtl] | inside 3.3 V | the PHY's own LDO | |

- **Noise at the microphones**: under 30 uVrms, 10 Hz-100 kHz [E] (`tile-requirements.md`); the
  maker gives no supply rejection. TPS7A20: 7 uVrms, 60 dB at 100 kHz, 40 dB at 1 MHz [S].
- **Sequence** [S:ecp5][S:rtl]:
  - ECP5 wants VCCIO8 up before the core: core LDO's EN from 3.3 V through 10k and 220 nF (0.8 ms).
  - All ECP5 ramps 0.01-10 V/ms, VCCAUX under 30 mV/us: LDO start-up (0.5 ms) meets both.
  - PHY wants 3.3 V rising in 0.5-100 ms (from 0.1 ms conditionally), off 100 ms before the next
    start (MCU waits 1 s), external 2.5 V within 5 ms of 3.3 V or `PHYRSTB` low until then: put
    4.7k down on `PHYRSTB` and check the gateware holds it 10 ms.
  - Mic LDOs: EN to input. Mics are idle until the FPGA clocks them.
- **PHY straps** for external 2.5 V I/O: `CFG_EXT` up, `CFG_LDO[1:0]` = 01; `TXDLY`, `RXDLY` up;
  each through 4.7k [S:rtl]. RTL8211FD is rated 0-70 C: the FDI version if the case runs hotter.
- **Connector carrier to array**: 2 x 5 V, 2 x 2.2 V, 4 x GND (plus JTAG). 1 A per rail at most.
- **Capacitors**: LDO 1 uF in, TPS7A20 1 uF out, TLV75x 10 uF out; 0.1 uF at each mic, buffer, PHY
  and FPGA supply pin [E]; no Class 2 bulk ceramic near microphones.
- **TLV75801**: 10k over 10k gives 1.10 V (0.55 V reference) [S]. Heat at 50 C: under 50 K on every
  LDO [C] in the packages named.

## 3. Carrier, part by part (schematic values)

**Pack input**: SMBJ24CA to ground (bidirectional; clamps about 39 V, eFuse stands 62) [E].

**TPS26600** (`TPS2660.md`)
- One string from pack + to `RTN`: **2.05 M** to `UVLO`, **39.2 k** to `OVP`, **118 k** to `RTN`.
  On 16.7 V, off 15.4 V, overvoltage 22.3 V (21.9-22.9) [C]; 9.5 uA. A full pack is 21.0 V.
- `ILIM` 5.36 k: 2.23 A (2.11-2.35). `MODE` 402 k: current limit, latched. `dVdT` 22 nF.
  `IN` 0.1 uF 100 V, `OUT` 1 uF 50 V. `FLT` 100 k to 3.3 V. `SHDN` through 10 k. `RTN` is its own
  copper, not ground.

**HUSB238** (`HUSB238.md`): `VSET` 14 k (15 V), `ISET` 10.5 k (2 A). VBUS: SMBJ16A, 4.7 uF 35 V.
A source without 15 V at 2 A (under 30 W) ends at 9 V or less.

**TPS2121** (`TPS2121.md`): `IN1` USB, `IN2` pack.
- `PR1` 102 k / 10 k from USB: USB wins above 13.5 V. `CP2` 17.4 k / 10 k from an MCU pin (1.2 V,
  high while running: enables 5 us switching). `OV1` 160 k / 10 k (USB cut at 18 V). `OV2` to ground.
- `ILIM` 31.6 k (3.5 A). `SS` 100 nF. `IN2` 1 uF 50 V. `OUT`: 47 uF 35 V polymer, then a 10 mOhm
  2512 shunt for the INA226.

**12 V and 5 V: TPS62933F** (`TPS62933.md`), `RT` open (500 kHz), `SS` 33 nF (5 ms), `BST` 100 nF,
`EN` 100 k to ground and an MCU pin, input 2 x 10 uF 50 V + 0.1 uF.

| | R top / bottom | L, saturation 5 A or more | Ripple, peak current | Output |
|---|---|---|---|---|
| 12 V | 140 k / 10 k = 12.0 V | 12 uH | 0.9 A p-p, 1.5 A at 1 A load | 3 x 22 uF **25 V** |
| 5 V | 52.3 k / 10 k = 4.98 V | 6.8 uH | 1.1 A p-p, 2.9 A at 2.3 A load | 3 x 22 uF **25 V** |

Ripple = Vout (1 - Vout/21) / (L x 500 kHz) [C]. 25 V parts survive the failure they sit behind.

**TPS259470A after each** (`TPS25947.md`): `EN` 470 k to `IN`, `ITIMER` and `dVdT` open, `FLT` 100 k
to 3.3 V, 0.1 uF in, 10 uF 25 V out.

| | `OVLO` divider | Cuts at | `ILM` |
|---|---|---|---|
| 12 V | 102 k / 10 k | 13.4 V (13.1-13.9) | 1.65 k: 2.0 A |
| 5 V | 36.5 k / 10 k | 5.6 V (5.4-5.8) | 750 Ohm: 4.4 A |

**2.2 V: TPS62A02A** (`TPS62A02.md`), forced PWM 2.4 MHz: 267 k / 100 k (2.20 V), 1.0 uH (saturation
3 A or more; ripple 0.5 A), 10 uF in, 2 x 22 uF out, `EN` to `IN`.

**INA226**: across the shunt, 3.3 V, I2C with 4.7 k pull-ups; powered down when off.

### The 12 V converter failing short (the Q6A)
- The Q6A's `J21` goes straight to its SY81012 buck: 16 V maximum, 17 V absolute, 16 V capacitors
  (schematic v1.21) [S:q6a]. No fuse or clamp of its own on that pin.
- The eFuse opens 1.2 us after the converter's output passes 13.4 V and stays open while it is
  high (rated 28 V). The inductor limits the rise to well under 1 V/us [C], so the host hardly sees
  14 V. A TVS cannot do this. A second fault (eFuse short too) is not covered. Cover the Q6A's own
  USB-C.

## 4. Cell guard (DeWalt dock, `BQ77915.md`)

**BQ7791500, not the MCU.** Reading taps with dividers loads cells unequally unless switched off by
more parts, and puts firmware in the safety path. The protector draws from the whole stack, has no
firmware and detects open wires.

Dock board (fuse, holder and this):
- `VDD` 1 k from B+, 1 uF 50 V. `VC5`..`VC0`: 1 k from each tap (B+, C4..C1, B-), 0.1 uF between
  neighbours. 1N4148W from `VSS` to `VC1`. `VSS`, `SRP`, `SRN`, `CTRC`, `CTRD` to B-.
- `CBI` open: **balancing off**. `CCFG` open: 5 cells. `LD` 470 k to B- (recovery needs no charger).
- `VTB` - 10 k - `TS` - 10 k - B-: a fixed "25 C", its temperature trip unused.
- `PRES` from `VDD` 4.7 M / 2.2 M to B- (normal mode). `CHG`, `CBO`, `LPWR`, `OCDP` open.
- `DSG` through 1 M to the `GUARD` wire. Wires to the carrier: B+, B-, `TH`, `GUARD`.

Carrier (fails closed: no `GUARD`, no power):
- `GUARD` has 4.7 M to ground and drives Q1's gate. Q1 drain = node N: 4.7 M to pack +, 4.7 M to
  ground. N drives Q2, whose drain pulls `SHDN` low through 10 k. (Q1, Q2: one 2N7002DW.)
- A dock with only + and - (Makita) ties `GUARD` to B+ through 1 M: gate 17 V, limit 20 [C].

| Event | Result |
|---|---|
| Any cell under 2.9 V for 1 s | `DSG` low, eFuse off; MCU latches it until the button is pressed |
| No pack | nothing powered; USB works |
| A tap missing or broken | open-wire or under-voltage fault, eFuse off. A loss while running takes up to about 10 s to show [C]. A corroded tap of some kOhm has no effect: taps carry nanoamps |
| Pack sliding in, contacts in any order | eFuse stays off until `DSG` rises, about 1 s after all taps are there [E], so bouncing carries no load current. 1 k per tap limits the rest |
| B- last or missing | carrier ground floats to pack voltage; only microamps (sleeping MCU, dividers) can return through a tap; the diode holds `VC1` |
| Pack or copy without taps | refused |

**It cannot load cells unevenly** beyond the tap inputs (±100 nA; open-wire test 110 nA [S]): about
1 mAh in six months [C]; balancing is off and everything else sits from B+ to B-. Two tap contacts
bridged **at the dock** short a cell through the pack: only recessed contacts stop that.

**Drain with the pack left in, off** [C, E], uA: eFuse shut down 20 (33 max), protector 8 (15),
`UVLO` string 9.5, node N 4.5, `TH` sense 3.8, `PRES` 3, MCU 3, its LDO 2.7, `GUARD` 2, TVS 1:
**about 58: 0.25 Ah in six months** (13 % of a 2 Ah pack). Say so: take it out to store it.

## 5. Microcontroller, power-on and shutdown

**STM32G031G8U6**, supplied by a **TPS7B8133** (40 V, 45 V for 200 ms, 2.7 uA; `TPS7B81.md`) fed
through a BAV70 from pack + and USB; 1 uF 50 V in, 2.2 uF out. It stays in Stop mode when off.

| Pin | Signal and circuit |
|---|---|
| PA0 | button to ground, internal pull-up (wake) |
| PA1, PA4 | pack voltage: the `UVLO` node, 10 nF (x 0.0712); pack NTC: `TH` to ground 4.7 M / 820 k, 10 nF |
| PA5, PA6 | guard state: node N through 4.7 M; USB voltage: VBUS 470 k / 82 k |
| PA2, PA3, PA7 | UART to 40-pin 10 and 8 (1 k each, ground 6); host on: 100 k from the Q6A's 3.3 V (pin 1) |
| PB0, PB1, PB2 | 12 V and 5 V buck `EN`; `SHDN`, open drain |
| PB3, PB4 | NTC test current (2N7002, 2.2 k from `TH`, gate 100 k down); host power key (2N7002 on `J21` pin 3) |
| PA8, PB6, PB7 | `CP2` divider; I2C to INA226 |
| PA11, PA12, PA15 | eFuse faults: pack, 12 V, 5 V |
| PB5, PB8, PA13, PA14 | LED red, green by the button; programming header |

Pin numbers are not checked against the ST datasheet [E].
- **NTC**: 10 k to B+ in the pack [S:dw]. 1 ms pulse each second: R = 2.2 k x (Vpack / Vth - 1) [C].
  Warn at 55 C, halt at 60 (beta assumed 3435 [E]: measure a pack).
- **Off**: `SHDN` low, bucks off, `CP2` low. MCU without firmware: bucks stay off.
- **Press** (0.3 s): needs USB at 13.5 V or more, or pack at 16.7 V with the guard good. Then
  release `SHDN`; 5 V on; 100 ms; 12 V on. If the host's 3.3 V has not appeared in 3 s, pulse its
  power key 200 ms. A weak USB source and no pack: red blink, nothing starts.
- **Short press when on**: "halt" over UART; a host service runs `poweroff`. When the host's 3.3 V
  falls (or after 30 s): 12 V off, 5 V off, `SHDN` low. 5 V stays off 1 s before any restart.
- **Hold 6 s**: everything off at once. A short on `J21` while the Q6A runs opens its shutdown menu
  [S:q6adoc], so the pulse is used only to start it.
- **Pack low**: warn below 16.5 V; halt the host after 5 s below 15.8 V; the eFuse cuts at 15.4 V
  and the guard at 2.9 V a cell whatever the software does.
- **Pack pulled**: with USB-C in, no interruption either way. Without it **power stops at once**: the
  host's filesystem must survive that (read-only root, recordings synced). A release latch gives no
  warning, and there is no hold-up capacitor.
- **USB pulled**: the mux falls back to the pack in microseconds; with no pack, everything stops.
- **Gauge and bad packs** (INA226): bars and minutes from voltage under load and energy counted;
  resistance from the camera's own load steps, warn above 0.5 ohm, refuse above 1 [E].

## 6. Worst cases [C unless said]

| Case | Check |
|---|---|
| Full pack 21.0 V | eFuse OVP 21.9 minimum; TPS2121 22 V recommended, 24 absolute; bucks 30 V; 50 V and 35 V capacitors |
| USB 15 V +5 % = 15.75 V | under `OV1` 18 V. Attach is at 5 V and PD ramps the voltage, so ringing is small [E]; a non-PD 20 V source is cut by `OV1`, rated 24 V |
| Pack plug ringing | TVS 39 V; eFuse 62, MCU LDO 45. Guard inputs (36 V) sit behind 1 k and 0.1 uF |
| 15.4 V, peak 25 W | 1.62 A, limit 2.11 minimum. 1000 nit screen: 29 W, 1.87 A |
| USB 14.25 V, peak | 1.75 A of 2 A. **1000 nit screen at peak: 2.0 A, the whole contract** |
| 50 C: 5 V buck at 2.3 A | about 0.9 W, 55 K rise at 60 C/W (TI's board): 105 C of 125. **At 3 A (1000 nit peak) about 125 C: at its limit, rework the 5 V rail before fitting that screen** |
| 50 C: eFuses, mux, 12 V buck | under 60 K rise |
| Fuse | 5 A MINI, above the 2.23 A limit: for a short in the wiring before the eFuse |

## 7. Parts (LCSC, 2026-12-24: price of one, stock)

| Part | Where | Qty | $ | Stock | Extract |
|---|---|---|---|---|---|
| TPS26600PWPR C544399 | pack eFuse | 1 | 1.54 | 5548 | `TPS2660.md` |
| TPS2121RUXR C485916 | mux | 1 | 0.85 | 43778 | `TPS2121.md` |
| HUSB238_002DD C7471904 | USB-C sink | 1 | 0.59 | 17411 | `HUSB238.md` |
| TPS62933FDRLR C5219272 | 12 V, 5 V | 2 | 1.13 | 3702 | `TPS62933.md` |
| TPS259470ARPWR C3662799 | rail eFuses | 2 | 1.48 | 6034 | `TPS25947.md` |
| TPS62A02APDDCR C25687169 | 2.2 V | 1 | 0.23 | 1830 | `TPS62A02.md` |
| TPS7A2018PDBVR C963430 | mic 1.8 V | 2 | 0.25 | 29390 | `TPS7A20.md` |
| TLV75801PDRVR C2876308, TLV75725PDBVR C2872563, TLV75733PDYDR C22399950 | 1.1, 2.5, 3.3 V | 1 each | 0.30, 0.23, 0.30 | **290**, **750**, 13690 | `TLV75x.md` |
| INA226AIDGSR C49851 | gauge | 1 | 0.67 | 1007 | |
| STM32G031G8U6 C432211 | control | 1 | 1.05 | 21488 | |
| TPS7B8133DRVR C2876250 | MCU supply | 1 | 1.31 | **182** | `TPS7B81.md` |
| BQ7791500PWR C2876946 | dock | 1 | 1.68 | **229** | `BQ77915.md` |
| 2N7002DW C83571; 2N7002 x 2 | guard, NTC, key | 3 | 0.10 | 281305 | |
| SMBJ24CA C19077579, SMBJ16A C353386, BAV70, 1N4148W | TVS, diodes | 1 each | 0.05 | 105640 up | |
| Littelfuse 0297005.WXNV C151093 | dock fuse; holder not picked | 1 | 0.10 | 8795 | |
| 10 mOhm 2512 C5375464 | shunt | 1 | 0.05 | 227900 | |

ICs about $16 [C]. RTL8211FD-CG (C2687133, $2.33, 10677) replaces the RTL8211F-CG ($1.27).
Inductors, capacitors, connectors: values above, parts chosen with the layout. Not done: ESD on
button and dock wires, EMC, a second review of the values.

## 8. Not checked, and what to measure first

1. **DeWalt terminal block**: which contacts exist, and fit (`device.md` 2.4). The guard needs all.
2. A real pack: tap order, NTC value and beta, voltage at the dock.
3. Guard on a bench with a resistor stack, before any pack: start-up, each tap broken, contacts in
   every order, recovery after a cut, current from each tap.
4. eFuse trip on the 12 V rail with the buck's high side shorted, before the Q6A is connected.
5. Q6A: does it start when 12 V appears; does its 40-pin 3.3 V drop at halt; which UART Linux
   gives (pins 8/10 are UART5); current at boot against the 2 A limit.
6. ECP5 and PHY rail currents with the real gateware; microphone supply noise; the two 500 kHz bucks
   against each other (give one an `RT` resistor footprint).
7. Mux switch-over droop; off-state drain; temperatures of the 5 V buck and LDOs.

**Charging, for later**: not in the camera. Never through + and - alone: one dead cell group (measured
once [S:dw]) puts about 5.1 V on the others at 20.5 V. With DeWalt's taps it is possible
(`datasheets/BQ25756.md`, about $40 [E]); USB would then ask for 20 V: recheck the mux rating.

## Sources

| Key | Source |
|---|---|
| ecp5 | Lattice FPGA-DS-02012-3.4, tables 3.2-3.8 and 3.5 "Power up Sequence" (copy used by `architecture-options.md`) |
| rtl | Realtek RTL8211F(I)/FD(I) datasheet Rev. 1.4, LCSC C187932, sha256 107ed3bf788468be666cc4320f7e92ba587a91ba585758b2b5fa510b810dc07e |
| q6a | https://dl.radxa.com/dragon/q6a/hw/radxa_dragon_q6a_schematic_v1.21.pdf, sheet "DC-IN" |
| q6adoc | https://docs.radxa.com/en/dragon/q6a/hardware-use/power-header and `.../pin-gpio` |
| dw | https://www.sevarg.net/2016/09/11/dewalt-20v-max-30ah-battery-pack/ and 2017/05/13 |
