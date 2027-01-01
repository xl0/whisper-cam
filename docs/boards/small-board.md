# The small board

The small board has 32 microphones round a hole of 20 mm, through which a USB camera or the camera of a phone looks. With its own FPGA,
network jack and two USB-C ports it is a small acoustic camera that needs only a PC or, once an app is written, a phone. It is also
the first board to be built: it tests the microphones, the hole under them and the circuits that the [array](array.md) uses too. It has the
array's flat cable plug, so it can take the array's place in the camera.

**What is on it, and what is plugged where?**

![Microphones, FPGA, network and USB chips, and the five plugs of the small board with what they lead to](../figures/small-board-overview.svg)

**What feeds what?** The carrier goes first; without it, whichever port has the highest voltage. Values and limits: "Supply" below.

![Three ports through eFuses, two supplies from the carrier, two switches, a converter and the regulators](../figures/small-board-power.svg)

**How do the signals go?** Everything meets in the FPGA. The sound leaves by the network or by USB.

![Buses of the small board with their wires, speeds and levels](../figures/small-board-signals.svg)

**Where is it on the board?** The microphones stand round the hole, all that is loud at the other end.

![The small board seen from the side with the parts, its blocks named](../figures/small-board-places.svg)

State: drawn, routed and reviewed in `hardware/tile/`; ready to order, not ordered, **not built or measured**. How to order it, what it
costs and how to switch it on: [ORDER.md](../../hardware/tile/ORDER.md). What it is to find out: [TEST_PLAN.md](../TEST_PLAN.md). **Where
nothing is said here, [array.md](array.md) 3 to 7 holds.** Places are in KiCad's mm, seen from the parts' side. Marks: **[S]** from a
source, **[C]** calculated, **[E]** estimated or our choice.

## Board

What shape is it, and what must stay free?

- A disc of 94 mm round (150, 100) and a tab of 80 mm (x 110 to 190) down to y = 208.5: **94 x 155.5 mm**, 4 layers, **1.0 mm**, the array's
  stack, whole ground plane. The outermost port is 38.0 mm from the middle.
- **The side of the sound is bare and flat**: only the pins of jack and terminal and the pegs of the USB sockets stand out, at the far end
  of the tab. It is the back (B.Cu) in KiCad; the parts are on the front (F.Cu).
- **A phone may lie on the parts' side**, its camera over the hole, turned so that it reaches from the hole over the round end and beyond:
  there nothing is higher than 3 mm. Over the tab it cannot lie: jack, terminal, transformer, coil and sockets are higher.
- No washing, no ultrasonic cleaning, at most 3 reflows [S].

## Microphones and positions

- **Two types of microphone and two sound holes, 2 x 2**, eight microphones each: SPH0655LM4H-1 (C22376158) and SPH0641LU4H-1 (C2879853), holes
  of 0.6 and 0.8 mm, not plated, ground ring 1.2 mm inside (the maker draws 1.025). Pads, ring, paste and courtyard are the same for all
  four; only the drill differs. So one board answers which of them the array gets ([TEST_PLAN.md](../TEST_PLAN.md) 5).

| Data lines (MK = 2 x line + 1, + 2) | Microphone | Hole |
|---|---|---|
| 0, 3, 4, 10 | SPH0655LM4H-1 | 0.8 mm |
| 2, 9, 11, 13 | SPH0655LM4H-1 | 0.6 mm |
| 5, 8, 14, 15 | SPH0641LU4H-1 | 0.8 mm |
| 1, 6, 7, 12 | SPH0641LU4H-1 | 0.6 mm |

- The two of a data line are alike. Each group is spread round the whole ring, its middle within 4.4 mm of the board's. Chosen and judged by
  `agent-loop/array/mix.py`. **Half a board still makes a map, but a poor one** [C]:

| Microphones | Spot at 20 / 40 kHz | Strongest ghost at 20 / 40 kHz, source straight ahead |
|---|---|---|
| all 32 | 12.1 / 6.0 degrees | -11.2 / -10.2 dB |
| 16 SPH0655LM4H-1 | 11.9 / 5.9 | -4.6 / -4.1 |
| 16 SPH0641LU4H-1 | 12.3 / 6.2 | -4.2 / -4.0 |
| 16 holes of 0.8 mm | 12.0 / 6.0 | -4.4 / -4.4 |
| 16 holes of 0.6 mm | 12.3 / 6.2 | -5.6 / -5.0 |

