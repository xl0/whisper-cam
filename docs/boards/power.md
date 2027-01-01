# Power

The camera runs on two camcorder batteries or on USB-C, and makes from them the four supplies that its parts need. This document gives the
circuit with its values, what each supply feeds, what happens when something fails, and how the small controller switches the camera on and
off. Most of the circuit is on the [carrier](carrier.md); quiet linear regulators stand on the [array](array.md). The figure shows the way
from the sources to the loads; those of each board are at the head of its page.

![Three sources through electronic fuses onto one bus, three converters, and the loads behind them](../figures/power-tree.svg)

State: drawn on the carrier, simulated and reviewed on paper, **not built or measured**. The controller's
[firmware](../../firmware/power/README.md) follows this document and was tested in a model of the circuit; the part of it that touches the
chip has never run. Marks: **[S]** from a source, **[C]** calculated, **[E]** estimated. Data sheets of the parts:
[datasheets/](../datasheets/README.md).

## 1. The idea in short

- **Two NP-F550 batteries (6.0 to 8.4 V each) and USB-C (9 V)** meet on one bus through three eFuses that block backwards. The highest
  voltage feeds, equal ones share. A battery can be changed while the other, or USB, runs the camera.
- **No voltage above 9.5 V anywhere.** If a converter fails short, an eFuse of its own keeps the load within its limits [C].
- One chip, the TPS259470A, does five jobs: three inputs and two outputs. It also reports its current.
- Supplies: **VM, 4.1 V**, for the computer module (5.0 V by two solder links); **5 V** for screen, video camera, USB and array; **3.3 V**
  for the Wi-Fi card and the camera head; **2.2 V** for the array, set to 2.32.
- **Three equal converters on one clock** of 914 kHz: they cannot mix into tones that the microphones hear, and none skips pulses.
- **No charging in the camera.**

## 2. Supplies on the array

What do the chips on the array need, and in which order?

| Rail | Feeds | Allowed | Typ / peak | Made by |
|---|---|---|---|---|
| 1.8 V mics | 128 or 208 x SPH0655, 13 x LMK1C1104 | 1.65-3.6 V [S]; keep ±3 % | 128: 0.29 / 0.34 A; 208: 0.45 / 0.52 A | 2 x TPS7A2018, half the array each |
| 1.8 V logic | ECP5 banks 0, 1, 6, 7 | 1.71-1.89 V | 0.01 A [E] | one of the two, through a ferrite |
| 1.1 V core | ECP5 VCC | 1.045-1.155 V [S:ecp5] | 0.25 / 0.4 A [E] | TLV75801 from 2.2 V |
| 2.5 V | VCCAUX, bank 2 (RGMII), PHY RGMII I/O | 2.375-2.625 V [S:ecp5] | 0.07 / 0.15 A [E] | TLV75725 from 3.3 V |
| 3.3 V | PHY, VCCIO3 (24 MHz oscillator, 125 MHz from the PHY, LED) and 8, flash, JTAG | PHY 2.97-3.63 V [S:rtl] | 0.22 / 0.32 A [E] | LD39100 from 5 V |
| 1.0 V | PHY core | 0.95-1.05 V [S:rtl] | inside 3.3 V | the PHY's own LDO |

- The FPGA's banks 0, 1, 6 and 7 are at 1.8 V, 2 at 2.5 V, 3 and 8 at 3.3 V. With 208 microphones the regulator of buffers 6 to 12 carries
  up to 0.28 of its 0.3 A.
- **Noise at the microphones**: under 30 uV rms to 100 kHz is wanted [E]; the TPS7A20 has 7 uV rms and rejects 60 dB at 100 kHz [S].
**In which order do they come?** Each waits for the one it needs; only the core is held back on purpose.

![Rails of a microphone board one after the other, then FPGA, microphone clock and network chip](../figures/start-up.svg)

- **Order**: the ECP5 wants the supply of bank 8 before its core, so the core's regulator is enabled from 3.3 V through 10 k and 2.2 uF. The
  network chip wants its 3.3 V to rise in 0.5 to 100 ms (0.1 to 0.5 under conditions: **measure**), 100 ms of rest before the next start
  (the controller waits 1 s), and its reset held low until 2.5 V is there: 4.7 k down, and the gateware holds it 10 ms more. The
  microphones' regulators have enable tied to input.
- **Capacitors**: 1 uF at each regulator's input; TPS7A20 1 uF out, TLV75x and LD39100 10 uF out; 0.1 uF at each supply pin [E]. Core: TLV75801 with 10
  k / 10 k, 1.10 V [S].
