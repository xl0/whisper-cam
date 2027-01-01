# The carrier board

The carrier is the board behind the screen on which the camera's computer sits. The computer is a bought module that plugs into a socket;
the carrier gives it power from batteries or USB-C, a Wi-Fi card, a memory card, and plugs for screen, video camera, keys, and the flat
cable to the [array](array.md). A small controller on it is always on: it handles the power key and the batteries.

**What is on it, and what is plugged where?**

![Plugs on both sides of the carrier, and between them eFuses, converters, controller, computer module, USB hub and Wi-Fi card](../figures/carrier-overview.svg)

**What feeds what?** Every source and both large outputs pass an eFuse. Values and reasons: [power.md](power.md) 3.

![Two batteries and USB-C through eFuses to the bus, three converters, two output eFuses, and the plugs behind them](../figures/carrier-power.svg)

**How do the signals go?** Nearly all of them end at the module; the controller has a few slow lines of its own.

![Buses of the carrier with their wires, speeds and levels](../figures/carrier-signals.svg)

**Where is it on the board?**

![The carrier seen from the side with the parts, its blocks named](../figures/carrier-places.svg)

State: drawn, routed and reviewed in `hardware/carrier/`, **not ordered, not built or measured**. The KiCad files are the truth. Power
circuits and their values are in [power.md](power.md) 3 and 5 and not repeated here. Every pin of the module, beside those of the Raspberry
Pi CM5: `docs/radxa-cm5-pins.csv`. Marks: **[S]** from a source, **[C]** calculated, **[E]** estimated or our choice.

## 1. What is on it

| Block | Where |
|---|---|
| Inputs, rails, always-on supply, power MCU | [power.md](power.md) 3, 5 |
| Socket for the computer module: Radxa CM5 first, our own RK3588 module later | 2 |
| Wi-Fi: M.2 E-key socket for a 2230 card, with its own 3.3 V | 3 |
| USB: hub with four ports; clock chip with coin cell; microSD | 3 |
| Connectors to everything else; the flat cable to the array with the Ethernet transformer; the plug for the camera head | 4 |

**Two small boards belong to it** and are not drawn: at the wall of the case the USB-C socket with its power chip HUSB238 and protection
(**port board**, on J2), and at the batteries their contacts and fuses (**contact board**, on J1). With a battery in each grip the contact
board becomes two.

Not on it: a network jack, sound (a USB sound stick on J9), sensors (the temperature is measured on the array), charging.

## 2. The module's socket

How does the module sit, and which of its pins do what?

- Three connectors **DF40C-100DS-0.4V(51)** (C597931), 1.5 mm stack [E: Radxa states none]. `XA` is the module's U13-A, pins 1 to 100; `XB`
  its U13-B, 101 to 200; `XJ` its J1.
- **Pads, holes and outline are in `docs/radxa-cm5-footprint.csv`**, taken from Radxa's drawings. Origin: the middle of the module's chip,
  seen from the carrier's module side. `XA` at x 20.98, `XB` at -13.08 (y 8.13), `XJ` at 4.03, 29.68; holes 2.6 mm; outline 41 x 56 mm.
- **`XJ` counts mirror-wise**: odd and even rows are exchanged against `XA`, `XB` and KiCad's footprint, so it has a footprint of its own.
  Only one drawing says so. **Before ordering, on a real module: the contact at -4.17, 31.22 must beep to `XA` 84.**
- **Nothing lies under the module**: its memory comes to 0.3 mm of the carrier [C]. The screws need spacers of 1.5 mm below and about 2.6 mm
  above.
