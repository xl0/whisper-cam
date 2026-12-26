# Carrier board: what to draw

2026-12-26, second version: the computer module sits on it. **Nothing built or measured, not yet reviewed.** **[S]** sourced,
**[C]** calculated, **[E]** estimated or our choice. Power circuits and values: **`power.md` 3 and 5, to be drawn as written there**;
this file adds the rest. Array side: `array-board.md` 6; keys: `controls-board.md`; every pin of the module: `radxa-cm5-pins.csv`.

## 1. What is on it

| Block | Where |
|---|---|
| Inputs, rails, always-on supply, power MCU | `power.md` 3, 5 |
| Socket for the computer module: Radxa CM5 first, our own RK3588 module later | 2 |
| Wi-Fi: M.2 E-key socket for a 2230 card, with its own 3.3 V | 3 |
| USB: hub with four ports; clock chip with coin cell; microSD | 3 |
| Connectors to everything else | 4 |

Not on it: Ethernet magnetics (4, J5), sound (a USB sound stick on J9), sensors (temperature is on the array), charging.

## 2. The module's socket

Three **DF40C-100DS-0.4V(51)** (C597931), 1.5 mm stack [E: Radxa states none]: `XA` = module's U13-A, pins 1-100; `XB` = U13-B, 101-200;
`XJ` = its J1. Outline 41 x 56 mm, four holes 2.6 mm on 33 x 48. **Placement from Radxa's DXF and STEP, not from this text**: seen from
the chip's centre, `XA`/`XB` at x -13.08 / 20.98, y 8.13, `XJ` at 4.03, 29.68, holes at x -12.5 / 20.5, y -18.3 / 29.6 [S: STEP]; which
of the two is `XA`: see the DXF. **Nothing under the module**: its memory comes to 0.3 mm of the carrier [C].

| Function | Pins (Radxa CM5) | Here |
|---|---|---|
| Supply | XA 77, 79, 81, 83, 85, 87 | `VM` |
| HDMI's 5 V | XB 106 | `5V` |
| Ground | all of them in the table | ground |
| 3.3 V out | XA 84, 86; XJ 92 | `3V3_HOST`: pull-ups, clock chip, SD, `HOST_ON`. 0.3 A at most [E: limit unknown] |
| 1.8 V out | XA 88, 90 | test pad |
| IO reference, **an output** | XA 78 | open |
| Power key | XA 99 (Radxa); XA 92 on a Pi CM5 | drain of the MCU's 2N7002, by a **three-way solder link**, 99 closed |
| Reset; maskrom; recovery | XA 92; XA 93; XJ 26 | pads; a small button to ground; pads |
| HDMI 0 | XB 170/172, 176/178, 182/184, 188/190; 151, 153, 199, 200 | J3; levels and pull-ups are on the module [S] |
| Ethernet | XA 3-12 | J5 |
| USB 2, also flashing | XB 103 (-), 105 (+) | USB-C's data, through USBLC6-2SC6. ID (101) and `VBUSDET` (XJ 97) open [S: pulled up on the module] |
| USB host 0 | XJ 63 (+), 65 (-) | J6, camera, alone on its port |
| USB host 1 | XJ 45 (+), 47 (-) | hub |
| PCIe | XB 110/112 clock, 116/118 receive, 122/124 transmit, 102 `CLKREQ`, 109 `PERST` | Wi-Fi; transmit through 220 nF |
| JTAG to the array | XA 28 MOSI, 100 MISO, 30 CLK, 31 CS0 (SPI0), 21 | `TDI`, `TDO`, `TCK`, `TMS`, `nJTAG_EN` |
| UART to the MCU | XJ 40 (UART3 TX), 89 (RX) | `PA3` through 1 k, `PA2` through 100 Ohm |
| Console | XA 55 TX, 51 RX (1.5 Mbaud) | 3-pin header |
| I2C6 | XJ 69 data, 71 clock | clock chip, 2.2 k up |
| microSD | XA 57, 61-63, 67, 69, 75 `SD_PWR_ON`; XJ 74 detect | socket |
| Fan (none fitted) | XJ 18 PWM | pad |