- **Heat at 50 °C** [C]: under 50 K of rise, but for the 3.3 V regulator, which also carries the 2.5 V: 0.49 A and 0.8 W at the peak, 29 to
  44 K, limit 125 °C. Its pad needs copper on two layers and vias.
- The network chip RTL8211FD is made for 0 to 70 °C; the FDI goes further.

The small board has its own set of these supplies: [small-board.md](small-board.md), "Supply".

## 3. Carrier, part by part

### Inputs: three TPS259470A

The chip switches on when `EN` passes 1.183 to 1.223 V and off at 1.076 to 1.116; `OVLO` cuts off at 1.183 to 1.223 V [S].

| | `EN` from `IN` / to ground, 1 % | On at | Off at | `OVLO` | `ILM` |
|---|---|---|---|---|---|
| Battery A, B | 1 M / 226 k | 6.3-6.75 V | 5.7-6.15 V | ground | 665 Ohm: 5.0 A (4.5-5.5) |
| USB-C | 1 M / 178 k | 7.7-8.2 V | 7.0-7.5 V | 1 M / 124 k: off at 10.5-11.3 V, back at 9.6 or more | 1.1 k: 3.0 A (2.7-3.3) |

- Each: 1 uF 50 V + 0.1 uF at the input; `dVdT` 2200 pF 50 V (0.9 V/ms); `ITIMER` open, at USB 22 nF (18 ms of up to twice the limit); `FLT`
  and `AUXOFF` to test pads. **33 k from `EN` to an open-drain pin of the controller** switch the channel off.
- **Current**: `ILM` gives 182 uA for each A, ±10 % [S]: 0.61 V at 5 A on 665 ohm. **100 k at the pin, then 10 nF at the controller**: the
  pin itself stands less than 50 pF, so the 100 k stand at the eFuse.
- **Bus: 2 x 220 uF 16 V polymer**, and the converters' ceramics. A blocked eFuse needs 50 us to conduct again [S]. When the source that
  carries the camera is pulled, 4 A take 0.45 V out of 440 uF; out of 80 uF they would take 2.5 V.
- No clamp on the batteries: 8.4 V ringing to twice that stays under the chip's 28 V, and it stands -15 V [S]. At USB: SMBJ16A and 4.7 uF 35
  V.

**USB-C.** The HUSB238 on the port board asks the charger for **9 V** (`VSET` 6.04 k) at 2 A (`ISET` 10.5 k), which chargers of 18 W and
more offer. A source without that leaves 5 V, the channel stays off, and the batteries go on.

- **The eFuse's limit is no way to share a load**: at its limit it burns the difference, up to 7 W, and shuts down. So the limit lies above
  what the source promised, and the controller keeps the load below that: it reads the promise from the HUSB238 and the current. Above the
  promise for 20 ms with a battery in, it switches USB off and tries again after 10 s. It tells the computer `pmax`, the power it may draw:
  9 V x promise x 0.8, **14 W on a charger of 2 A**, 21 W on 3 A. The computer has to keep to it; that part of the software is not written.
- A PC's port gives 5 V, so loading the module from a PC needs a battery.
- The data wires of the socket go to the **module**, not to the HUSB238; protection USBLC6-2SC6 at the socket.

### Three converters alike: TPS54620, made for 6 A

| | Feedback, top / 10 k | Gives | Load, typical / peak | Out |
|---|---|---|---|---|
| VM | 41.2 k | 4.10 V, 4.0 at the module | 1.3 / 3 A | 3 x 22 uF 25 V, eFuse, **2 x 330 uF** |
| 5 V | 52.3 k | 4.98 V | 1.6 / 2.5 A | 3 x 22 uF 25 V, eFuse, 330 uF |
| 3V3W | 31.6 k | 3.33 V | 0.3 / 1.5 A | 3 x 22 uF 25 V |

- Each: `COMP` 5.1 k in series with 10 nF, 47 pF beside them; 2.2 uH (FXL0630-2R2, 9.5 A; ripple 0.6 to 1.2 A); `BOOT` 100 nF; `SS` 22 nF (8
  ms); input 2 x 10 uF 50 V + 0.1 uF at `PVIN`, 0.1 uF at `VIN`; `PWRGD` to a test pad.
- **VM at 5.0 V**, for a Raspberry Pi CM5 or a CM-Q64: one solder link puts 36.5 k beside the 10 k, and **a second one** moves the eFuse's
  cut-off (below). Without the second the supply cuts itself off. Radxa's module takes 3.6 to 5.2 V, best 4: at 5 V it may hum audibly [S].
