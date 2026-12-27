# Carrier board: what to draw

2026-12-26, second version: the computer module sits on it. **Nothing built or measured; reviewed on paper (10).** **[S]** sourced,
**[C]** calculated, **[E]** estimated or our choice. Power circuits and values: **`power.md` 3 and 5, to be drawn as written there**;
this file adds the rest. The cable to the array: `array-link.md`; keys: `controls-board.md`; every pin of the module: `radxa-cm5-pins.csv`.

## 1. What is on it

| Block | Where |
|---|---|
| Inputs, rails, always-on supply, power MCU | `power.md` 3, 5 |
| Socket for the computer module: Radxa CM5 first, our own RK3588 module later | 2 |
| Wi-Fi: M.2 E-key socket for a 2230 card, with its own 3.3 V | 3 |
| USB: hub with four ports; clock chip with coin cell; microSD | 3 |
| Connectors to everything else; the flat cable to the array with the Ethernet transformer | 4 |

**Two small boards beside it**: at the case wall the USB-C socket with HUSB238, TVS and ESD parts (**port board**, on J2); at the batteries their
contacts and fuses (**contact board**, on J1).

Not on it: an RJ45 jack, sound (a USB sound stick on J9), sensors (temperature is on the array), charging.

## 2. The module's socket

Three **DF40C-100DS-0.4V(51)** (C597931), 1.5 mm stack [E: Radxa states none]: `XA` = module's U13-A, pins 1-100; `XB` = U13-B, 101-200;
`XJ` = its J1. **Pads, holes and outline: `radxa-cm5-footprint.csv`**, from Radxa's STEP, DXF and placement drawing; origin the chip's centre, seen from
the carrier's module side. `XA` at x 20.98, `XB` at -13.08 (y 8.13), `XJ` at 4.03, 29.68; holes 2.6 mm; outline 41 x 56 mm.
- **`XJ` counts mirror-wise**: odd and even rows are swapped against `XA`, `XB` and KiCad's footprint. It gets a footprint of its own. One drawing says
  so: **before ordering, on a module**: the contact at -4.17, 31.22 beeps to `XA` 84.
- **Nothing under the module**: its memory comes to 0.3 mm of the carrier [C]. The screws need 1.5 mm spacers below, about 2.6 mm above.
- The module starts by itself when `VM` comes [S]; the power key is the fallback. Contacts carry 0.3 A each by Hirose, the six of `VM` 0.5: as every Pi module.

