# Carrier board: what to draw
**To be reworked before drawing**: new battery, and the computer itself comes onto this board (`PLAN.md`). In the case model it
is 172 x 82 mm.

Power, control and the connectors to everything but the Ethernet cable. **Nothing built or
measured**; not to be drawn until KiCad work resumes. **[S]** sourced, **[C]** calculated, **[E]**
estimated or our choice. Circuits and values: **`power.md` 3 and 5, to be drawn as written there**;
this file adds what it leaves open. Array side: `array-board.md`; keys: `controls-board.md`.

## 1. What is on it
| Block | Where it is specified |
|---|---|
| Pack input: TVS, TPS26600, its divider and settings, RTN island | `power.md` 3 |
| USB-C sink: HUSB238 (15 V, 2 A; D+, D- and CC to it), SMBJ16A | `power.md` 3, `HUSB238.md` |
| TPS2121 mux, 47 uF, 10 mOhm shunt, INA226 | `power.md` 3 |
| 12 V and 5 V: TPS62933F, each with TPS259470A, TVS, polymer | `power.md` 3 |
| 2.2 V: TPS62A02A (from the 5 V rail) | `power.md` 3 |
| STM32G031G8U6, TPS7B8133, BAV70, pin table | `power.md` 5 |
| Connectors below; spare I2C header; test points | here |

No codec, no sensors, no converters for the array (its LDOs are on it).

**Audio**: the Q6A has its own codec (WCD9385) and 3.5 mm jack [S][q6a], enabled in mainline. Bring
that jack to the case wall with a bought 3.5 mm extension cable; a USB audio dongle is the second
choice. Nothing on the carrier. (Alternative jack, if one is ever wired: PJ-320D C431535.)

**Sensors**: none. Ambient light would only dim the screen, which a key does; orientation changes
nothing in a camera held upright; temperature is on the array. **J10**, unfitted: 3V3, GND, SCL, SDA
on the MCU's I2C1 (JST GH SM04B-GHS-TB C189895; alt CJT C225127).

## 2. Connectors
**J1, dock** (B4P-VH, 3.96 mm, 10 A): 1 `PACK+`, 2 not fitted (remove the pin), 3 `TH`, 4 `PACK-`.
The fuse is in the dock. 0.75 mm2 wire. The Makita dock has no `TH`: pin 3 stays empty, and `ntc off`
is typed once (`power.md` 5).

**J2, USB-C** (TYPE-C-31-M-12, power only): VBUS A4/A9/B4/B9; CC1 A5, CC2 B5 to HUSB238 (no other
resistors); D+ A6+B6, D- A7+B7 to HUSB238; SBU open; GND; shell to GND. Panel opening in the case
wall, or a board-edge mount there.

**J3, computer's 12 V** (B3B-XH): 1 `+12V`, 2 `GND`, 3 `PWR_KEY` (2N7002 drain), in the order of the
Q6A's `J21`: 1 ADP12V_IN, 2 GND, 3 PWR_ON_KEY [S][q6a]. **J21 is a plain 1 x 3 at
2.54 mm** by Radxa's placement drawing [C]: no lock is drawn; confirm on a board.
**Reversed, this plug puts 12 V on the Q6A's power key line** (100 ohm, 5 V ESD diode [S][q6a]).
Use a polarised mate; if J21 takes none, glue the plug, mark both ends and **meter pin 1 before the
first plug**.

**J4, screen power** (B2B-XH): 1 `5V`, 2 `GND`; pigtail to a USB-C plug for the screen's power port
[S] `8DP-CAPLCD.md` (0.8 A; the outdoor screen 1.5 A). The camera and touch take USB from the Q6A.

**J5, array** (2 x 10 box header, DC3-20): the table in `array-board.md` 6, pin for pin. From this
side: 5V and 2V2 from the rails; `TDI TDO nJTAG_EN` straight to J6; `TCK` and `TMS` to J6 **through
47 ohm** (C25118), each with an unfitted 0402 capacitor to ground on the J5 side (the Q6A drives
weakly and TCK has no ground beside it on J6); SCL, SDA on I2C1; pin 18
`3V3_MCU` **through 100 ohm** (a shorted ribbon must not take the MCU down); grounds all.

