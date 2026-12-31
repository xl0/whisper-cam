# Tile: the small camera with 32 microphones

A camera of its own (at a PC or a phone, with a phone's lens or a USB camera in the middle), the test board of
[`test-plan.md`](test-plan.md), and the rehearsal for the array: **where nothing is said here, `array-board.md` 3 to 7 holds.**
Schematic and board: `hardware/tile/`, routed, reviewed, not ordered (settings, cost, first power: its `ORDER.md`); `lib-tools/check_tile.py` checks both, currents in `tile.power.toml`. Places below in KiCad's mm,
seen from the parts' side.
**[S]** sourced, **[C]** calculated, **[E]** estimated or our choice.

## Board

- A disc round the camera hole and a tab for the electronics, 4 layers, solid ground plane, **1.0 mm**, the array's stack. The outermost port
  is 38.0 mm from the middle: disc of 94 mm round (150, 100), tab of 80 mm (x 110-190) down to y = 222: **94 x 169 mm**.
- **Tab below** (array -y), as on the array. The balls below are chosen for that.
- **A phone may lie on the parts' side**, its camera over the hole: above y = 168 nothing is higher than 3 mm. Jack, terminal, transformer, coil, USB sockets
  and pin row lie below that line.
- **Sound side bare and flat**: no parts; only the pins of jack and terminal and the pegs of the USB sockets stand out, at the tab's far end. Everything else SMT on the
  other side, which is the front (F.Cu) in KiCad. "Front" below is the sound side.
- Quantity: 5, all assembled. No board wash, no ultrasonic cleaning; at most 3 reflows [S] datasheets.

## Microphones and positions

- **32 x SPH0655LM4H-1** (LCSC C22376158), holes **0.8 mm**, not plated, ground ring 1.2 mm inside (Knowles: 1.025 [S]). Two types or holes on
  one board would blur the picture. One of the five boards gets SPH0641LU4H-1 (C2879853, field `LCSC_alt`; same footprint) on all places.
- **On a circle of 80 mm** round the camera hole: spot 12 / 6 degrees at 20 / 40 kHz, worst ghost -10 dB up to 60 kHz [C]. Nearest port
  14.9 mm from the middle, 7.4 mm or more between ports.
- Positions, data lines, clock nets, SELECT: `array-32.csv`, MK1 to MK32 in its order, seen from the front; KiCad x = 150 - x, y = 100 - y. Lines may
  be exchanged for the routing's sake, positions not.
- The footprint's origin is the port, the fab's library counts from elsewhere: use `hardware/lib-tools/fab.py`, not KiCad's position file.

## Mechanics

- **Camera hole 20 mm** in the middle: no part or track within 1 mm of it, nothing higher than 2 mm within 5 mm.
- 4 x M2.5 for plate, gasket, phone holder or the camera's front, 43 mm from the middle at 60, 150, 240, 330 degrees seen from the front (10 mm to
  the nearest port [C]); 6.5 mm free of copper on both outer layers under each head. 2 x 2.0 mm dowel holes, 43 mm, at 105 and 285 degrees.
  Two more M2.5 on the tab, against the plugs' forces: (114.5, 217) and (185, 185.5). Dowel holes and M2.5 are not plated.