- A half finds one source, not a second one 4 dB weaker; a group of eight makes no map (ghosts at -1 dB). The numbers for all 32 hold
  once the types are brought to one level and phase: the second type is 11 dB louder, and between 15 and 35 kHz their phases are far
  apart. A calibration file for each channel does that; a first one comes from the data sheets ([host/README.md](../../host/README.md), "Calibration").
- The microphones stand irregularly within a circle of 80 mm. Calculated: a spot of 12 degrees at 20 kHz and 6 at 40 kHz, the strongest ghost at -10 dB
  up to 60 kHz. The nearest port is 14.9 mm from the middle; ports are 7.4 mm or more apart.
- Places, data lines, clock nets, SELECT, type and hole are in `docs/array-32.csv`, MK1 to MK32 in its order, seen from the side of the sound; KiCad x =
  150 - x, y = 100 - y. The routing may exchange lines, not places.
- The footprint's origin is the port, the factory's library counts from elsewhere: use `hardware/lib-tools/fab.py`, not KiCad's position
  file.

## Mechanics

- **Camera hole 20 mm**: no part or track within 1 mm, nothing higher than 2 mm within 5 mm.
- 4 screws M2.5 for plate, gasket or phone holder, 43 mm from the middle at 60, 150, 240 and 330 degrees seen from the front, 10 mm to the
  nearest port [C]; 6.5 mm free of copper on both outer layers. 2 dowel holes of 2.0 mm, 43 mm, at 105 and 285 degrees. Two more M2.5 on the
  tab against the forces of the plugs: (114.5, 203.5) and (185, 172). None is plated. These holes, the camera hole and the fiducials are on
  the board only, not in the schematic.