**J6, computer's 40-pin header** (2 x 20 box header, straight ribbon, 20 cm or less):

| Pin | Q6A [S][q6a] | Here |
|---|---|---|
| 1 | 3V3 | `HOST_ON`: 100 k to PA7, **1 M from PA7 to ground** |
| 2, 4 | 5V | **not connected** |
| 6, 39 | GND | **not connected** |
| 9, 14, 20, 25, 30, 34 | GND | GND |
| 16 | UART6 TX, GPIO26 | 1 k to PA3 |
| 18 | UART6 RX, GPIO27 | **100 ohm** to PA2 |
| 19 | GPIO49 (SPI MOSI) | `TDI` |
| 21 | GPIO48 (MISO) | `TDO` |
| 22 | GPIO57 | `nJTAG_EN` |
| 23 | GPIO50 (SCLK) | `TCK`, 47 ohm |
| 24 | GPIO51 (CS0) | `TMS`, 47 ohm |
| others | | not connected |

The signals are 3.3 V behind auto-direction level translators [S][q6a]: drive them hard, or pull
them with more than 50 k. The UART's translator (pins 16, 18) pulls up with 10 k and needs a low of
0.15 V or less, so 100 ohm on the line it reads (0.05 V [C]). The JTAG pins' holds its last level:
**the host drives GPIO57 high from boot**. Pins 8 and 10 (UART5) are the Q6A's debug console: boot
firmware and kernel print there, and a stray character may stop the boot. Hence 16 and 18; Linux must
enable UART6.
**Wrong way round**: 6 and 39 open so that a ribbon turned or shifted by a row cannot join the Q6A's
5 V to ground [C]. Use a keyed housing at both ends; if the Q6A's header is bare (the schematic draws
a plain 2 x 20), hold the plug by a printed collar or glue, the right way round.

**J7, button and light** (B5B-XH, panel wires): 1 `BTN` (PA0), 2 GND, 3 red anode (PB5 - 1 k),
4 green anode (PB8 - 1 k), 5 cathodes (GND). Button: a sealed momentary push button (PBS-33B type).
LEDs: two 3 mm, red and yellow-green, in bezel holders.

**J8, SWD** (2 x 5, 1.27 mm, ARM layout): 1 3V3, 2 SWDIO (PA13), 3 GND, 4 SWCLK (PA14), 5 GND,
6-8 n/c, 9 GND, 10 NRST.

**J11, key board 5 V** (B2B-XH): 1 `5V` (rail, after its eFuse), 2 GND; 0.2 A reserved. **Unfitted**:
the key board takes its power and data from one USB cable to the Q6A (`controls-board.md`).

## 3. Changes and additions to `power.md`'s circuit
- **PA7**: the 1 M pull-down above, internal pull off. An internal pull-down (25-55 k) against the
  100 k series resistor would never read high [C].
- **PA2 (UART TX) stays high-impedance until `HOST_ON`**, and again when it falls: an idle-high
  output through 100 ohm would feed an unpowered Q6A's translator.
- **J5 pin 18**: 100 ohm, above.
- **Pack voltage**: PA5's divider on the eFuse output (470 k / 68 k) with 10 nF at the pin. PA1 is
  spare: no divider or capacitor on it.
- **INA226 A0 and A1 to ground** (address 0x40).
- Rails for the budget: the B0201 camera is a USB camera fed by the **Q6A**, so its 0.2-0.3 A at 5 V
  moves from the 5 V rail to the 12 V rail (+0.15 A peak); no change of parts.

## 4. Every net off a chip: unpowered, reset, carrier off, host powered elsewhere