- **Clock**: each `RT/CLK` has 51.1 k of its own (920 kHz ±17 % without a clock) and its own gate of a 74LVC125A. The controller gives 914
  kHz (64 MHz / 70) at PB3; the gates are enabled, active low, by PC15 with 100 k up. **The clock starts before the first `EN`** and stays:
  the maker does not want a change back from clock to resistor.
- `EN`: VM and 5 V from the controller, 3.3 V from the module; 100 k to ground each.
- 5.0 V from a bus of 5.9 V at 2.5 A: the chip goes to full on-time [S]; 0.12 V are lost in switch and coil [C].

### Output eFuses: TPS259470A behind VM and 5 V

- `OVLO`, 10 k to ground, all **0.1 %**: for 5 V 35.7 k, cuts at 5.40 to 5.60 V; for **VM 29.4 k, cuts at 4.65 to 4.83 V**, with the second
  link 46.4 k beside the 10 k: 5.39 to 5.62 V. After a cut it comes back below 4.9 to 5.1 V, so 5 V may stay off until the controller
  restarts it; meant so.
- `ILM` 750 ohm: 4.45 A (4.0 to 4.8), 100 k to a test pad. `EN` 470 k to the input; `dVdT` 3300 pF 50 V; `ITIMER` open; 0.1 uF in.
- **Out: 330 uF 6.3 V polymer**, 15 mohm; two at VM, for after a load is released the eFuse blocks, and the next load lives on them for 50
  us (3 A: 0.25 V; the module needs 3.6 V).
- Both `AUXOFF` go to one pin of the controller, its pull-up on only while running. **Judged from 200 ms after both supplies are on**: an
  eFuse without supply holds the line low. `FLT` goes to test pads, for it also falls when the chip merely blocks.

### 2.2 V for the array: TPS62A02A, set to 2.32 V

Steady at 2.4 MHz, from 5 V: 287 k / 100 k, 1.0 uH (3 A or more), 10 uF in, 2 x 22 uF out and 22 uF at the array's plug, `EN` to the input,
`PG` to ground. It is set higher for the 0.2 V that are lost on the way at 0.92 A. No wire senses the voltage at the far end: an open cable
must not make the converter run away.

### Always on

An **HT7533-1** (3.3 V, 30 V input, 2.5 uA) from both batteries and USB through a BAT54C and half a second one; 1 uF 50 V in, 10 uF out. Its
3 % are not good enough to measure by, so the controller measures against its own reference.

### Stability [C] (`docs/simulations/converter_stability/loop.py`)

Lowest phase margin over tolerances, load, 5.9 to 9.45 V in, up to 100 uF more behind, eFuse on or off; in brackets with gain or zero 30 %
off: VM 70 (63), 5 V 71 (63), 3.3 V 69 (61) degrees; gain margin 9 dB or more. A second model gave 64 or more for VM. On the first board:
load steps before the module is plugged in, and release and step again within a few ms, for the eFuse's blocking is not in the model.

### A converter failing short while it runs [C] (`buck_short.py --worst`)

Source 10.6 V behind 0.05 ohm, delay of the eFuse 3 us, coil saturated to 10 %, 128 corners:

| | eFuse `IN` (28 V abs) | eFuse `OUT` |
|---|---|---|
| VM | 13.3 V | **4.5 V**; module 5.2 V recommended [S] |
| 5 V | 13.5 V | 5.6 V; screen and camera unpublished |

- **No clamp on the outputs, on purpose**: the eFuse holds the load off the bus for ever. A clamp of 6 V would try to short the batteries
  (16 to 32 A), burn, and take the camera with it.
- The polymer capacitors are part of the protection: 440 uF at VM and 220 at 5 V are the least. VM set to 5 V behaves as 5 V.
- A second fault, the eFuse shorted too, is not covered.

### Frequencies [C] (`beats.py`)

Three converters at 914 kHz ±1 %, the fourth free at 2400 ±10 %: 3 x 914 - 2400 comes down to 75 kHz only at the very end of its tolerance;
nothing else below order 7. None against the microphones' 4.8 and 3.84 MHz up to order 8, but 2 x 2400 - 4800, the converter's own. The
converters on the module are not known. The array has places for ferrites before its microphone regulators; listen.

## 4. Batteries: what is assumed