- **`GPIO1` is 1.8 V**: XA 25, 27, 29, 34-50, 54, 97, XJ 24 and others. None of our nets goes there but `HPD`, which the module divides [S].
- **A Raspberry Pi CM5 or a CM-Q64** has no `XJ`: camera, hub and MCU's UART then have no host. For a bench test only: 0 Ohm
  links, unfitted, from XB 103/105 to the hub's input. Set `VM` to 5 V first (`power.md` 3).

## 3. Blocks

**Wi-Fi**: M.2 E-key socket, 3 mm high (APCI0085-P002A C841649), 2230 card, PCIe x1; its USB pair (3, 5) to the hub for Bluetooth. `W_DISABLE1`,
`W_DISABLE2` 10 k to 3.3 V, `PERST`, `CLKREQ` to the module (10 k up), wake open. **3.3 V, 2 A: a second TPS62A02A** from `5V`: 453 k / 100 k
(3.32 V), 1.0 uH, 10 uF in, 2 x 22 uF out; `EN` from XJ 24 (`WIFI_PWR_EN`, 1.8 V; TPS62A02A turns on at 1.2 V [check]), 100 k down.
Pins of the socket by the M.2 standard, checked against Radxa's IO board schematic. Antennas: behind the plastic back shell.

**Hub**: CH334R (C4154405) by its datasheet, crystal-free or 12 MHz as that says; fed from `5V`. Ports: 1 screen's touch (J4), 2 key board (J7),
3 Bluetooth, 4 spare (J9).