| Net | State and protection |
|---|---|
| `SHDN` (PC6) | open drain; eFuse is **on** if the MCU floats it: driven low at every boot; converters stay off (`EN` 100 k down) |
| Converter `EN` (PB0, PB1) | 100 k down: off in reset |
| `USB off` (PA15), host key (PB4), NTC (PB3) | gates 100 k down (`power.md`); fit one on `OV1`'s diode side too only if the bench shows drift |
| `CP2` (PA8) | low or floating in reset: USB does not win until the MCU sets it |
| LEDs | off in reset |
| UART to host | section 3 (PA2, 100 ohm); host's TX and the translator's 10 k pull-ups (0.3 mA) into an unpowered or reset MCU: FT pins, 4.0 V allowed at VDD 0 [S] ST |
| JTAG, `nJTAG_EN` | passive here (47 ohm in TCK, TMS); the array's '125 takes them unpowered; `nJTAG_EN` may be low while the host boots: '125 on, FPGA unharmed; J2 adapter only with J6 out |
| I2C (PB6, PB7) | INA226 and TMP102 both on 3V3_MCU; J1's ribbon off: bus still works |
| `HOST_ON` | J6's ribbon off: reads low |
| Host on its own USB-C, carrier off | it also drives `J21` pin 1 [S][q6a]: TPS259470A blocks reverse current [S]; keep the Q6A's USB-C covered (`power.md` 3) |
| Screen: HDMI and touch from host, 5 V from here | if the screen joins the two 5 V inputs, one feeds the other when one side is off: eFuse blocks into the carrier; **measure** into the Q6A |
| Pack connected, everything off | about 60 uA (`power.md` 4) |

