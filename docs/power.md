# Power: rails, protection, start-up and shutdown

2026-12-26. **Designed on paper; nothing built or measured.** Budget: `device.md` 2.1. Batteries and case: `device.md` 6.
Tags: **[S]** sourced (extract in `datasheets/`, or the URL given), **[C]** calculated, **[E]**
estimated. Simulations: `agent-loop/power/`. The former design for a tool pack, with its cell guard, is in git before this date;
**the firmware (`firmware/power/`) and its test still follow it.**

## 1. Conclusions

- **Two NP-F550 camcorder batteries (6.0-8.4 V each) and USB-C (9 V)** meet on one bus through three eFuses that block
  backflow: the highest voltage feeds, equal ones share. A battery can be changed while the other or USB runs the camera.
- **No voltage above 9.5 V anywhere.** A converter failing short stays within every limit by its own eFuse alone [C].
- One part number, TPS259470A, does five jobs: three inputs, two rails. It also reports its current, so no INA226.
- Rails: **VM 4.1 V** for the computer module (5.0 V by one solder link), **5 V** for array, screen, camera and USB, **2.2 V** for
  the array. All converters run at a fixed frequency at any load: skipping pulses would be heard.
- **No charging in the camera**: the batteries go into the charger they are sold with.

```mermaid
flowchart LR
  A["battery A"] --> EA["eFuse 5 A"] --> S["bus 6-9.5 V"]
  B["battery B"] --> EB["eFuse 5 A"] --> S
  U["USB-C, HUSB238, 9 V"] --> EU["eFuse 2 A"] --> S
  S --> BM["TPS54620, 4.1 V"] --> PM["eFuse 4.4 A"] --> M["computer module"]
  S --> B5["TPS62933F, 5 V"] --> P5["eFuse 4.4 A"] --> X["array, screen,<br/>camera, USB"]
  P5 --> B22["TPS62A02A, 2.2 V"] --> Y["array"]
  MC["MCU, always on"] -. "EN, currents, voltages" .-> S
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

### Inputs: three TPS259470A (`TPS25947.md`)
Thresholds of the part: `EN` on 1.183-1.223 V, off 1.076-1.116 V; `OVLO` 1.183-1.223 V [S].

| | `EN` from `IN` / to ground, 1 % | On at | Off at | `OVLO` | `ILM` |
|---|---|---|---|---|---|
| Battery A, B | 1 M / 226 k | 6.3-6.75 V | 5.7-6.15 V | ground | 665 Ohm: 5.0 A (4.5-5.5) |
| USB-C | 1 M / 178 k | 7.7-8.2 V | 7.0-7.5 V | 1 M / 130 k: off at 10.1-10.8 V | 1.65 k: 2.0 A (1.8-2.2) |

- Each: `IN` 1 uF 50 V + 0.1 uF; `dVdT` 2200 pF (0.9 V/ms); `ITIMER` open; `FLT`, `AUXOFF` to test pads.
  A **33 k to an open-drain MCU pin on `EN`** switches the channel off (EN then under 0.3 V: 4 uA [S]).
- **Current**: `ILM` carries 182 uA per A, +-10 % [S]: 0.61 V at 5 A on 665 Ohm. **100 k from the pin, then 10 nF at the MCU**: the
  pin itself takes under 50 pF [S], so place the 100 k at the eFuse.
- **Bus**: 47 uF 20 V polymer tantalum, and the converters' ceramics. No common shunt.
- No TVS on the batteries: 8.4 V ringing to twice that stays under the part's 28 V; it stands -15 V too [S].
- USB: SMBJ16A at VBUS, 4.7 uF 35 V.

**HUSB238** (`HUSB238.md`): `VSET` 6.04 k (**9 V**), `ISET` 10.5 k (2 A): what 20 W chargers and up offer. A source without 9 V
at 2 A leaves 5 V on VBUS: the channel stays off, the batteries go on.
- With a battery in, USB feeds 18 W and the battery adds what is missing. On USB alone 18 W is the limit: the host must hold its
  load down, or the bus falls until the MCU halts it.
- `D+`, `D-` of the connector go to the **module** (flashing, network to a PC), not to the HUSB238, whose pins stay open;
  USBLC6-2SC6 at the connector.

### VM for the module: TPS54620 (`TPS54620.md`), 6 A part at 4 A
- `RT` 51.1 k: 920 kHz (+-17 % [S at 480 kHz]). 2.2 uH (FXL0630-2R2, 9.5 A): 1.0-1.1 A p-p. `BOOT` 100 nF. `SS` 22 nF (8 ms).
- Feedback 41.2 k / 10 k: **4.10 V**, 4.0 V at the module at 3 A. A solder link puts 36.5 k beside the 10 k: **5.0 V**, for a Raspberry
  Pi CM5 or a CM-Q64. Radxa's CM5 takes 3.6-5.2 V, best 4 V: it may hum audibly at 5 V [S: `host-options.md` 6a].
- `COMP`: 5.1 k in series with 10 nF, 47 pF beside them. In: 2 x 10 uF 50 V + 0.1 uF at `PVIN`, 0.1 uF at `VIN`. Out: 3 x 22 uF 25 V.
- `EN` from the MCU, 100 k to ground (the pin's own 1.2 uA makes 0.12 V of it [C]). `PWRGD` to a test pad.
- Unfitted link from MCU pin PB3 to `RT/CLK`: locks the frequency to 914 kHz +-1 %, should a tone be heard.

### 5 V: TPS62933F (`TPS62933.md`)
- `RT` 34.0 k: 620 kHz. 6.8 uH (FXL0630-6R8, 5 A): 0.2-0.6 A p-p. 52.3 k / 10 k: 4.98 V; 100 pF C0G across the 52.3 k, a place for a
  resistor in series (0 Ohm). `SS` 33 nF, `BST` 100 nF, `EN` 100 k to ground. In: 2 x 10 uF 50 V + 0.1 uF. Out: 3 x 22 uF 25 V.
- **From a nearly empty battery**: bus 5.9 V, 0.2 V lost in switch and coil at 2.3 A: 5.0 V needs 88 % on-time; 91 % is what its
  140 ns minimum off-time leaves at 620 kHz, and it goes on to 98 % by slowing down [S]. It holds until the battery is cut.

### Rail eFuses: TPS259470A after VM and after 5 V, alike
- `OVLO` 35.7 k / 10 k, **0.1 %**: cuts at 5.41-5.59 V, in both VM settings. `ILM` 750 Ohm: 4.45 A (4.0-4.8), 100 k to test pad.
- `EN` 470 k to `IN`; `dVdT` 3300 pF; `ITIMER` open; 0.1 uF in. **Out: 330 uF 6.3 V polymer**, ESR 15 mOhm (up to 50 is stable).
- All four `FLT` and `AUXOFF` to one MCU pin, 100 k to 3.3 V. The MCU ignores it for 40 ms after `EN`.

### 2.2 V: TPS62A02A (`TPS62A02.md`)
Forced PWM 2.4 MHz, from the 5 V rail: 267 k / 100 k, 1.0 uH (saturation 3 A or more), 10 uF in, 2 x 22 uF out, `EN` to `IN`.

### Always on
- **HT7533-1** (3.3 V, 30 V input, 2.5 uA) from A, B and VBUS through a BAT54C and half a second one. 1 uF 50 V in, 10 uF out.
- Its 3 % is not good enough to measure by: the MCU measures against its own factory-calibrated reference.

### Loop [C] (`loop.py`)
Lowest phase margin over tolerances, ESR, load, 5.9-9.45 V in, 0-100 uF more downstream, eFuse on or off:

| | Model | Gain 30 % off, or zero 30 % off | Gain margin |
|---|---|---|---|
| 5 V | 47 degrees | 39 | 12 dB |
| VM | 70 | 63 | 10 dB |

Against TI's bench the 5 V model reads -12 to +7 degrees. The VM model is the plain textbook one, checked by nobody. Load steps on
the first board, before the module is plugged in.

### A converter failing short while it runs [C] (`buck_short.py --worst`)
Source 10.6 V behind 0.05 Ohm, eFuse delay 3 us, coil saturated to 10 %, 128 corners:

| | eFuse `IN` (28 V abs) | eFuse `OUT` |
|---|---|---|
| VM | 13.4 V | 5.6 V |
| 5 V | 15.3 V | 5.5 V |

- **No TVS on the rails, on purpose**: the eFuse stands the whole bus for ever and holds the load off it. A 6 V TVS would try to
  short the batteries (16-32 A), burn, and take the camera with it.
- The 330 uF are part of the protection: it needs 220 uF. Module limit: 5.2 V recommended [S], absolute not found.
- A second fault (eFuse shorted too) is not covered.

### Frequencies [C] (`beats.py`)
920, 620 and 2400 kHz: no mixing product up to order 3 falls in 0-100 kHz at +-10 %. At the TPS54620's +-17 %, 920 - 620 and
2 x 920 - 2400 can: hence the link to lock it. The module's converters are not known. Ferrite footprints before the array's microphone
regulators; listen.

## 4. Batteries: what is assumed

- NP-F550: two 18650-size cells in series, 7.2 V, 70.8 x 38.4 x 20.6 mm. Sold as 2000-3500 mAh; believe 2000-2600 [E].
- **They protect nothing that we count on.** Copies carry some protection board or none; the middle between the cells is not
  brought out, so an unbalanced battery is seen by nobody. Ours: 5.0 A limit, cut-off at 5.9 V (2.95 V a cell if they are equal),
  MCU halt before that. Overcharge is the charger's matter.
- A **fuse, 7 A, on each battery's contact**, before any wire: the eFuse guards only what lies behind it.
- **Peak**: 25 W at 6.4 V is 4 A, 1.5-2 C of one battery. Two share it. Whether one copy bears it is to be measured; until then, on one
  battery without USB, the MCU tells the host `src=one` and the host holds its load to 18 W.
- Contacts and catch: from a real battery and plate, not from drawings found on the web. Open.

## 5. Microcontroller, power-on and shutdown

**STM32G031G8U6** (UFQFPN28). Stop 1 when off. Pins exist on this package with these functions (ST DS12992 p.33, 36-39).

| Pin | Signal and circuit |
|---|---|
| PA0 | button to ground, internal pull-up (wake) |
| PA1, PB0, PB1 | current of A, B, USB: `ILM` through 100 k, 10 nF |
| PA4, PA5, PA6 | voltage at `IN` of A, B, USB: 1 M / 330 k, 10 nF (8.4 V reads 2.08; 9.45 reads 2.34) |
| PA7 | host on: 100 k from the module's 3.3 V, 1 M to ground |
| PC6, PA8, PA15 | input eFuses A, B, USB off: open drain, 33 k to `EN` |
| PA11, PA12 | `EN` of VM and 5 V, 100 k down each |
| PC14 | rail eFuse signals (in) |
| PA2, PA3 | UART to the module (`carrier-board.md`) |
| PB4 | module power key: 2N7002, gate 100 k down |
| PB6, PB7 | I2C1, 4.7 k: the array's TMP102 (0x48); HUSB238 (0x08) by unfitted links |
| PB5, PB8; PA13, PA14 | LED red, green; programming header |
| PB3 | unfitted link to VM's `RT/CLK` |

- **Reset or no program**: the inputs are on, both converters off: nothing runs but the bus.
- **Press** (0.3 s): inputs on; best battery 6.8 V or more, or USB 8.2 V or more. 5 V on; 100 ms; VM on; if the module's 3.3 V is not there
  in 3 s, one pulse of 200 ms on its power key (**measure**). Else red blinks.
- **Short press when on**: "halt" over UART; when the module's 3.3 V falls, or after 30 s, VM and 5 V off, inputs off. **Hold 6 s**: off
  at once. 5 V stays off 1 s before a restart. Module's 3.3 V gone 5 s with nothing asked: off.
- **Battery low**: a battery under 6.2 V under load is switched off and stays off until it is changed (its voltage at `IN` gone, or
  above 7.4 V). The last one: warn below 6.8 V, halt after 5 s below 6.5 V.
- **Changing**: a battery taken out shows as 0 V at `IN`; the other carries on. The last one taken out without USB: power stops at
  once; the file system must survive that.
- **Rail signal** low for 2 ms, or not good 200 ms after the start: converters and inputs off, latched, red for a minute.
- **Gauge**: each battery's voltage and current, summed charge since it was put in.
- **Drain when off** [C]: each battery feeds a divider at `EN` (8 uA), one at `IN` (6), its eFuse (4, 29 at most), and one of them the
  regulator and MCU (8): about **25 uA, 0.1 Ah in six months**. Take them out to store.

## 6. Test each unit

One bench supply with a current limit, a second one, multimeter, 1 k and 5 Ohm 10 W. Stop at the first wrong value. No module,
screen or array until step 6.

1. Unpowered: ohmmeter on every `ILM`, `OVLO` and feedback resistor, on VM's solder link, and from each rail to ground.
2. No program in the MCU. Supply on A, limit 0.2 A, raise from 5 V: bus on at 6.3-6.75 V; lower: off at 5.7-6.15 V. B alike.
   With A at 7.0 V and B at 8.0 V: no current back into A.
3. 9 V on VBUS: bus on at 7.7-8.2 V, gone at 10.1-10.8 V. Do not pass 12 V.
4. A at 7.4 V, limit 1 A. Converter `EN` to 3.3 V: VM 4.02-4.18 V, 5 V 4.9-5.1 V, then 2.2 V. 5 Ohm on each rail.
5. `EN` to ground. Second supply into each **converter output**, raise from 4 V: its eFuse output gone at 5.41-5.59 V, do not
   pass 6.0 V. **A rail that does not cut is not used.**
6. Program. Press: green. Load steps 0.3-3 A on VM and 0.3-2 A on 5 V with an oscilloscope: under 5 % and no ringing. A USB-C charger:
   takes over. Pull A with B in under load: the rails do not blink. Then array, screen, last the module.

## 7. Worst cases [C unless said]

| Case | Check |
|---|---|
| Highest on the bus | USB 9 V + 5 % = 9.45 V; eFuse cuts at 10.8 V at the latest; converters 17 and 30 V, eFuses 23 V |
| Lowest | battery cut at 5.7 V at the earliest; TPS54620 needs 4.5 V, 5 V rail see 3 |
| Peak, 25 W, one battery at 6.4 V | 4.0 A of 4.5 A at least; eFuse 0.45 W at 28 mOhm: 20-35 K |
| VM at 4 A from 8.4 V | about 1.3 W in the TPS54620 [E]: 50 K at 40 C/W |
| 5 V at 2.3 A | about 0.7 W [E]: 42 K at 60 C/W |
| Both batteries full and empty mixed | the full one feeds alone; no backflow: 10 uA at most [S] |
| Battery shorted inside, other healthy | its eFuse blocks; its own fuse for the rest |
| 1000 nit screen (+0.7 A at 5 V) | 3.0 A: the part's limit. **Rework the 5 V rail before fitting it** (a second TPS54620) |

## 8. Parts (LCSC; price of one; stock)

| Part | Qty | $ | Stock |
|---|---|---|---|
| TPS259470ARPWR C3662799 | 5 | 1.38 | **3643** |
| TPS54620RGYR C29438 | 1 | 1.52 | 24224 |
| TPS62933FDRLR C5219272 | 1 | 1.13 | 3702 |
| TPS62A02APDDCR C25687169 | 1 | 0.15 | 2944 |
| HUSB238_002DD C7471904 | 1 | 0.59 | 9642 |
| STM32G031G8U6 C432211 | 1 | 1.19 | 10268 |
| HT7533-1 C14289 (basic) | 1 | 0.16 | 125058 |
| BAT54C C916424; 2N7002; SMBJ16A C353386; USBLC6-2SC6 C7519 | 2 + 1 + 1 + 1 | 0.3 together | many |
| FXL0630-2R2-M C167218; -6R8-M C167221; -1R0-M C167216 | 1 each | 0.10 | 22710 up |
| 330 uF 6.3 V 15 mOhm T520D337M006ATE015 C116744, 3.1 mm high | 2 | 1.41 | 3178; 25 mOhm C116745 |
| 47 uF 20 V 70 mOhm TCJY476M020R0070 C209943, 2 mm high | 1 | 1.27 | 5409 |
| 22 uF 25 V 0805 C45783; 10 uF 50 V 1206 C13585 (basic) | 8 + 5 | 0.24, 0.29 | millions |
| 35.7 k 0.1 % C2681604 and 10 k 0.1 % | 2 + 2 | 0.02 | 4032 |

ICs about $12 [C], $6 less than before. The TPS62933**F** has no substitute: its sister parts skip pulses.

## 9. Not checked

- By a second reader: anything of this version. The simulations' VM model against a bench.
- NP-F550: real capacity, resistance, protection, contacts. PD chargers of 20 W with this HUSB238 setting.
- The module: absolute maximum of its supply, its peak current, whether it starts by itself.
- ESD, EMC, connector ratings.

Sources: **ecp5** Lattice FPGA-DS-02012-3.4; **rtl** `datasheets/RTL8211F.md`; the parts' extracts in `datasheets/`.