- **Distance to the nearest port**, from middle to middle: class 2 ceramics 11.7 mm (C38; needed: 10, the maker's rule); what switches 25.3 mm
  (USB3320C; needed: 25), converter and coil 37, CH347F 60. The USB3320C is why the tab is not shorter still.
- For the tests, printed or cut, not part of the order: gasket 0.5 mm with a hole for each microphone; plate 1 mm with 2 mm holes; plate 2
  mm, countersunk; and a jig with a frame flush with the sound side round the disc.

## Circuit: microphones

The circuit of one pair is drawn in [ARCHITECTURE.md](../ARCHITECTURE.md) 4.

- **Each microphone**: 100 nF C0G at VDD, in 1206, about 1 mm away.
- **Clock**: 2 x LMK1C1104, one for each 8 lines: U1 drives nets 1 to 4 (lower half), U2 nets 5 to 8 (upper half), four microphones a net.
  At each output an 0402 (R9 to R16), **47 nH fitted**: a coil, Sunlord SDCL1005C47NJTDF (C27151, 5 %), of low Q on purpose, because a
  wire-wound one rings. With 0 ohm the simulation shows that double clock edges are possible at the microphones ([clock lines](../simulations/clock_lines));
  0 ohm is the thing to try if the measured edges are clean. The slowest edges are up to 4.8 ns in the worst corner [C]; the data sheet's
  test condition is 3 ns. 33 ohm in each line from the FPGA (R17, R18), at the FPGA.
- **The two types, electrically**: nothing on the board has to differ.

| | SPH0655LM4H-1 | SPH0641LU4H-1 [S] | At this board |
|---|---|---|---|
| Supply | 1.65 to 3.6 V | 1.62 to 3.6 V | 1.8 V |
| Current at 4.8 MHz | 1.85 mA | not given; 0.85 at 3.07 MHz | planned with 2 mA |
| Duty of the clock | 40 to 60 % | **48 to 52 %** | 50 % at 4.8 MHz; **48 % at 3.84 MHz, no margin** |
| Clock's thresholds | 0.35, 0.65 of the supply | 0.3, 0.7 | |
| Clock input | 15 pF | **not given** (its sister SPH0641LM4H-1: 5) | with the coil clean from 3 to 20 pF [C] ([clock lines](../simulations/clock_lines)) |
| Data driven after the edge | 18 to 35 ns | 18 to 40 ns | the instant of reading is set for 8 lines at once, both types among them: search for one that suits both |
| Data let go | 5 to 16 ns | 3 to 16 ns | |
| SELECT high | drives after the rising edge | the same | |
| Start | 35 ms, any clock from 1.1 MHz | 50 ms, **not above 2.475 MHz**, then 10 ms to change | 2.4 MHz for 100 ms suits both |

- **Data**: one short track for each pair, straight to its ball; no resistor, no pull.
- **VMIC**, 1.8 V, from a TPS7A9001 fed by 2.2 V through a ferrite, estimated under 30 uV rms from 10 Hz to 100 kHz. Through a ferrite
  (`1V8_LOG`) it also feeds the FPGA's banks 0 and 1, so that microphones and banks rise together. It must rise by **0.1 V/ms or more**, or
  the clock buffers may not start [S][lmk]: 1 uF at NR/SS with SS_CTRL at the input gives 0.27 to 0.62 V/ms [C].
- **To find faults**: 0 ohm in the supply of the four microphones of each clock net. **Test points**, each with ground: `5V_SW` and every
  supply; the 8 clock nets; both buffer inputs; DATA of lines 0, 7, 8 and 15.

## Circuit: FPGA, network, USB, carrier

| Block | What |
|---|---|
| FPGA | **LFE5U-25F-7BG256I** (C1550762), as on the array. The cheaper -6BG256C (C1521614, `LCSC_alt`) does as well, when in stock |
| Flash, 24 MHz, light | the array's |
| Network | network chip, transformer T1 (G2406S, C507595), the pads of the flat cable, jack J2; **one of the two is ever plugged**. Taps as on the array. The pairs pass through J5's pads, so the jack adds no stub; with the cable in use the jack is a stub of a few mm |
| Jack J2 | HC-RJ45-5JA-1-2 (C3000172), shielded, green and yellow light. The land also takes Amphenol's RJHSE-5381 (C599446) and C386757 |
| Flat cable J5 | the array's J1: same plug, pins and side ([array-link.md](array-link.md)). JTAG through U22 (74LVC125, `Ioff`), on only while the carrier feeds **and** holds `nJTAG_EN` low (Q771). Pull-ups of its host side at `3V3_MCU`. TMP102 as on the array. `DBG0`, `DBG1` shared with the pin row |
| Port "Program" J1 | HRO TYPE-C-31-M-12 (C165948), 5.1 k at each CC, TPD4E05U06; CH347F (C18221627), 8 MHz: JTAG by `openFPGALoader -c ch347f_jtag`, and a serial line. It lives on this port alone (HT7533-1). U34 (74CBTLV3245, `Ioff`) parts it from the FPGA while the port is empty or the board off. Its outputs go through 330 ohm: U22, or an adapter at J4, wins |
| Port "Data" J6 | the same socket and protection; USB3320C-EZK (C132156), ULPI, 60 MHz from it. Its reference is the board's 24 MHz (REFSEL 111; up to 3.6 V, 500 ppm, 1 ns allowed [S]) through its own 150 ohm, which limits what flows into the chip while its 1.8 V is missing: so nothing beats with the microphones' clock. `ULPI_RESETB` 4.7 k down: off until the FPGA runs. RBIAS 8.06 k, VBUS 10 k, ID high, CPEN open. The USB device itself is logic in the FPGA; 32 microphones need 123 of some 300 Mbit/s |
| `1V8_USB` | an own regulator (TLV75518; TLV75718 has the same pins) for the USB3320C's core **and** its ULPI pins and the FPGA's banks 6 and 7. The chip wants its core before its pins' supply [S], so one supply serves both; neither side can feed the other, and no 60 MHz reach the microphones' supply |
| Pin row J4 | 2 x 6, 2.54 mm, SMD: 1 `3V3` (100 ohm), 3 `TCK`, 4 `TMS`, 5 `TDI`, 6 `TDO`, 7 `UART_TX` (from the FPGA), 8 `UART_RX`, 9 `DBG0`, 10 `DBG1`, 2, 11, 12 ground. Never drive it with the board off |
| To the FPGA | `USB_VBUS`: "Data" is plugged. `CAR_ON`: the carrier feeds. Both need `PULLMODE=NONE`, for a pull inside would shift their dividers. The network chip is switched off by command (register 0, bit 11): only its management stays alive, so the gateware must not live on its 125 MHz then |

**Balls** that differ from the array's; all others are the same. The FPGA lies with row A towards the microphones, corner A1 top left **seen
from the parts' side**: network right, USB "Data" left, flash and JTAG below, so that no bundle crosses another. This table is read by
`check_tile.py`.

| Bank | Balls |
|---|---|
| 0, 1 (1.8 V), left to right | `PDM4` A2, `PDM6` A3, `PDM9` A4, `PDM7` A5, `PDM5` B5, `PDM8` A6, `PDM10` A7, `PDM11` A8, `FCLK1` A9, `PDM12` B9, `FCLK0` A10, `PDM3` A11, `PDM2` B11, `PDM14` A12, `PDM13` B12, `PDM1` A13, `PDM0` A14, `PDM15` B14 |
| 7 (`1V8_USB`), top to bottom as at the USB3320C, turned by 180 degrees | `ULPI_D7` D1, `ULPI_D6` E2, `ULPI_D5` E1, `ULPI_D4` F2, `ULPI_D3` F1, `ULPI_D2` G2, `ULPI_D1` G1, `ULPI_D0` H2, `ULPI_NXT` J2, `ULPI_CLK` J1 (PCLKT7_1), `ULPI_DIR` K1, `ULPI_STP` K2, `ULPI_RESETB` K3. Timing with the USB device: [FIT.md](../../gateware/FIT.md) |
| 3, 8 (3.3 V) | `UART_TX` R12, `UART_RX` T13; `USB_VBUS` T6, `CAR_ON` R7 |

## Supply

Which source feeds, and what may be asked of it? Any of them, in any combination; none feeds another.

- **Either USB port, or the laboratory terminal J3** (Q901, AO3407A, stands reversal, and 12 V by mistake), each through its own TPS259470A
  onto `5V_SW`. These block backwards; the highest feeds, equal ones share [S]. Off above 5.4 to 5.6 V, limit 1.34 A (1.14 to 1.54), 0.6
  V/ms. So a port that gives more than 5.4 V may be refused. It is taken again below 5.1 V; after a trip by current only when plugged anew.
- **The carrier before them**: two TPS2116 (U38, U39) take its 5 V and 2.2 V as soon as its 5 V is above 4.3 V (4.0 to 4.6) [C], else
  `5V_SW` and the board's own converter (TPS62A02A, 2.28 V), which is off while the carrier feeds. When the carrier comes or goes with a
  port plugged, the FPGA starts anew, after 6 to 15 ms; after 0.13 s (0.31 at most) if the carrier is switched off with its cable in: R915, 1 k
  from `5V_CAR` to ground, empties the carrier's 330 uF. It costs 5 mA there ([changeover](../simulations/supply_changeover)).
- Straight on VBUS: 1.1 uF at "Data", 2.1 uF at "Program". Charging the 5 V capacitors takes some 90 mA.
- **C934 to C937**, 4 x 22 uF on `5V`, of which some 47 uF are left at 5 V, bridge the 50 us until the second eFuse conducts when the higher
  of two USB ports is pulled: 5 V falls to 4.0 instead of 3.2 V, the 3.3 V not at all.
- **3V3 from U26, LD39100PU33R** (C155574): 1 A, 3 x 3 mm with a pad, 6 vias in it; 0.4 V of dropout at most at 1 A. EN hangs on its input, PG is
  open; the core waits for `3V3` itself. It rises with the 5 V, 0.6 V/ms. 79 to 94 °C at the peak in 50 °C air by its own heat, up to 118 with
  all parts at their peak ([heat](../simulations/heat)).
- The core waits for 3.3 V. Links for a meter, 0 ohm in 0805: 5 V R906, 2.2 V R909, VMIC R19, 3.3 V R776, 1.1 V R777.

| Rail, A typical / peak [E] | Network, one port | Data at a phone, network chip off | Carrier | Limit |
|---|---|---|---|---|
| VMIC with `1V8_LOG` | 0.08 / 0.09 | 0.08 / 0.09 | 0.08 / 0.09 | 0.5 |
| 1V1 | 0.25 / 0.40 | 0.25 / 0.40 | 0.25 / 0.40 | 0.5 |
| `1V8_USB` | 0 | 0.04 / 0.04 | 0.04 / 0.04 | 0.5 |
| 2V5, from 3V3 | 0.07 / 0.15 | 0.03 / 0.05 | 0.07 / 0.15 | 1 |
| 3V3, with 2V5 | 0.29 / 0.47 | 0.07 / 0.11 | 0.30 / 0.49 | 1; its LDO, U26, burns 0.5 / 0.8 W |
| 2V2 | 0.33 / 0.49 | 0.37 / 0.53 | 0.37 / 0.53, from the carrier | 2 |
| **5V** | **0.47 / 0.74** | **0.26 / 0.40** | **0.30 / 0.49**, from the carrier | eFuse, 1.14 at least |

These are the array's numbers, too high for 32 microphones. "Program" gives 0.04 / 0.05 A more to the CH347F.

**What to ask of a port**: 0.5 A (USB 2.0) is enough for sound over USB without the network, so a phone is; with the network 0.9 A or more.
The network chip stays in reset until the gateware lets it go, so the board starts at a phone too. For quiet measurements: laboratory
supply, both USB ports empty. USB's rhythm of 8 kHz lies in the band heard; compare the noise with USB and with the network.

## The layout

What must a later change keep?

- **Quiet end, loud end**: FPGA at (136, 153.5) with row A towards the microphones, their regulator beside it; USB, network, converter and
  plugs further down.
- **Layers**: In1 whole ground. In2 ground, under the tab with areas for the supplies. Signals and poured ground on both outer layers. The
  data lines keep ground below them up to y = 147.5; from there six short ends lie over `1V8_LOG`.
- **Laid by hand, keep**: both USB pairs; MDI; LINE (transformer, under the plug's body into its pads, out behind them, one via a line, on
  B.Cu to the jack); RGMII, nested on F.Cu without a via; the converter's cell, with a rule area against foreign tracks; the copper of
  eFuses and switches.
- The 150 ohm for the USB chip's reference stand at the oscillator, so that the long line is no stub on the FPGA's clock.
- No via lies under the solder of U3 and U28; their vias stand at the ends of the pad (U3 burns only 0.05 W). U26 has 6 under its solder, for
  the heat: they must be closed.
- **Ground**: every capacitor's and chip's ground pad has a via within 1.5 mm of copper (`agent-loop/board/grounds.py`), but for U20 T16
  (2.6) and the microphones (up to 2.9 mm, through their ring: 2 mA).
- **Cable side of the network: no distance for isolation.** Ground lies 0.2 mm from the pairs, the taps and the shield's copper, on all
  layers and under T1. Accepted for indoor use without a surge test and without a cable that leaves the building. Logic lines there: the
  green light's (`CFG_LDO1`) past C544's shield pad; `H_TMS` at the jack's pins (x = 178.2); TMS, `H_TCK` and `CFG_LDO0` on B.Cu. A product
  needs the whole strip bare.
- No track on B.Cu comes nearer than 0.9 mm to a port's middle: the gasket lies there.
- C802, the second 100 nF of U33, stands 6 mm from pin 21, for want of room beside J4.

| Solved on the board (assumed stack) | |
|---|---|
| MDI, LINE; USB; ULPI, RGMII | 99.4 ohm; 89.4; 49.8 (medians; short stretches at pads up to 111, 99, 57) |
| Clocks | 50 ohm, 56 where a pad or neighbour leaves only 0.127 mm |
| Lengths | ULPI 8-13 mm, RGMII 42-46 out, 44-49 in (`RXD1` has a strap's stub), LINE pairs within 5 mm |
| Drop there and back, worst case | 5V 67 of 150 mV, 3V3 74 of 99, 2V5 74 of 75 (all from the port on), 1V1 27 of 33 |

| Number, for `kicad-physics`, at VMIC = 1.8 V | Value |
|---|---|
| Clock nets, target | 50 ohm single-ended, 10 % [E]: the buffer's output is 50 ohm at 3.3 V, 60 at 1.8 V [S][lmk] |
| Clock edge at the buffer | 0.35 ns typical, 0.7 maximum, 20-80 % into 5 pF [S][lmk]. Check with 0.35 |
| `MDI`, `LINE` pairs; USB pairs | 100 ohm; 90 ohm |
| ULPI | short, equal within 10 mm; 5.0 ns set-up at the USB3320C, 1.0-3.5 ns out of it [S], of 16.7 |
| Data lines | no target: short, slow; check the plane under them and coupling from the clocks |
| Load per microphone, per clock buffer | 2 mA [S]; about 4 mA at 4.8 MHz [C] |

## Open

- How fast the 3.3 V rises (U26 has no soft start; the network chip wants 0.5 ms or more): measure.
- The behaviour of the CH347F's port and U34 while VBUS rises: measure.
- Whether the network chip takes as little when switched off as assumed (0.03 A with the flash [E]).
- USB data: the gateware's USB device and the host's side run in simulation, never on hardware. First steps: [gateware/README.md](../../gateware/README.md),
  "USB device". It needs a vendor and product number of its own.
- At a sleeping host the board goes on taking some 0.25 A, where USB allows 2.5 mA.
- The start-up clock of 2.4 MHz that the SPH0641LU4H-1 needs is in the gateware; it was never tried on the part. Its first 10 ms after the
  change to 4.8 MHz may be wrong.

Left out on purpose: battery, screen, analog or reference microphones, footprints for other makers' microphones.

## Checks

In `hardware/tile/`: `kc export netlist -o OUT && python3 ../lib-tools/check_tile.py OUT/tile.net [ARRAY.net CARRIER.net]`. Currents:
`tile.power.toml`. The gateware's pins: `python3 gateware/scripts/check_board.py`.

[lmk]: https://www.ti.com/lit/ds/symlink/lmk1c1104.pdf