- Holes, camera hole and fiducials are on the board only, not in the schematic.
- Class 2 ceramics (the microphone LDO's too) and all that switches: 24.7 mm or more from every port (needed: 10 and 25).
- Plates and gaskets (printed or cut, not on this order): 0.5 mm gasket with a hole per microphone; 1 mm plate, 2 mm holes; 2 mm plate,
  countersunk. The jig has a frame flush with the sound side round the disc.

## Circuit: microphones

- **Per microphone**: 100 nF C0G at VDD, 1206 (none smaller is stocked), about 1 mm away.
- **Clock**: 2 x LMK1C1104 at VMIC, one per 8 lines: U1 drives nets 1-4 (lower half), U2 nets 5-8 (upper half), four microphones per net. 0402 in series
  at each output, **0 ohm fitted** (15 to try); 33 ohm in each line from the FPGA (R17, R18), at the FPGA.
- **Data**: one trace per pair, short, straight to its ball: no series resistor, no pull.
- **VMIC**, 1.8 V, from TPS7A9001 (C840111) fed by `2V2` through a ferrite. It feeds the FPGA's banks 0 and 1 too, through a ferrite (`1V8_LOG`):
  microphones and banks rise together. Under 30 uVrms 10 Hz-100 kHz [E]. It must rise by **0.1 V/ms or more**, or the clock buffers may not
  start [S][lmk]: 1 uF at NR/SS with SS_CTRL at the input gives 0.27-0.62 V/ms [C].
- **Fault isolation**: 0 ohm in the feed of each clock net's four microphones.
- **Test points**, each with a ground pad: `5V_SW` and every rail; the 8 clock nets; both buffer inputs; DATA of lines 0, 7, 8, 15.
- **Border**: data, two clocks and VMIC are all that crosses the edge of the sheet Microphones.

## Circuit: FPGA, network, USB, carrier

| Block | What |
|---|---|
| FPGA | **LFE5U-25F-7BG256I** (C1550762), as on the array; as good and cheaper when in stock: -6BG256C (C1521614, `LCSC_alt`; none on 2026-12-31). Speed 6 holds the array's gateware with 64 microphones: 110 of 96 MHz, 127 of 125 [C, nextpnr, 2 seeds] |
| Flash, 24 MHz, LED | the array's |
| Network | the array's PHY - transformer T1 (G2406S, C507595, wired as on the carrier) - the flat cable's pads - RJ45 jack J2 without transformer; **one of the two is ever plugged**. PHY side: the four taps together, 100 nF to ground (voltage mode). Cable side: 75 ohm from each tap to one 1 nF 2 kV to the jack's shield, that by 1 nF 2 kV and 1 M to ground. In this order on the board, the pairs through J5's pads: the jack adds no stub, and is itself a few mm of one when the cable is used |
| Jack J2 | HC-RJ45-5JA-1-2 (C3000172), shielded, green and yellow LED, pins; land of Amphenol's RJHSE-5381 (C599446) and of C386757. SMD ones with LEDs are few and short-lived in stock |
| Flat cable J5 | the array's J1: same plug, pins, side (`array-link.md`). JTAG by U22 (74LVC125, `Ioff`), on only while the carrier feeds **and** holds `nJTAG_EN` low (Q771): a dead carrier cannot switch it on. Pull-ups of its host side at `3V3_MCU`. TMP102 as on the array. `DBG0`, `DBG1` shared with the pin row |
| Port "Program" J1 | HRO TYPE-C-31-M-12 (C165948), 5.1 k at each CC, TPD4E05U06; CH347F (C18221627), 8 MHz: JTAG by `openFPGALoader -c ch347f_jtag`, UART0. It lives on this port's VBUS alone (HT7533-1). U34 (74CBTLV3245, `Ioff`) parts it from the FPGA when the port is empty or the board off. Its outputs go through 330 ohm: U22, or an adapter at J4, wins |
| Port "Data" J6 | the same socket and protection; USB3320C-EZK (C132156), ULPI, 60 MHz from it. Ref. clock: the board's 24 MHz (REFSEL 111; up to 3.6 V, 500 ppm, 1 ns allowed [S]) by its own 150 ohm (limits what flows into the chip while its 1.8 V is missing), so that nothing beats with the microphones' clock. `ULPI_RESETB` 4.7 k down: off until the FPGA runs. RBIAS 8.06 k, VBUS 10 k, ID high, CPEN open. The USB device is logic in the FPGA (LUNA is proven on the ECP5 with ULPI): 32 microphones need 123 of some 300 Mbit/s |
| `1V8_USB` | an own LDO (TLV75518; TLV75718 has the same pins) for the USB3320C's core **and** its ULPI pins, and the FPGA's banks 6 and 7. The chip wants its core before its pins' supply [S]: so one rail for both; neither side can feed the other; no 60 MHz on the microphones' rail |
| Pin row J4 | 2 x 6, 2.54 mm, upright, **SMD** (nothing on the sound side): 1 `3V3` (100 ohm), 3 `TCK`, 4 `TMS`, 5 `TDI`, 6 `TDO`, 7 `UART_TX` (from the FPGA), 8 `UART_RX`, 9 `DBG0`, 10 `DBG1`, 2, 11, 12 ground. Never drive it with the board off |
| To the FPGA | `USB_VBUS`: "Data" is plugged. `CAR_ON`: the carrier feeds. **Network chip off: over MDIO** (register 0, bit 11: only its management stays alive [S]), so no part for it; the gateware must not live on its 125 MHz then |

**Balls** that the array has not, or has for other lines; all others are the array's. The FPGA lies with row A towards the microphones, corner A1
top left **seen from the parts' side**: network right, USB "Data" left, flash and JTAG below, so that no bundle crosses another. The lines' order
is that with the fewest crossings of straight ways from the ring to row A [C]; the layout may exchange them.

| Bank | Balls |
|---|---|
| 0, 1 (1.8 V), left to right | `PDM4` A2, `PDM6` A3, `PDM9` A4, `PDM7` A5, `PDM5` B5, `PDM8` A6, `PDM10` A7, `PDM11` A8, `FCLK1` A9, `PDM12` B9, `FCLK0` A10, `PDM3` A11, `PDM2` B11, `PDM14` A12, `PDM13` B12, `PDM1` A13, `PDM0` A14, `PDM15` B14 |
| 7 (`1V8_USB`), top to bottom as at the USB3320C, turned by 180 degrees | `ULPI_D7` D1, `ULPI_D6` E2, `ULPI_D5` E1, `ULPI_D4` F2, `ULPI_D3` F1, `ULPI_D2` G2, `ULPI_D1` G1, `ULPI_D0` H2, `ULPI_NXT` J2, `ULPI_CLK` J1 (PCLKT7_1), `ULPI_DIR` K1, `ULPI_STP` K2, `ULPI_RESETB` K3. Placed and routed at speed 6: 345 MHz, 6.9 ns to the pins [C, nextpnr] |
| 3, 8 (3.3 V) | `UART_TX` R12, `UART_RX` T13; `USB_VBUS` T6, `CAR_ON` R7 |

## Supply

Any of the sources, in any combination; none feeds another:

- **Either USB port, or the laboratory terminal J3** (Q901, AO3407A: reversal, and 12 V by mistake: +-20 V at its gate), each through its own TPS259470A onto `5V_SW`: blocks backwards, the highest feeds,
  equal ones share [S]; off above 5.4-5.6 V, limit 1.34 A (1.14-1.54), 0.6 V/ms.
  So a port that gives more than 5.4 V may be refused; it is taken again once it falls below 5.1 V, after a trip by current only when replugged.
- **The carrier before them**: two TPS2116 (U38, U39) take its `5V` and `2V2` as soon as its `5V` is above 4.3 V (4.0-4.6) [C], else `5V_SW` and the own
  converter. Both block backwards. The own converter (TPS62A02A, 2.28 V) is off while the carrier feeds; even running it could not sink the
  carrier's rail, U39 lies between. When the carrier comes or goes with a port plugged, the FPGA starts anew.
- Straight on VBUS: 1.1 uF at "Data", 2.1 uF at "Program". Switched on, the 5V capacitors draw some 40 mA.
- Core waits for 3.3 V. Links for a meter, 0 ohm 0805: 5V R906, 2V2 R909, VMIC R19, 3V3 R776, 1V1 R777.

| Rail, A typical / peak [E] | Network, one port | Data at a phone, network chip off | Carrier | Limit |
|---|---|---|---|---|
| VMIC with `1V8_LOG` | 0.08 / 0.09 | 0.08 / 0.09 | 0.08 / 0.09 | 0.5 |
| 1V1 | 0.25 / 0.40 | 0.25 / 0.40 | 0.25 / 0.40 | 0.5 |
| `1V8_USB` | 0 | 0.04 / 0.04 | 0.04 / 0.04 | 0.5 |
| 2V5, from 3V3 | 0.07 / 0.15 | 0.03 / 0.05 | 0.07 / 0.15 | 1 |
| 3V3, with 2V5 | 0.29 / 0.47 | 0.07 / 0.11 | 0.30 / 0.49 | 1; its LDO burns 0.5 / 0.8 W: copper and vias |
| 2V2 | 0.33 / 0.49 | 0.37 / 0.53 | 0.37 / 0.53, from the carrier | 2 |
| **5V** | **0.47 / 0.74** | **0.26 / 0.40** | **0.30 / 0.49**, from the carrier | eFuse, 1.14 at least |

These are the array's numbers, too high for 32 microphones. "Program" gives 0.04 / 0.05 A more to the CH347F.

**What a port may be asked for**: 0.5 A (USB 2.0) is enough for data without the network, so a phone is; with the network a port of 0.9 A or more. The
network chip stays in reset until the gateware lets it go, so the board starts at a phone too. For quiet measurements: laboratory supply, both USB
ports empty. USB's rhythm of 8 kHz lies in the band heard: compare the noise with USB and with the network.

## The layout

- **Quiet end, loud end**: FPGA (136, 167) with row A towards the microphones, their LDO beside it; USB, network, converter, CH347F, plugs further down.
- **Layers**: In1 whole ground. In2 ground, under the tab with areas for 5V, 3V3, 2V2, 1V1, 1V0, 2V5, 1V8_LOG, 1V8_USB. Signals and ground pour on both outer
  layers. The data lines keep ground below them up to y = 161; from there six short ends lie over 1V8_LOG.
- **By hand, keep**: both USB pairs; MDI; LINE (transformer, under the plug's body into its pads, out behind them, one via a line, on B.Cu to the jack: the plug's
  and the jack's order are opposite); RGMII, nested on F.Cu without a via; the converter's cell, with a rule area against foreign tracks; the eFuses' and switches' copper.
- The oscillator's 150 ohm for the USB3320C stands at the oscillator, so that the long line is not a stub on the FPGA's clock.
- No via lies under the solder paste of U3 and U28; their vias stand at the ends of the pad (U3 burns only 0.05 W).
- **Ground**: every capacitor's and chip's ground pad has a via within 1.5 mm of copper (`agent-loop/board/grounds.py`), but U20 T16 (2.6) and the
  microphones (up to 2.9 mm, through their ring: 2 mA).
- **Line side of the network: no isolation distance.** Ground lies 0.2 mm from the pairs, the taps and the shield's copper, on all layers, and under
  T1. Accepted for this board: indoor use, no surge test, no cable that leaves the building. T1 and the 2 kV capacitors still part the chip from
  the cable's common mode. The green LED's line (`CFG_LDO1`) goes round the line side, past C544's shield pad. Logic lines still there: `H_TMS` on the parts' side
  at the jack's pins (x = 178.2, no room elsewhere); TMS, `H_TCK` and `CFG_LDO0` (yellow LED) on B.Cu. A product needs the whole strip bare.
- No track on B.Cu comes nearer than 0.9 mm to a port's middle: the gasket lies there.
- C802, U33's second 100 nF, stands 6 mm from pin 21, at the end of a 0.4 mm track: no room nearer beside J4.

| Solved on the board (assumed stack) | |
|---|---|
| MDI, LINE; USB; ULPI, RGMII | 99.4 ohm; 89.4; 49.8 (medians; short stretches at pads up to 111, 99, 57) |
| Clocks | 50 ohm, 56 where a pad or neighbour leaves only 0.127 mm |
| Lengths | ULPI 8-13 mm, RGMII 42-46 out, 44-49 in (`RXD1` has a strap's stub), LINE pairs within 5 mm |
| Drop there and back, worst case | 5V 66 of 150 mV, 3V3 74 of 99, 2V5 73 of 75 (all from the port on), 1V1 28 of 33 |

| Number, for `kicad-physics`, at VMIC = 1.8 V | Value |
|---|---|
| Clock nets, target | 50 ohm single-ended, 10 % [E]: the buffer's output is 50 ohm at 3.3 V, 60 at 1.8 V [S][lmk] |
| Clock edge at the buffer | 0.35 ns typical, 0.7 maximum, 20-80 % into 5 pF [S][lmk]. Check with 0.35 |
| `MDI`, `LINE` pairs; USB pairs | 100 ohm; 90 ohm |
| ULPI | short, equal within 10 mm; 5.0 ns set-up at the USB3320C, 1.0-3.5 ns out of it [S], of 16.7 |
| Data lines | no target: short, slow; check the plane under them and coupling from the clocks |
| Load per microphone, per clock buffer | 2 mA [S]; about 4 mA at 4.8 MHz [C] |

## Open

- The CH347F's port and U34's behaviour while VBUS rises: measure. Whether the network chip's power-down is as low as taken here (0.03 A with the flash [E]).
- Gateware: `USB_VBUS` and `CAR_ON` need `PULLMODE=NONE` (the pull inside would shift their dividers); drive `DBG0`, `DBG1` only while
  `CAR_ON` is high, else they feed a dead carrier.
- Gateware: a top with these balls (`--board tile`), the USB device, the 2.4 MHz start-up clock that the SPH0641LU4H needs.

Left out: battery, screen, analog or reference microphones, IM72D128 or other footprints, translators.

[lmk]: https://www.ti.com/lit/ds/symlink/lmk1c1104.pdf