- NP-F550: two cells in series, 7.2 V, 70.8 x 38.4 x 20.6 mm. Sold as 2000 to 3500 mAh; believe 2000 to 2600 [E].
- **They protect nothing that we count on.** Copies carry some circuit or none, and the middle between the cells is not brought out, so
  nobody sees an unbalanced battery. The camera limits to 5.0 A, cuts off at 5.9 V (2.95 V a cell if they are equal), and halts before that.
- A **melting fuse of 7 A (CFS12V3T7R0, C163124, breaks 50 A) at each battery's contact**, before any wire: the eFuse guards only what lies
  behind it.
- **Peak**: 25 W at 6.4 V are 4 A. Two batteries share it. Whether one cheap copy bears it has to be measured; until then, on one battery
  without USB, the controller allows 18 W.
- Contacts and catch: from a real battery and plate. Open.

## 5. Controller, power-on and shutdown

**STM32G031G8U6** (UFQFPN28), asleep while the camera is off. What the firmware does beyond this section is in its
[README](../../firmware/power/README.md).

| Pin | Signal and circuit |
|---|---|
| PA0 | button to ground, internal pull-up (wake) |
| PA1, PB0, PB1 | current of A, B, USB: `ILM` through 100 k, 10 nF |
| PA4, PA5, PA6 | voltage at `IN` of A, B, USB: 1 M / 330 k, 10 nF (8.4 V reads 2.08; 9.45 reads 2.34) |
| PA7 | host on: 100 k from the module's 3.3 V, 1 M to ground |
| PC6, PA8, PA15 | input eFuses A, B, USB off: open drain, 33 k to `EN` |
| **PB5, PB8** | `EN` of VM and 5 V, 100 k down each. Not on PA11, PA12: a blank chip runs ST's loader, which drives those high (AN2606) |
| PC14 | rail eFuses' `AUXOFF` (in) |
| PA2, PA3 | UART to the module ([carrier.md](carrier.md) 2) |
| PB4 | module power key: 2N7002, gate 100 k down |
| PB6, PB7 | I2C1, 4.7 k: the array's TMP102 (0x48); HUSB238 (0x08) by 0 Ohm links: it is unpowered without USB, and must not hold the bus (**measure**) |
| PA11, PA12; PA13, PA14 | LED red, green (they may glow on a blank chip); programming header |
| PB3 (TIM2), PC15 | converter clock; its gates' enable, low = on, 100 k up |

- Around it: 4.7 uF + 0.1 uF at `VDD`, 0.1 uF at `NRST`; the key's wire through 1 k, 0.1 uF and a protection diode at the plug. When
  stopping, `EN` falls first, then the clock.
- **Reset, or no program**: the inputs are on and the converters off, so nothing runs but the bus. A reset by the watchdog cuts the
  computer's power.

| Event | What happens |
|---|---|
| **Press**, 0.3 s | Inputs on. If the best battery has 7.0 V or USB 8.3 V: clock on, 5 V on, 100 ms, VM on. If the module's 3.3 V is not there in 3 s, one pulse of 200 ms on its power key (**measure**). Else red blinks |
| **Short press while on** | "halt" to the computer. When its 3.3 V falls, or after 30 s, VM, 5 V and inputs off |
| **Hold 6 s** | Off at once. 5 V stays off 1 s before a restart |
| Module's 3.3 V gone for 5 s, nothing asked | Off |
| **A battery low** | Below 6.5 V it is switched off if the **other battery** has 6.7 V or more, until it is changed or the camera sleeps; never because USB is there |
| **The last source low** | Warn below 7.0 V; halt after 5 s below 6.7 V, half a volt above the hardware's cut. It is never switched off but by the halt |
| **Battery taken out** | Its input falls, to 0 or some volts by leakage of up to 10 uA (**measure**); the other carries on. The last one without USB: power stops at once, and the file system must survive it |
| **An output cut off** for 2 ms, or not good after 200 ms | Converters and inputs off, latched, red for a minute |

- The computer may draw 25 W with two batteries. If USB is off for overload and the only battery is pulled, the camera stops; nothing can
  catch that.
- **Gauge**: voltage and current of each battery, and the charge taken since it was put in.
- **Drain when off** [C]: about **30 uA** from each battery, 0.13 Ah in six months. Take them out to store.

## 6. Test each unit

One bench supply with a current limit, a second one, multimeter, 1 k and 5 Ohm 10 W. Stop at the first wrong value. No module, screen or
array until step 6.

1. Unpowered: ohmmeter on every `ILM`, `OVLO` and feedback resistor, on VM's solder link, and from each rail to ground.
2. No program in the MCU. Supply on A, limit 0.2 A, raise from 5 V: bus on at 6.3-6.75 V; lower: off at 5.7-6.15 V. B alike. With A at 7.0 V
   and B at 8.0 V: no current back into A.