- The module starts by itself when `VM` comes [S]; the power key is the fallback. The six contacts of `VM` carry 0.5 A each at the peak,
  where the maker of the connector allows 0.3: all modules of this shape do so.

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
| USB host 0 | XJ 63 (+), 65 (-) | J6, a USB camera, alone on its port |
| MIPI camera, `DPHY0_RX`, 4 lanes | XB 115/117, 121/123, 127/129 clock, 133/135, 139/141 (N/P) | J13 straight, `CAM_D0` to `D3`, `CAM_CK` |
| I2C8, **1.8 V** | XA 35 clock, 36 data; no pull-ups fitted on the module [S] | PCA9306, then J13 at 3.3 V |
| Camera head on | XA 38 (`MIPI_CAM2_RST_L`, 1.8 V), high = on | switch U1101, 100 k down |
| Wi-Fi radio off | XA 24 (`GPIO3_D0`, 3.3 V), low = off | `W_DISABLE1` of the card, through 1 k |
| USB host 1 | XJ 45 (+), 47 (-) | hub |
| PCIe | XB 110/112 clock, 116/118 receive, 122/124 transmit, 102 `CLKREQ`, 109 `PERST` | Wi-Fi; transmit through 100 nF |
| JTAG to the array | XA 28 MOSI, 100 MISO, 30 CLK, 31 CS0 (SPI0), 21 | `TDI`, `TDO`, `TCK`, `TMS`, `nJTAG_EN` |
| UART to the MCU | XJ 40 (UART3 TX), 89 (RX) | `PA3` and `PA2` through 1 k each (a blank MCU's loader drives `PA2` into a module that is off) |
| Console | XA 55 TX, 51 RX (1.5 Mbaud) | 3-pin header |
| I2C6 | XJ 69 data, 71 clock | clock chip; pull-ups are on the module [S] |
| microSD | XA 57, 61-63, 67, 69, 75 `SD_PWR_ON`; XJ 74 detect | socket |
| Fan (none fitted) | XJ 18 PWM | pad |

- **`GPIO1` works at 1.8 V**: XA 25, 27, 29, 34 to 50, 54, 97, XJ 24 and others. Of our nets `HPD` goes there, which the module divides
  [S], and the camera head's I2C8 and switch, which stay at 1.8 V on the module's side.
- HDMI: a place for an 0402 in each wire, with 0 ohm (Radxa's own board has a second 220 nF there [S]).
- **A Raspberry Pi CM5 or a CM-Q64** has no `XJ`; USB camera, hub and the controller's serial line then have no partner. For a bench test
  only: 0 ohm links, not fitted, lead from XB 103/105 to the hub. Set `VM` to 5 V first ([power.md](power.md) 3).

## 3. Blocks

**Wi-Fi**: M.2 E-key socket, 3 mm high (APCI0085-P002A, C841649), for a card of size 2230. Its nut stands **28.25 mm from the socket's
pegs**, 1.5 mm high (C2915629): the slot ends 1.75 mm behind the pegs, and the card is 30 mm long [S]. The card's underside lies 1.25 to 1.5
mm up. 10 uF and 100 nF at each end of the socket. The antennas stand in the grips, for the body is metal.

| M.2 pin | Signal | M.2 pin | Signal |
|---|---|---|---|
| 2, 4, 72, 74 | `3V3W` | 41, 43 | receive: XB 116, 118 |
| 1, 7, 18, 33, 39, 45, 51, 57, 63, 69, 75 | ground | 47, 49 | clock: XB 110, 112 |
| 3, 5 | USB +, -: hub port 3 | 52 | `PERST`: XB 109 direct, 10 k **down** |
| 35, 37 | transmit: XB 122, 124 through 100 nF | 53 | `CLKREQ`: XB 102, 10 k up to `3V3W` |
| 54, 56 | `W_DISABLE`: 10 k up each; 56, the radio, also to XA 24 through 1 k | 50, 55 | open (the 32 kHz link from the clock chip is dropped) |

**3V3W** is the third converter of [power.md](power.md) 3, straight from the bus. The module switches it by XJ 24 (`WIFI_PWR_EN`, 1.8 V; the
converter wants 1.26 V at most [S]) through 1 k, 100 k down. **It also feeds the camera head**, so the card has power whenever the head has. The
software keeps the radio off: XA 24 low before `WIFI_PWR_EN` goes high, and until the person switches the Wi-Fi on. Open drain, or high only
while `3V3W` is on.

**Hub**: CH334R (C4154405), fed from 5 V, **12 MHz crystal** (12 pF, C133337, no capacitors: they are inside). Ports: 1 touch of the screen
(J4), 2 key board (J7), 3 Bluetooth on the Wi-Fi card, 4 spare (J9).

**Clock chip**: PCF8563T/5 (C7440), address 0x51, with the registers of Radxa's own. Crystal 32.768 kHz, 12.5 pF (C32346), 12 pF from OSCI
to ground only. Fed from the module's 3.3 V and from a coin cell CR1220 (holder C70381) through 1 k, joined by a BAT54C. Batteries get taken
out: without the cell the camera forgets the time.

**microSD**: TF-01A (C91145) behind a load switch TPS22919 (C2149796), its `ON` at `SD_PWR_ON` with 100 k up. **No pull-ups**: the module
changes the lines from 3.3 to 1.8 V. 10 uF at the switch's input. The detect line is 1.8 V: straight to XJ 74, 100 k to XA 73. ESD parts on
the six lines.

**5 V for what hangs outside**: a resettable fuse each; warm, they hold a third less. 0.5 A (C269104) for J7, J9 and HDMI, 0.75 A for J6
(USB camera 0.3 A), 1.5 A for J4 (screen 0.8 A). 10 uF behind each at the plug, not at HDMI. At J8: 22 uF and 100 nF on 5 V and on 2.2 V.

**Camera head** (sheet `camera.kicad_sch`): a Raspberry Pi Camera Module 3 (Wide), or another head with that plug, on J13.

- **Supply**: `3V3W` through a load switch TPS22919 (U1101), on by XA 38, off while the module sleeps. It limits a short to about 3 A and
  discharges the head when off [S]. The head takes up to about 0.35 A [E, from users' measurements at 5 V; the maker states nothing]; the
  plug's one contact carries 0.5 A [S]. 10 uF and 100 nF at the plug. Software: `3V3W` is the supply of this switch.
- **I2C**: PCA9306 (U1102) between 1.8 V and 3.3 V, 4.7 k up on both sides. Its `EN` follows the head's supply, so with the head off both
  sides are apart and nothing feeds the head through its lines. Module off: `3V3W` is off too, and nothing on the head's side has power.
- J13 pin 17 switches the head's own regulators on; it follows the supply by 10 k. Pin 18 is open, as on the Pi CM4 IO board.
- Lanes straight to the module, 6.1 to 6.4 mm; no ESD parts: the cable stays inside the case. Radxa's own IO board joins the same
  lanes and the same I2C to a plug of 31 contacts, and shifts that I2C to 3.3 V for its screen [S]. None of it is tried; the driver has to be
  set up for this module.

## 4. Connectors

| | Part | Pins |
|---|---|---|
| **J1** contact board | S8B-XH-A (C157914), side entry, 6.1 mm high, 3 A a pin | 1, 2 A+; 3-6 GND; 7, 8 B+ |
| **J2** port board | JST GH 10 (C2683602) | 1-3 `VBUS`, 4-6 GND, 7 D-, 8 D+, 9 SCL, 10 SDA (of the HUSB238). 1 A a pin |
| **J3** HDMI to the screen | HDMI-A, SMD, right angle (C720616) | flat ribbon cable with low plugs, 20-30 cm |
| **J4** screen | JST GH 6 (C133065) | 1, 2 `5V`, 3 D-, 4 D+, 5, 6 GND: a cable to the screen's two USB-C sockets, 0.8 A |
| **J6** USB camera, **J7** key board, **J9** spare | JST GH 4 (C189895) | 1 5V, 2 D-, 3 D+, 4 GND |
| **J8** array | 40-way 0.5 mm FFC, bottom contact, flip lock, 2 mm high (AFC01-S40FCA-00 C262674) | the table in [array-link.md](array-link.md) 2 |
| **J13** camera head | 22-way 0.5 mm FFC, 1.0 mm high, contacts above and below (Hirose FH34SRJ-22S-0.5SH, C2889325), back side | below |
| **J10** button, light | JST GH 5 (C189896) | 1 `BTN`, 2 GND, 3 red (1 k), 4 green (1 k), 5 GND |
| **J11** SWD | 2 x 5, 1.27 mm (C2962219), back side | 1 3V3, 2 SWDIO, 3 GND, 4 SWCLK, 5 GND, 9 GND, 10 NRST |
| **J12** console | three holes, 2.54 mm, unfitted | GND, TX, RX |

**The flat cable** ([array-link.md](array-link.md)): J8 lies on the front at the lower edge, mouth down, its middle at x +42 as the user
sees it (board x 108), over the array's plug. Seen on the parts' side **pin 1 is left**. The array's plug is turned by 180 degrees and the
cable makes a U-turn, so the cable has its contacts on the **same side** (type A, C2857536), and **pin p of the carrier carries what the
table lists for the array's pin 41 - p**. `1` and `FFC type A` stand beside it on the board.

**The camera head's plug J13** has the pins of the Raspberry Pi 5, CM4 and CM5 IO boards [S: Raspberry Pi's camera page and the KiCad files of
its CM4 IO board; Arducam's table agrees]:

| 1, 4, 7, 10, 13, 16, 19 | 2, 3 | 5, 6 | 8, 9 | 11, 12 | 14, 15 | 17 | 18 | 20 | 21 | 22 |
|---|---|---|---|---|---|---|---|---|---|---|
| GND | lane 0 N, P | lane 1 | clock | lane 2 | lane 3 | head on | open | SCL | SDA | 3.3 V |

- **The cable goes in with its contacts up, away from the board** (`CAMERA HEAD`, `cable: contacts UP` stand beside it). It lies in the U-turn
  so if its contacts are on the **same side** at both ends, as on the Pi's own "Standard - Mini" cable (22 to 15 ways) [S: two sellers and
  the maker's drawing of the twin for screens; **look at the cable before the first use**]. Put in the other way round, 3.3 V meets the
  head's ground: the switch limits it.
- Pin 1 is at the higher x (board x 155.68). Hirose counts the other way: its contact 1 is our 22.
- **Way**: from the head's plug down (12 mm), through the slot below the carrier (10 to 12 mm), up behind the carrier to J13 (70 mm), flat on
  the board: **95 mm at least, 110 mm with slack** [C, head's axis at board x 150, y 121.5, its plug downwards]. No sideways fold. Of the Pi's
  cable of 200 mm, 90 mm are too much: one Z of 45 mm, three layers, 0.4 mm, behind the carrier. 150 mm, or 110 to 130 made to order, is better.
- The head sits with its plug downwards; if that is upside down, the sensor turns the picture.

**T1001**, the network transformer: CND-tek G2406S (C507595, 1500 V, 4.38 mm high at most), its side TD towards the module, its side MX
(with the chokes) towards J8.

| Pair | Module P, N | T1001 TD P, N | T1001 MX P, N | J8 P, N |
|---|---|---|---|---|
| `MDI0` | XA 12, 10 | 12, 11 | 13, 14 | 29, 30 |
| `MDI1` | XA 4, 6 | 9, 8 | 16, 17 | 32, 33 |
| `MDI2` | XA 11, 9 | 6, 5 | 19, 20 | 35, 36 |
| `MDI3` | XA 3, 5 | 3, 2 | 22, 23 | 38, 39 |

P goes in at the end of the winding that the maker marks `-`, on both sides alike: dot to dot, nothing changes, and no pair crosses on the
parts' side. Taps: on the side MX 100 nF to ground each; on the side TD one 100 nF for all four, for the module's network chip drives with
voltage. The other end of the link has its own transformer on the microphone board. No ESD parts: both ends lie inside one case. The first
board has to prove the link.

- `TCK`, `TMS`: 47 ohm, and places for capacitors, at J8. J8 pin 5, `3V3_MCU`, through 100 ohm. `nJTAG_EN` is pulled up by the array's own
  100 k; the 10 k to `3V3_HOST` stays unfitted, for with the module off it would pull the line low.
- **To load a blank module**: a PC on the USB-C, **a battery in** (a PC gives 5 V, on which the camera does not run), and a programmed
  controller.

## 5. Unpowered, reset, module out

What does each line do while one side sleeps?

| Net | State |
|---|---|
| Converter `EN` | 100 k down: off in reset |
| Inputs' `EN` | MCU pins floating in reset: bus live, nothing else |
| UART | PA2 high-impedance until `HOST_ON`; module's TX into an unpowered MCU: cannot be, the MCU is always on |
| JTAG, `nJTAG_EN` | the array's '125 takes them unpowered ([array.md](array.md) 7) |
| `DBG0`, `DBG1` | inputs of the module; 33 Ohm here and at the array |
| I2C1 of the MCU | TMP102 on 3V3_MCU; flat cable off: still works |
| USB-C in, camera off | the module's D+, D- see the PC's 15 k pull-downs: harmless [E] |
| Screen and module powered from different rails | HDMI: both from this board, up within 0.2 s of each other |
| Module out of its socket | `VM` may run; nothing else is fed by it |

## 6. Board, place, cooling

How is it built, and what may stand where?

- **172 x 82 mm, 4 layers, 1.6 mm.** In KiCad x 64 to 236, y 59 to 141, seen from the front of the camera. The module lies on the front
  side, its chip towards the aluminium, a pad between. The middle of the module is 19 mm above the board's middle. The chip's top is 4.57 mm
  above the carrier.
- **Front side** (towards the array): module and all chips but the microSD card's switch; **5 mm high at most**; no part under the module; no bare points, for the wall
  before it is metal.
- **Back side** (towards the screen): between x -55 and 55 from the middle no part above 1 mm, for the screen's electronics [E]; outside it
  up to 9.5 mm: J1, J3, the bus capacitors (7.7 mm) and the coin cell. Also there: the microSD holder J902 with its switch U901 and ESD parts, the service
  plugs J11 and J12, the button SW701 and the test pads. Behind the module: J13
  (1.0 mm) and the camera head's I2C parts, all 1 mm or less; its cable runs down over the back at board x 144 to 157: no parts there. Free: the strip at board x 217 to 234, y 85 to 127. GH plugs are 4.25
  mm high and may go on either side.
- **Screws** M2.5: four through the module's own holes, six more at the rim. **Six heads lie behind the screen's electronics, where 1 mm is
  free**: flat heads. The metal is ground, joined at the screws.
- **Stack** JLC04161H-3313, 0.1 mm to the outer planes: parts; ground; `VM`, 5 V, bus; signals with ground. 90 ohm for USB, 100 for HDMI,
  the camera head, Ethernet and PCIe's clock, 85 for PCIe data, over unbroken ground.

These measures come from the first shape of the case; the milled body takes the board as it is (`hardware/case/body.py`).

**As routed**, to be kept by later changes:

- In1 is ground and nothing else. HDMI, PCIe, the camera head, Ethernet and USB were laid by hand, pairs matched, with ground vias at each change of layer.
- Supplies are areas: bus, `VM`, `VBUS`, 2.2 V and the converters' outputs in In2 and outside; 5 V in In2 below `VM` (x 122 to 178), joined
  to the areas on the back. 5 V goes from its eFuse south by an area in front (x 176 to 178, y 110 to 120).
- **No track runs through an area that carries amperes**: `agent-loop/board/pieces.py` finds those that are cut or hang on one via. Run it
  after routing.
- The console's lines keep 1.6 mm from both crystals. The sense line of 2.2 V starts at C242's via and runs on the back to R241. `OFF_U`
  runs 14 mm in In2 and cuts three supply areas a little; no fast line crosses there. `CAM_SCL18` runs 9 mm in In2, in ground, at XA.
- Poured ground on both outer layers, 0.45 mm off other copper; SMD pads joined solid. Supplies at plugs 0.3 mm wide (J4 0.5) but at tight
  pads.
- Default class: 0.127 mm track and gap, vias 0.45 / 0.25 mm. Nets of the USB minus wires end in `_DN`, because KiCad pairs P and N.
- Known and accepted: `VBUS` loses 97 mV and 2.2 V 39 mV (limits 100 and 40); the lines of the SD card are 71 to 111 mm long and not matched
  (SDR50 at most); U202 and U204 have few vias; the lines that sense the batteries are long.

## 7. Layout rules, most important first

1. Fast pairs run over the ground plane all along, equal within a pair to 0.1 mm (HDMI, PCIe) or 1 mm (Ethernet, USB); a ground via beside
   every change of layer; HDMI pairs equal to 5 mm among each other.
2. Each converter: input capacitor, input and ground pins in one tight loop on the parts' side, ground unbroken below; feedback from the
   output capacitor, away from the switching node.
3. `ILM` of the eFuses: 100 k and resistor at the pin, under 50 pF.
4. Batteries, bus and `VM` carry 5 A: areas, not tracks; four or more vias at a change of layer.
5. Converters stand at the end farthest from video camera and microphones; molded coils only.
6. **Ceramics with ripple sing**: no more 22 uF than the loops need; symmetric where they can be.
7. The flat cable leaves downwards. Its Ethernet pairs: 100 ohm from XA to T1001 and on to J8, over unbroken ground; layers cross over at
   the module, where the order of the pins differs.

## 8. Test points

- Clips: `BATA`, `BATB`, `VBUS`, `BUS`, `CONVM`, `CONV5`, `VM`, `5V`, `2V2`, `3V3_MCU`, three grounds.
- Pads: `ENA`, `ENB`, `ENU`, `ENM`, `EN5`, the three `ILM` at the controller, `RAIL_FLT`, the three `FLT` and `AUXOFF`, `PWRGD`, `DBG0`,
  `DBG1`, `CAM_3V3`, `3V3_HOST`, `1V8_HOST`, `3V3_WIFI`, `SCL`, `SDA`, two of the serial line, `HOST_ON`, `NRST`.

## 9. Open, and what decides it

- **Before ordering**: the beep test of `XJ` (section 2), an order list, the measures against the milled body.
- **The module**: height of the stack, how much its 3.3 V gives, whether card detect works (a transistor on the module may hold it).
- **Batteries**: their contacts, and where J1 goes now that there is one in each grip.
- **Screen**: its plugs and their depth. The HDMI plug has 27 mm to the wall in the first case.
- **Camera head**: which one, its current, the cable's contacts and length, a driver for this module.
- The flat cable's bend and length; the place of the Wi-Fi card's nut: a card.
- Current of an SD card from the module's 3.3 V; height of the coin holder; the cost, which has not been summed.
- Our own module copies `XA`, `XB` and `XJ` as listed here.

## Checks

After every change, in `hardware/carrier/`: `kc export netlist -o OUT && python3 ../lib-tools/check_carrier.py OUT/carrier.net` (pins,
voltages, thresholds, order numbers), and `check_carrier_place.py` on the board (the module's pads, heights, distances, screws; its head
says how).