| Function | Pins (Radxa CM5) | Here |
|---|---|---|
| Supply | XA 77, 79, 81, 83, 85, 87 | `VM` |
| HDMI's 5 V | XB 106 | `5V` through a 0 Ohm link (on a Pi CM5 this pin is an output) |
| Ground | all of them in the table | ground |
| 3.3 V out | XA 84, 86; XJ 92 | `3V3_HOST`: pull-ups, clock chip, SD, `HOST_ON`. 0.3 A at most [E: limit unknown] |
| 1.8 V out | XA 88, 90 | test pad |
| IO reference, **an output** | XA 78 | open; unfitted 0 Ohm to `3V3_HOST`, for a Pi CM5 only |
| Power key | XA 99 (Radxa); XA 92 on a Pi CM5 | drain of the MCU's 2N7002, by a **three-way solder link**, 99 closed |
| Reset; maskrom; recovery | XA 92; XA 93; XJ 26 | pads; a small button to ground; pads |
| HDMI 0 | XB 170/172, 176/178, 182/184, 188/190; 151, 153, 199, 200 | J3; levels and pull-ups are on the module [S] |
| Ethernet | XA 3-12 | T1001, then J8 |
| Time mark from the array | XA 56 (`GPIO0_C7`, PWM6) | `DBG0` of J8 through 33 Ohm; 3.3 V, can interrupt, PWM capture [S: Radxa's pinout; capture not tried]. `DBG1` ends on its test pad: XA 58 has no way out of the connector, left open |
| USB 2, also flashing | XB 103 (-), 105 (+) | USB-C's data, through USBLC6-2SC6. ID (101) and `VBUSDET` (XJ 97) open [S: pulled up on the module] |
| USB host 0 | XJ 63 (+), 65 (-) | J6, camera, alone on its port |
| USB host 1 | XJ 45 (+), 47 (-) | hub |
| PCIe | XB 110/112 clock, 116/118 receive, 122/124 transmit, 102 `CLKREQ`, 109 `PERST` | Wi-Fi; transmit through 100 nF |
| JTAG to the array | XA 28 MOSI, 100 MISO, 30 CLK, 31 CS0 (SPI0), 21 | `TDI`, `TDO`, `TCK`, `TMS`, `nJTAG_EN` |
| UART to the MCU | XJ 40 (UART3 TX), 89 (RX) | `PA3` and `PA2` through 1 k each (a blank MCU's loader drives `PA2` into a module that is off) |
| Console | XA 55 TX, 51 RX (1.5 Mbaud) | 3-pin header |
| I2C6 | XJ 69 data, 71 clock | clock chip; pull-ups are on the module [S] |
| microSD | XA 57, 61-63, 67, 69, 75 `SD_PWR_ON`; XJ 74 detect | socket |
| Fan (none fitted) | XJ 18 PWM | pad |

- **`GPIO1` is 1.8 V**: XA 25, 27, 29, 34-50, 54, 97, XJ 24 and others. None of our nets goes there but `HPD`, which the module divides [S].
- HDMI, each wire: a 0402 place with 0 Ohm (Radxa's IO board has a second 220 nF there [S]).
- **A Raspberry Pi CM5 or a CM-Q64** has no `XJ`: camera, hub and MCU's UART then have no host. For a bench test only: 0 Ohm
  links, unfitted, from XB 103/105 to the hub's input. Set `VM` to 5 V first (`power.md` 3).

## 3. Blocks

**Wi-Fi**: M.2 E-key socket, 3 mm high (APCI0085-P002A C841649), 2230 card, its nut **28.25 mm from the
socket's pegs**, 1.5 mm high (C2915629). The slot ends 1.75 mm behind the pegs [S: Lotes, section A-A], the card is 30 mm long with the half hole's middle
at its end [S: M.2 specification, figure 39]. The card's underside lies 1.25-1.5 mm up. 10 uF and 100 nF at each end of the socket (pins 2, 4 and 72, 74).

| M.2 pin | Signal | M.2 pin | Signal |
|---|---|---|---|
| 2, 4, 72, 74 | `3V3W` | 41, 43 | receive: XB 116, 118 |
| 1, 7, 18, 33, 39, 45, 51, 57, 63, 69, 75 | ground | 47, 49 | clock: XB 110, 112 |
| 3, 5 | USB +, -: hub port 3 | 52 | `PERST`: XB 109 direct, 10 k **down** |
| 35, 37 | transmit: XB 122, 124 through 100 nF | 53 | `CLKREQ`: XB 102, 10 k up to `3V3W` |
| 54, 56 | `W_DISABLE`: 10 k up each | 50, 55 | open (the 32 kHz link from the clock chip is dropped) |

**3V3W** is the third TPS54620 of `power.md` 3, from the bus; `EN` from XJ 24 (`WIFI_PWR_EN`, 1.8 V; it wants 1.26 V at most [S]) through 1 k, 100 k down.
Antennas: behind the plastic back shell.

**Hub**: CH334R (C4154405), `V5` from `5V`, **12 MHz crystal** (12 pF, C133337, no capacitors: they are inside), reset open. Ports: 1 screen's touch (J4),
2 key board (J7), 3 Bluetooth, 4 spare (J9).

**Clock chip**: PCF8563T/5 (C7440), 0x51, registers as Radxa's HYM8563. Crystal 32.768 kHz, 12.5 pF (C32346), 12 pF from OSCI to ground only. `3V3_HOST`, and a
CR1220 (holder C70381) through 1 k, joined by a BAT54C. The batteries get taken out: without this the camera forgets the time.

**microSD**: TF-01A (C91145) behind a load switch, TPS22919 (C2149796), `ON` = `SD_PWR_ON` with 100 k up (our device tree drives it). **No pull-ups**: the
module changes the lines from 3.3 to 1.8 V. 10 uF at the switch's input. Detect is 1.8 V: straight to XJ 74, 100 k to XA 73. ESD arrays on the six lines.

**5 V for what hangs outside**: a PTC each; warm, they hold a third less: 0.5 A (C269104) for J7, J9 and HDMI, 0.75 A for
J6 (camera 0.3 A), 1.5 A for J4 (screen 0.8 A). 10 uF behind each at the plug (not HDMI). At J8: 22 uF and 100 nF on `5V` and on `2V2`.

## 4. Connectors

| | Part | Pins |
|---|---|---|
| **J1** contact board | S8B-XH-A (C157914), side entry, 6.1 mm high, 3 A a pin | 1, 2 A+; 3-6 GND; 7, 8 B+ |
| **J2** port board | JST GH 10 (C2683602) | 1-3 `VBUS`, 4-6 GND, 7 D-, 8 D+, 9 SCL, 10 SDA (of the HUSB238). 1 A a pin |
| **J3** HDMI to the screen | HDMI-A, SMD, right angle (C720616) | flat ribbon cable with low plugs, 20-30 cm |
| **J4** screen | JST GH 6 (C133065) | 1, 2 `5V`, 3 D-, 4 D+, 5, 6 GND: a cable to the screen's two USB-C sockets, 0.8 A |
| **J6** camera, **J7** key board, **J9** spare | JST GH 4 (C189895) | 1 5V, 2 D-, 3 D+, 4 GND |
| **J8** array | 40-way 0.5 mm FFC, bottom contact, flip lock, 2 mm high (AFC01-S40FCA-00 C262674) | the table in `array-link.md` 2 |
| **J10** button, light | JST GH 5 (C189896) | 1 `BTN`, 2 GND, 3 red (1 k), 4 green (1 k), 5 GND |
| **J11** SWD | 2 x 5, 1.27 mm (C2962219), back side | 1 3V3, 2 SWDIO, 3 GND, 4 SWCLK, 5 GND, 9 GND, 10 NRST |
| **J12** console | three holes, 2.54 mm, unfitted | GND, TX, RX |

**The flat cable** (`array-link.md`): J8 lies on the front, mouth down at the lower edge, its middle at x_user +42 (board x 108), over the array's
connector. Seen on the parts' side **pin 1 is left**. The array's connector is turned by 180 degrees, so the cable makes a U-turn:
contacts on the **same side** (type A, C2857536), and **carrier pin p carries what `array-link.md` lists for array pin 41-p**.
`1` and `FFC type A` stand beside it.

- **T1001**, CND-tek G2406S (C507595, 1500 Vrms, 4.38 mm high at most), PHY side TD towards the module, side MX (with the chokes) towards
  J8. One part instead of four TDK ALT4532M-171: less land, $0.47 instead of $4, the pairs go straight through. Its 2.5 mm pitch fans in to J8.

| Pair | Module P, N | T1001 TD P, N | T1001 MX P, N | J8 P, N |
|---|---|---|---|---|
| `MDI0` | XA 12, 10 | 12, 11 | 13, 14 | 29, 30 |
| `MDI1` | XA 4, 6 | 9, 8 | 16, 17 | 32, 33 |
| `MDI2` | XA 11, 9 | 6, 5 | 19, 20 | 35, 36 |
| `MDI3` | XA 3, 5 | 3, 2 | 22, 23 | 38, 39 |

  P goes in at the winding's end the maker marks `-`, on both sides alike: dot to dot, nothing changes, and no pair crosses on the parts'
  side. Centre taps: MX side 100 nF to ground each; TD side one 100 nF for all four, as Radxa's IO board (the PHY, RTL8211F, is voltage mode).
- **One transformer in the link**, none at the array. **Proves itself on the first board.** No ESD parts: both ends inside one case.
- `TCK`, `TMS`: 47 Ohm and unfitted capacitors at J8; J8 pin 5 `3V3_MCU` through 100 Ohm. `nJTAG_EN`: the array's own 100 k pulls it up; the
  10 k to `3V3_HOST` stays unfitted, for with the module off it would pull the line low.
- **Flashing a blank module**: PC on the USB-C, **a battery in** (a PC gives 5 V, on which the camera does not run), a programmed MCU.

## 5. Unpowered, reset, module out

| Net | State |
|---|---|
| Converter `EN` | 100 k down: off in reset |
| Inputs' `EN` | MCU pins floating in reset: bus live, nothing else |
| UART | PA2 high-impedance until `HOST_ON`; module's TX into an unpowered MCU: cannot be, the MCU is always on |
| JTAG, `nJTAG_EN` | the array's '125 takes them unpowered (`array-board.md` 7) |
| `DBG0`, `DBG1` | inputs of the module; 33 Ohm here and at the array |
| I2C1 of the MCU | TMP102 on 3V3_MCU; flat cable off: still works |
| USB-C in, camera off | the module's D+, D- see the PC's 15 k pull-downs: harmless [E] |
| Screen and module powered from different rails | HDMI: both from this board, up within 0.2 s of each other |
| Module out of its socket | `VM` may run; nothing else is fed by it |

## 6. Board, place, cooling

- **172 x 82 mm, 4 layers, 1.6 mm** (`hardware/case/`): behind the aluminium frame, the module between them with its chip (top 4.57 mm above the carrier) on the frame (pad 0.9 mm).
  The middle of the module 19 mm above the board's middle. Board in KiCad: x 64-236, y 59-141, seen from the frame; case x = 150 - x, case z = 233 - y.
- **Front side** (to the frame): module, all chips; **5 mm high at most**, no part under the module, and over the frame no bare points: it is metal.
- **Back side** (to the screen): between x -55 and 55 no part above 1 mm (the screen's electronics [E]); outside it up to 9.5 mm: J1, J3,
  the bus capacitors (7.7 mm) and the coin cell. The strip beside the right-hand test loops (board x 217-234, y 85-127) is free. GH connectors are 4.25 mm: either side.
- Screws: four through the module's own holes into the frame, six more at the rim, M2.5. **Six heads lie behind the screen's electronics, where 1 mm is
  free**: flat heads, or the case 1 mm deeper; decided with the screen in hand. The frame is ground, joined at the screws.
- **Stack**: JLC04161H-3313 (0.1 mm to the outer planes: narrow pairs): parts; ground; `VM`, `5V`, bus; signals with ground. 90 Ohm USB, 100 Ohm HDMI, Ethernet and PCIe's reference clock, 85 Ohm PCIe data over unbroken ground.

**As routed** (all lines joined; SD lines 71-111 mm, unmatched: SDR50 at most):
- In1 is ground and nothing else. HDMI, PCIe, Ethernet, USB laid by hand, pairs matched; dives have ground vias and ground in In2.
- Supplies are areas: `BUS`, `VM`, `VBUS`, `2V2`, the converters' outputs in In2 and outside; `5V` in In2 below `VM` (x 122-178), joined to the back's 5 V areas.
- `5V` goes from its eFuse south to the lower In2 area by an area in front (x 176-178, y 110-120), beside it by thin tracks under the module.
- **No track through an area that carries amperes**: `agent-loop/board/pieces.py` finds those that are cut or hang on one via; run it after routing.
- The console's lines keep 1.6 mm from both crystals. The sense line of `2V2` starts at C242's via and runs on the back to R241.
- `OFF_U` (MCU to R133) and nothing else runs 14 mm in In2, in two stretches: under the MCU and below R133, cutting the `5V`, `VBUS` and `2V2` areas
  a little; no fast line crosses them.
- Ground pours on both outer layers, 0.45 mm off other copper; SMD pads joined solid, through-hole pads by spokes, module holes and
  J3's shield solid. Plug supplies 0.3 mm (J4 0.5) but at tight pads.
- Class Default: 0.127 mm track and gap, vias 0.45 / 0.25 mm. Net names of the USB minus wires end `_DN` (KiCad pairs P/N).

## 7. Layout rules, most important first

1. Fast pairs: over the ground plane all along, equal within each pair to 0.1 mm (HDMI, PCIe) or 1 mm (Ethernet, USB); a ground via beside every
   layer change; HDMI pairs equal to 5 mm among each other.
2. Each buck: input capacitor, input and ground pins in one tight loop on the parts' side, ground unbroken below; feedback from the output
   capacitor, away from the switch node.
3. `ILM`: 100 k and resistor at the eFuse's pin, under 50 pF.
4. Batteries, bus, `VM`: areas, not tracks: 5 A. Four or more vias a layer change.
5. Converters at the end farthest from the camera and the microphones; molded coils only.
6. **Ceramics with ripple sing**: no more 22 uF than the loops need; symmetric where they can be.
7. The flat cable leaves downwards to the slot in the frame. Its Ethernet pairs: 100 Ohm from XA to T1001 and from T1001 to J8, over unbroken
   ground; the layers cross over at the module, where the pins' order differs.

## 8. Test points

Clips: `BATA`, `BATB`, `VBUS`, `BUS`, `CONVM`, `CONV5`, `VM`, `5V`, `2V2`, `3V3_MCU`, three grounds. Pads: `ENA`, `ENB`, `ENU`, `ENM`, `EN5`, the three `ILM`
at the MCU, `RAIL_FLT`, the three `FLT` and `AUXOFF`, `PWRGD`, `DBG0`, `DBG1`, `3V3_HOST`, `1V8_HOST`, `3V3_WIFI`, `SCL`, `SDA`, UART two, `HOST_ON`, `NRST`.

## 9. Open, and what decides it

- **Module**: `XJ`'s counting (2), stack height, current of its 3.3 V, whether card detect works (a transistor on the module may hold it): a module.
- Contacts of the NP-F550; place of J1: a battery and a mounting plate.
- Screen's plugs and their depth: the screen. Our own module: it copies `XA`, `XB`, `XJ` as listed here.
- Depth of the HDMI plug at the side: 27 mm to the case wall. The flat cable's bend and length, the slot in the frame: the case. Place of the Wi-Fi card's nut: a card.
- Current of an SD card from the module's 3.3 V. Height of the coin holder. Cost: not summed.

## 10. Reviewed

2026-12-26, by a reader who had not seen the reasoning, against Radxa's schematics, drawings and STEP. All 19 findings are worked in; pin numbers and
polarities of section 2 found right but for the counting of `XJ`. The two small boards and the changes since (the flat cable and T1001 among them) have had no second reading.