3. 9 V on VBUS: bus on at 7.7-8.2 V, gone at 10.5-11.3 V. Do not pass 12 V.
4. A at 7.4 V, limit 1 A. Converter `EN` to 3.3 V: VM 4.02-4.18 V, 5 V 4.9-5.1 V, 3.3 V, then 2.2 V rail (2.27-2.37 V). 5 Ohm on each rail.
5. `EN` to ground. Second supply into each **converter output**, raise from 4 V: its eFuse output gone at 4.65-4.83 V (VM), 5.40-5.60 V (5
   V); do not pass 6.0 V. **A rail that does not cut is not used.**
6. Program. Press: green. Load steps 0.3-3 A on VM and 0.3-2 A on 5 V with an oscilloscope: under 5 % and no ringing. A USB-C charger: takes
   over. Pull A with B in under load: the rails do not blink. Then array, screen, last the module.

## 7. Worst cases

Calculated, unless said.

| Case | Check |
|---|---|
| Highest on the bus | USB 9 V + 5 % = 9.45 V; eFuse cuts at 11.3 V at the latest; converters 17 V, eFuses 23 V, bus capacitors 16 V |
| Lowest | battery cut at 5.7 V at the earliest; source pulled at that moment: 5.2 V; TPS54620 needs 4.5 V |
| Peak, 25 W, one battery at 6.4 V | 4.0 A of 4.5 A at least; eFuse 0.45 W at 28 mOhm: 20-35 K |
| VM at 4 A from 8.4 V | about 1.3 W in the TPS54620 [E]: 50 K at 40 C/W |
| 5 V at 2.5 A | about 0.9 W [E]: 36 K at 40 C/W |
| Both batteries full and empty mixed | the full one feeds alone; no backflow: 10 uA at most [S] |
| Battery shorted inside, other healthy | its eFuse blocks; its own fuse for the rest |
| 1000 nit screen (+0.7 A at 5 V) | 3.2 A of 4.0 A: carried |

## 8. Parts

LCSC, 2026-12-26: price of one in USD, stock.

| Part | Qty | $ | Stock |
|---|---|---|---|
| TPS259470ARPWR C3662799 | 5 | 1.38 | **3643** |
| TPS54620RGYR C29438 | 3 | 1.52 | 24224 |
| 74LVC125APW C6059 | 1 | 0.22 | 7449; TI C7813 |
| TPS62A02APDDCR C25687169 | 1 | 0.15 | 2944 |
| HUSB238_002DD C7471904 | 1 | 0.59 | 9642 |
| STM32G031G8U6 C432211 | 1 | 1.19 | 10268 |
| HT7533-1 C14289 (basic) | 1 | 0.16 | 125058 |
| BAT54C C916424; 2N7002; SMBJ16A C353386; USBLC6-2SC6 C7519 | 2 + 1 + 1 + 1 | 0.3 together | many |
| FXL0630-2R2-M C167218; -1R0-M C167216 | 3 + 1 | 0.10 | 22710 up |
| 330 uF 6.3 V 15 mOhm T520D337M006ATE015 C116744, 3.1 mm high | 3 | 1.41 | 3178; 25 mOhm C116745 |
| 220 uF 16 V polymer, 6.3 x 7.7 mm can: MA16V220M6X8 C46550461; OVZ221M1CTR-0608 C881921 | 2 | 0.19 | 34377; 97441 |
| 22 uF 25 V 0805 C45783; 10 uF 50 V 1206 C13585 (basic) | 8 + 5 | 0.24, 0.29 | millions |
| 35.7 k, 29.4 k, 10 k, 0.1 %: C2681604, C852690, C190095 | 1 + 1 + 2 | 0.03 | 3554 up |

Chips together about $15 [C].

## 9. Not checked

- NP-F550: real capacity, resistance, protection, contacts. Chargers of 20 W with this setting of the HUSB238.
- The module: the highest supply it stands, its peak current, whether it starts by itself.
- Protection against static, radio disturbance, ratings of the plugs. The simulations against a bench.
- This text was read against the data sheets on 2026-12-26 and corrected; the corrected text has had no second reader. The carrier's
  schematic was compared with it by script and by readers.

Sources: **ecp5** Lattice FPGA-DS-02012-3.4; **rtl** [RTL8211F](../datasheets/RTL8211F.md); pins of the controller: ST DS12992 p. 33, 36 to
39, and AN2606.