**Clock chip**: PCF8563T/5 (C7440), 32.768 kHz crystal, address 0x51 [S: as HYM8563 on Radxa's board, same registers]; `3V3_HOST` and a CR1220 in
a holder, each through a Schottky diode (BAT54C). The batteries get taken out: without this the camera forgets the time.

**microSD**: TF-01A (C91145), 3.3 V through a P-MOSFET or load switch from `SD_PWR_ON`, 10 k pull-ups as Radxa's IO board.

**5 V for what hangs outside**: a PTC each (0.5 A, C269104) for J6, J7, J9 and HDMI; J4 without.

## 4. Connectors

| | Part | Pins |
|---|---|---|
| **J1** batteries | B4P-VH, 3.96 mm (C160317) | 1 A+, 2 GND, 3 GND, 4 B+. Fuse 7 A at each battery contact |
| **J2** USB-C, case wall | TYPE-C-31-M-12 (C165948) | VBUS, GND; CC to HUSB238; A6+B6 D+, A7+B7 D- to the module; SBU open |
| **J3** HDMI to the screen | HDMI-A, SMD, right angle (C720616) | flat ribbon cable with low plugs, 20-30 cm |
| **J4** screen | JST GH 5 (C189896) | 1, 2 `5V` (0.8 A, 1 A a pin), 3 D-, 4 D+, 5 GND: a cable to the screen's two USB-C sockets. **Ground carries it all in one pin: 0.8 A of 1.0** |
| **J5** Ethernet to the array | JST GH 8 or 9, 1.25 mm | the pairs 1+ 1- 2+ 2- 3+ 3- 4+ 4-: half a flat patch cable, its RJ45 plug in the array's jack |
| **J6** camera, **J7** key board, **J9** spare | JST GH 4 (C189895) | 1 5V, 2 D-, 3 D+, 4 GND |
| **J8** array | 2 x 10 box header (C2977593) | the table in `array-board.md` 6, pin for pin; `TCK`, `TMS` through 47 Ohm; pin 18 `3V3_MCU` through 100 Ohm |
| **J10** button, light | JST GH 5 | 1 `BTN`, 2 GND, 3 red (1 k), 4 green (1 k), 5 GND |
| **J11** SWD | 2 x 5, 1.27 mm (C2962219) | 1 3V3, 2 SWDIO, 3 GND, 4 SWCLK, 5 GND, 9 GND, 10 NRST |
| **J12** console | 1 x 3, 2.54 mm | GND, TX, RX |

- **Ethernet without magnetics here**: both ends sit in one case on one ground, and the array's jack has a transformer [S], whose winding only
  ties the two wires of a pair together. Single-transformer links are common practice [E]. In each wire a 0402 place, 0 Ohm: 100 nF if it
  does not link. **Proves itself on the first board**, or a module's IO board and the test board before it.
- The unmarked 0402 capacitors on `TCK`, `TMS` at J8 stay unfitted. `nJTAG_EN` 10 k up to `3V3_HOST`.

## 5. Unpowered, reset, module out

| Net | State |
|---|---|
| Converter `EN` | 100 k down: off in reset |
| Inputs' `EN` | MCU pins floating in reset: bus live, nothing else |
| UART | PA2 high-impedance until `HOST_ON`; module's TX into an unpowered MCU: cannot be, the MCU is always on |
| JTAG, `nJTAG_EN` | the array's '125 takes them unpowered (`array-board.md` 7) |
| I2C1 of the MCU | TMP102 on 3V3_MCU; ribbon off: still works |
| USB-C in, camera off | the module's D+, D- see the PC's 15 k pull-downs: harmless [E] |
| Screen and module powered from different rails | HDMI: both from this board, up within 0.2 s of each other |
| Module out of its socket | `VM` may run; nothing else is fed by it |

## 6. Board, place, cooling

- **172 x 82 mm, 4 layers, 1.6 mm** (`hardware/case/`): behind the aluminium frame, the module between them with its chip on the frame (pad 0.9 mm).
  The middle of the module 28 mm above the board's middle.
- **Front side** (to the frame): module, all chips; **5 mm high at most**, no part under the module, and over the frame no bare points: it is metal.
- **Back side** (to the screen): between x -55 and 55 no part above 1 mm (the screen's electronics [E]); outside it up to 9 mm: J1, J3, J8 and
  the coin cell. GH connectors are 4.25 mm: either side.
- Screws: four through the module's own holes into the frame, six more at the rim, M2.5. The frame is ground, joined at the screws.
- **Stack**: parts; ground; `VM`, `5V`, bus; signals with ground. 90 Ohm USB, 100 Ohm HDMI, Ethernet, 85 Ohm PCIe over unbroken ground.

## 7. Layout rules, most important first

1. Fast pairs: over the ground plane all along, equal within each pair to 0.1 mm (HDMI, PCIe) or 1 mm (Ethernet, USB); a ground via beside every
   layer change; HDMI pairs equal to 5 mm among each other.
2. Each buck: input capacitor, input and ground pins in one tight loop on the parts' side, ground unbroken below; feedback from the output
   capacitor, away from the switch node.
3. `ILM`: 100 k and resistor at the eFuse's pin, under 50 pF.
4. Batteries, bus, `VM`: areas, not tracks: 5 A. Four or more vias a layer change.
5. Converters at the end farthest from the camera and the microphones; molded coils only.
6. **Ceramics with ripple sing**: no more 22 uF than the loops need; symmetric where they can be.
7. The array's ribbon and Ethernet leave towards the slot in the frame, not across the converters.

## 8. Test points

Clips: `BATA`, `BATB`, `VBUS`, `BUS`, `CONVM`, `CONV5`, `VM`, `5V`, `2V2`, `3V3_MCU`, three grounds. Pads: `ENA`, `ENB`, `ENU`, `ENM`, `EN5`, the three `ILM`
at the MCU, `RAIL_FLT`, the three `FLT` and `AUXOFF`, `PWRGD`, `3V3_HOST`, `1V8_HOST`, `3V3_WIFI`, `SCL`, `SDA`, UART two, `HOST_ON`, `NRST`.

## 9. Open, and what decides it

- **Module**: stack height, which connector is `XA`, current of its 3.3 V, whether it starts by itself: Radxa's files, then a module.
- Contacts of the NP-F550; place of J1: a battery and a mounting plate.
- Screen's plugs and their depth: the screen. Our own module: it copies `XA`, `XB`, `XJ` as listed here.
- Not chosen: J5's part, coin cell holder, SD switch, crystals. Cost: not summed.