## 5. Test points (names as `power.md` 6 uses them)
Loops or 1 mm holes that take a clip: `PACK+`, `PACK-`, `RTN`, `EF_OUT`, `VBUS`, `MUX_OUT`,
`SH_OUT`, `CONV12`, `CONV5` (step C3 feeds a supply in here), `RAIL12`, `RAIL5`, `2V2`, `3V3_MCU`,
and three ground posts. Pads: `UVLO`, `OVP`, `OV1`, `PR1`, `CP2`, `EN12`, `EN5`, `SHDN`, `RAIL_FLT`,
`SCL`, `SDA`, `UART` two, `HOST_ON` (J6 pin 1: the bench adapter's 3.3 V goes here or on the pin),
`NRST`. All on the side that faces the back of the case.

## 6. Board, place, cooling
- **4 layers, 1.6 mm, about 100 x 65 mm, parts on one side** [E]. Stack: parts and power, ground,
  ground, signals.
- **In the case**: behind the array, beside the camera: Q6A high up under the top-face heatsink,
  camera at the array's centre, carrier below it, over the grip, where the dock and panel wires enter.
  The array's jack stands 13.3 mm behind its board: keep the carrier clear of the tab or notch it.
  Depth fits the 65 mm case only on paper: model it.
- **Heat** [C, E]: about 1 W typical, 2 W peak in converters and protection; planes suffice. The
  1000 nit screen needs the 5 V converter reworked first (`power.md` 7).

## 7. Layout rules, most important first
1. Each buck: input capacitor, IN and GND pins in one tight loop on the top layer, ground unbroken
   below; boot capacitor and inductor close; feedback from the output capacitor, away from the switch
   node.
2. TPS26600's `RTN` is its own copper under the part and its divider; it touches `GND` nowhere.
3. TVS and polymer capacitor at each rail eFuse's output, short and wide: they are the protection.
4. Shunt with Kelvin sense lines to the INA226 as a pair.
5. Converters and inductors at the board's end farthest from the camera and the array's mics; molded
   inductors only.
6. **Ceramics with ripple sing**: on the 12 V and 5 V rails use the listed polymers for bulk, add no
   22 uF ceramics beyond those the loop needs (six on 12 V, three on 5 V), and place them symmetric
   on both sides.
7. Mux output, rails: 1 mm track per ampere or pours. 0.1 % resistors where `power.md` says.
8. USB-C and dock connectors at the edge, their TVS first in the path.

## 8. Parts (LCSC, 2026-12-24: price of one, stock). ICs, TVS, diodes, FETs: `power.md` 8

| Part | LCSC, $, stock | Alternative |
|---|---|---|
| L 12 V: FXL0630-8R2-M (Isat 6 A) | C167222, 0.17, 22860 | MWSA0603S-8R2MT C408450 (check Isat) |
| L 5 V: FXL0630-6R8-M (6 A) | C167221, 0.17, 137595 | MWSA0603S-6R8MT C408449 (check) |
| L 2.2 V: FXL0630-1R0-M (15 A) | C167216, 0.17, 12770 | MWSA0603S-1R0MT C112125 (check) |
| Mux out: 47 uF 35 V polymer MA35V47M6X6 | C46550468, 0.20, 55000 | KNSCHA C2998022 (leaded), 3885 |
| 12 V: 100 uF 25 V polymer CT025M101 | C45406488, 0.25, 11575 | JBLM2101M025 C19270705, 1120 |
| 5 V: 330 uF 6.3 V **10 mOhm** APXF6R3ARA331 | C133476, 0.30, 965 | ULR337M0JE08RR C840172 (leaded), 5000 |
| 22 uF 35 V 1210 (6) | C778721, 0.29, 37240 | C6120016, 0.19, 37600 |
| 22 uF 25 V 0805 | C45783, 0.05, assembly 3.7 M | C86816, 0.12, 204000 |
| 10 uF 50 V 1206 | C13585, 0.07, assembly 2.2 M | C77092, 0.20, 129000 |
| J1 B4P-VH(LF)(SN) | C160317, 0.12, 54385 | XY VH clone C51940133 |
| J2 TYPE-C-31-M-12 | C165948, 0.19, 168855 | C56112381, 0.06, 8880 (check land) |
| J3; J4, J11; J7 (XH 3, 2, 5) | C144394; C158012; C157991 (0.04-0.09) | C68817; C2908600; C2908603 |
| Cable housing XHP-5 and others | C144404, 0.03 | TJC3 C22374320 |
| J5 DC3-2.54-20PAS | C2977593, 0.12, 9665 | BH254V-20P C492444 |
| J6 BH254V-40P | C48687632, 0.31, 381 | DC3-2.54-40PAS C5156665, 367 |
| 0402 47, 100 ohm | C25118, C25076 | any 1 % |
| J8 X1270WVS-2x05B | C2962219, 0.62, 8017 | any 1.27 mm 2 x 5 |
| Button PBS-33B with leads | C5274681, 0.79, **127**; momentary, sealing to confirm | any sealed 12 mm momentary |
| LEDs 204-10SURD, 204-10SUGC | C99772, 0.04; C2927624, 0.06 | XL-304SURC C2895463; XL-304UGC C2895461 |

**No drop-in second source** for the TI and ST parts of `power.md`, only other packages or grades:
TPS26600RHFR C2155767, STM32G031G6U6 C432210 (45), TPS7B8133QDRVRQ1 C2864449, INA226AIDGST
C2653870. The **TPS62933F has none** (the other variants skip pulses).

## 9. Cost: 5 boards, 2 assembled [E, no quote]
About **$260, or $130 a working board**: parts for two and spares 60 (ICs 18 a board [C, `power.md`]);
5 PCBs 15-30; assembly, some 30 extended parts, 130; shipping 40. Cables and panel parts about $15
a unit.

## 10. Open, and what decides it
- What sits in J21, whether the 40-pin header is shrouded, UART6 in the device tree: a Q6A.
- GPIO57's state at boot; JTAG bit-bang speed and edges over two ribbons and the translator; the
  UART through its translator: a Q6A and any ECP5 board.
- Load steps, converter noise in the microphones, eFuse delay: the first board, **before the Q6A is
  plugged in**. PD chargers: `power.md`, "Reviewed".
- Screen back-feed into the Q6A: the screen.
- Board outline and holes: the case model.

## Reviewed
A second reader, on paper (2026-12-24), found right: pins of USB-C, TMP102, SWD and the Q6A headers;
J1 (array) and J5 match pin for pin, a turned ribbon there meets eFuse and converter limits and the
header is keyed; translators are high-impedance with either supply off. A second pass found the
fixes solved as meant: **the board may be drawn**.

[q6a]: datasheets/Q6A-headers.md
