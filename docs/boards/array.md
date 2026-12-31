# The array board

The array is the board that listens. It carries up to 208 microphones on a disc of 145 mm, and on a tab below the disc an FPGA that reads
them all, a gigabit network chip, and quiet supplies. All parts are on the back; sound comes from the bare front through a small hole under
each microphone. In the camera it hangs on the carrier by one flat cable. In a second build it runs alone at a PC, with a USB-C port and a
network jack.

**What is on it, and what is plugged where?**

![Microphones, FPGA, network chip, and the plugs of the array with what they lead to](../figures/array-overview.svg)

**What feeds what?** In the camera the carrier, over the flat cable. At a PC the USB port, by way of a converter that rests in the camera (section 11a).

![USB port through an eFuse, two supplies from the carrier, two switches, a converter and the regulators](../figures/array-power.svg)

**How do the signals go?** 104 microphone lines come in, one network link goes out.

![Buses of the array with their wires, speeds and levels](../figures/array-signals.svg)

**Where is it on the board?** The disc belongs to the microphones and their clock buffers, the tab to everything else.

![The array seen from the side with the parts, its blocks named](../figures/array-places.svg)

State: drawn and routed in `hardware/array/`, not ordered, **not built or measured**. The KiCad files are the truth; this document gives the
reasons and the values that other things rest on. How to order it and switch it on: [ORDER.md](../../hardware/array/ORDER.md). Why the array
is as it is: [ARCHITECTURE.md](../ARCHITECTURE.md) 4 and 5.

Marks: **[S]** from a source, **[C]** calculated, **[E]** estimated or our choice; [lat], [rtl] and so on name the data sheet, listed at the
end.

**Tables that belong to this board**, in `docs/`:

| File | What | Made by |
|---|---|---|
| `array-208.csv` | place of each microphone, smallest build that has it, data line, clock net, SELECT | places by `agent-loop/array/`, lines by `gateware/scripts/wiring.py` |
| `array-208-balls.csv` | ball of the FPGA for each line and clock | the routing; read by `wiring.py` |
| `array-208-wiring.csv` | for each line its buffer, output, balls and estimated track | `wiring.py`; do not edit |
| `array-208-placement.csv` | where the parts between the microphones stand | `agent-loop/array/place.py`; the layout may differ |

## 1. Board

What shape is it, and what does the factory have to keep?

- **Outline**: a disc of 72.5 mm radius about the centre of the array, and a tab below it, x from -60 to 60, down to y = -112 (seen from the
  front). Together **145 x 184.5 mm**. The tab holds FPGA, network chip, supplies and plugs. Below the zone of the flat cable follow
  transformer (11 mm), its pairs (3 mm) and the jack (16 mm), one under the other.
- **Two builds of one design**, as variants in KiCad: as drawn the board runs alone at a PC; the variant `camera` leaves out jack, USB-C and
  all that serves them (section 11a). Its highest part is then the transformer, 5 mm at most.
- **4 layers, 1.0 mm, gold finish (ENIG)**. Assumed stack: JLC04101H-3313. No washing, no ultrasonic cleaning, at most 3 reflows: the
  microphones do not stand it. 3 fiducials on the back.
- **Layers**, from the back: parts, signals, and the network bundle (RGMII) without vias; In1, unbroken ground; In2, ground under the disc
  and 3.3 V under the tab, with islands for the other supplies; front, signals. Ground is poured on both outer layers. The supplies of the
  flat cable cross the tab as areas in In2. The microphones' 1.8 V runs as tracks: the farthest lose 59 mV at 0.29 A [C], and have 1.65 V as
  their limit [S].
- **Holes**: 0.8 mm, not plated, under each of the 208 places, fitted or not; 16 mm in the middle for the camera.
- **Screw holes**, 3.2 mm, not plated, for M2: inner (37.5, 19.25), (-36.25, 24.5), (-35.75, -31.75), (17, -44.75); rim, at radius 67,
  (29.3, 60.3), (-53.4, 40.5), (-50.6, -44), (60.4, -28.9); tab (±55, -95). No part within 3.3 mm, no track or via within 2.75 mm (washers
  of 5 mm at most), and no soft washers: the stack of plate, mesh, gasket and board is clamped hard.
- **Factory limits used** [S][jlc]: via 0.45 mm pad, 0.25 mm drill; track 0.127, gap 0.11 under the FPGA; its pads 0.4 mm, vias beside them
  and not in them.
- **At the limit**: the ground ring round each port is opened to 1.2 mm inside, so exactly 0.2 mm is left to the hole of 0.8 mm, the
  factory's least. The small board tries it first.

## 2. Microphones, clocks, their supply

How is each microphone connected, and what must a build of fewer leave out?

**Each place** has an SPH0655LM4H-1: pin 1 DATA, 2 SELECT, 3 ground ring, 4 CLOCK, 5 VDD. Land: ring 1.2 mm inside, 1.625 outside, round the
port; four pads of 0.725 x 0.522 mm, their centres counted from the port and seen from the parts' side at x = ±0.8375, y = 1.252 (pins 2
and 4) and 2.074 (pins 1 and 5); 1 and 2 on the left.

- VDD: the supply of its group, and **100 nF C0G in 1206** with a pad within 1.85 mm of pin 5. C0G of this value is not stocked smaller. No
  class 2 ceramic within 10 mm.
- SELECT: to VDD where the table says 1, to ground where it says 0. The microphone with 1 speaks after the rising edge.
- CLOCK: net `MCLK<clock>`; DATA: net `PDM<line>`.

**Groups of four** share one of the 52 clock nets. Each net has an 0402 part at the output of its buffer (R1 to R52), **47 nH fitted**: a coil, Sunlord
SDCL1005C47NJTDF (C27151, 5 %), of low Q on purpose, because a wire-wound one rings. With 0 ohm the simulation shows that double clock edges are possible at
the microphones ([clock lines](../simulations/clock_lines)). 0 ohm is the thing to try if the measured edges are clean. The slowest edges
are up to 4.8 ns in the worst corner [C]; the data sheet's test condition is 3 ns. A 0 ohm
link feeds the four VDD pins. To take a group out of service, lift both.

**Buffers**: 13 x LMK1C1104PWR. Pins: 1 CLKIN, 2 enable, 3 Y0, 4 GND, 5 Y2, 6 VDD, 7 Y3, 8 Y1. Output n of buffer b drives clock net 4b + n.
Enable to VDD, 100 nF C0G at VDD, no ferrite.

**Numbering**: line = 8 x buffer + 2 x output + 0 or 1, so clock net = line // 2.

**From the FPGA**: each buffer's input has its own ball, through 33 ohm at the FPGA, LVCMOS18 with fast edges. **Data lines** run straight
from two microphones to a ball. A resistor at the FPGA would stand at the receiving end; should the small board show ringing, it belongs at
the microphones. The microphone that stops is off the line 5 to 16 ns after the edge, the next drives from 18 to 35 ns [S]; load 84 of 110
pF at most [C].

**1.8 V**: two TPS7A2018 on the tab, fed from 2.2 V, enable tied to input, 1 uF in and out. `1V8_A` serves buffers 0 to 5 (96 microphones;
66 in the build of 128) and through a ferrite `1V8_LOG`, the FPGA's banks 0, 1, 6 and 7. `1V8_B` serves buffers 6 to 12 (112; 62). With 208
microphones `1V8_B` carries up to **0.28 of its 0.3 A** [C]: measure it.

**A build of 128** fits the rows with `fit` up to 128. It leaves out 80 microphones with their capacitors, and on clock nets **27, 33, 35,
38, 41 and 42** also resistor and link. All 13 buffers stay. Lines without microphones are held by the FPGA's own pull-down, and the
gateware does not read them.

## 3. FPGA: LFE5U-25F-7BG256I

Which ball has which duty? The chip stands at (0, -84) on the back, turned 45 degrees, corner A1 towards the disc, the side of the network
towards the network chip. The router chose the balls of the data lines together with the tracks (`array-208-balls.csv`).

| Supply | Balls | Voltage | At the balls [S][lat] |
|---|---|---|---|
| VCC | G6 G7 G9 L8 L9 L10 | 1V1 | 3 x 10 uF + 5 x 100 nF; regulator senses behind R777 |
| VCCAUX (PLLs too: no separate pin) | G11 L7 | 2V5 via 120 ohm bead | 10 uF + 100 nF each |
| VCCIO0, 1 | F6 F7, F10 F11 | 1V8_LOG | per bank 10 uF + 100 nF per ball |
| VCCIO6, 7 | J6 J7, H6 H7 | 1V8_LOG | the same |
| VCCIO2 | H11 J11 | 2V5 | the same |
| VCCIO3 | K11 L11 | 3V3 | the same |
| VCCIO8 | L6 | 3V3 | 1 uF + 100 nF |

No class 2 part along the FPGA's upper edge (y = -75; the nearest ports are at -65). On the other sides they stand some 5 mm from the balls,
100 nF nearest.

Ground: A1 A16 D2 D15 F8 F9 G8 G10 H1 H8 H9 H10 H16 J8 J9 J10 K6 K7 K8 K9 K10 N2 N15 T1 T5 T12 T16. Balls not used stay open. Order of the
supplies: [power.md](power.md) 2.

**Configuration**: the FPGA loads itself from a flash chip (master SPI, one data line, CFG[2:0] = 010) [S][lat].

| Signal, ball | Circuit (pulls to 3V3) |
|---|---|
| CFG2 R10, CFG1 P10, CFG0 N10 | 0 ohm to GND; 4.7 k up; 0 ohm to GND |
| PROGRAMN R9; INITN T9; DONE P9 | 4.7 k up each; test point each |
| CCLK/MCLK N9 | 1 k up; 33 ohm at the ball to flash CLK (6) |
| CSSPIN N8; SN R8 | 4.7 k up, to flash /CS (1); 4.7 k up |
| D0/MOSI T8; D1/MISO T7 | 10 k up; flash DI (5), DO (2) |
| IO2, IO3 | flash /WP (3), /HOLD (7), 4.7 k up each; not to the FPGA |
| TCK T10 | 4.7 k **down** |
| TDI R11; TMS T11; TDO M10 | 4.7 k up each |

- **Flash**: W25Q128JVSIQ, SOIC-8 of 208 mil; pin 8 on 3.3 V, 4 to ground, 100 nF + 1 uF. A bitstream is at most 5.4 Mbit.
- **24 MHz**: oscillator TAITIEN OXETGLJANF for 3.3 V (1 enable, 2 ground, 3 output, 4 supply); supply through a ferrite with 100 nF + 1 uF;
  output through 33 ohm to **P11**.
- **Light**: **R16** through 1 k to a red LED; on while the stream runs. What its blinking means:
  [gateware/README.md](../../gateware/README.md).
- **Other balls**: `clk125` L16; `UART_TX` R12, `UART_RX` T13 (to the USB chip); `CAR_ON` M16, high while the carrier feeds; `DBG0` N16,
  `DBG1` R6. `CAR_ON` needs `PULLMODE=NONE`, `UART_RX` a pull-up. `DBG0` and `DBG1` may be driven only while `CAR_ON` is high, or they feed
  a dead carrier.
- Clocks of buffers 0 to 12: B13 A8 B10 B14 B6 B4 D1 C4 F3 L3 J1 P2 D3. Balls of the lines: `array-208-wiring.csv`.

## 4. Programming, in the closed camera too

How does a new design get into the flash, and can that go wrong for good? The computer writes the flash over JTAG through the flat cable
(carrier: SPI0 of the module, [carrier.md](carrier.md) 2) with the program openFPGALoader. JTAG works whatever the flash holds, **so a bad
file cannot lock the board** and no emergency image is needed. It takes minutes [E]. Not tried yet.

**Who drives the lines, the computer or a PC?** Whichever is there. Each reaches the FPGA through a chip that stays open while its side is off.

![The computer through a buffer with enable, the USB chip through a switch, both at the same JTAG pins of the FPGA](../figures/jtag.svg)

Between connector and FPGA stands a **74LVC125APW by Nexperia**, on 3.3 V. Its pins are open while it has no supply (`Ioff`), so a computer
that runs beside a board without power feeds nothing into it. TI's part of the same name does not promise that: do not substitute it.

| Gate, in to out | Signal |
|---|---|
| 2 to 3 | TCK from J1 to T10; 100 k down at J1's side |
| 5 to 6 | TMS to T11; 100 k up to `3V3_MCU` |
| 9 to 8 | TDI to R11; 100 k up to `3V3_MCU` |
| 12 to 11 | TDO from M10, then 330 ohm, to J1 |

All four enables (1, 4, 10, 13) hang on `JTAG_OE`, 100 k up to 3.3 V. Q771 (2N7002, its gate at the cable's 5 V) joins it to `nJTAG_EN`: a
carrier without power cannot switch the buffer on. **The computer must drive `nJTAG_EN` high from its start**, and low only to program, for
a pin that Linux has not claimed may be low.

At a PC the USB chip does it: `openFPGALoader -c ch347f_jtag`. For another adapter there are pads of 1 mm (TP34 to TP37) on the FPGA's side
of the buffer: use them with `nJTAG_EN` high or the cable out.

## 5. Ethernet

How does the network leave the board? Chip RTL8211FD-CG, transformer T1 (G2406S), then the flat cable's plug J1 and the jack J2 on the same
pairs. **Only one of the two is ever plugged.** The carrier has a transformer of its own, so there is one at each end, as usual.

- Side of the chip: the transformer's four taps together, 100 nF to ground. Side of the cable: 75 ohm from each tap to one 1 nF 2 kV to the
  shield, which has 1 nF 2 kV and 1 M to ground.
- Jack HC-RJ45-5JA-1-2: green light, gigabit link; yellow, only 100 Mbit, and then nothing is streamed.
- `MDI` (chip to T1) runs on the parts' side over ground without a via, 29 to 39 mm. `LINE` runs from T1 to J1's pads, 22 to 24 mm, and by
  vias at T1 on the sound side to the jack, 23 to 26 mm. The way not in use is a stub of about 25 mm: 1.6 pF, -26 dB at 100 MHz [C].
- Impedance, solved on the assumed stack: 99 ohm in the middle of the range; 111 at J1's pads; some 115 for 2 to 4 mm where a pair parts for
  its pins. The sides of a pair are within 2 mm, of `LINE1` within 3.
- The cable's side has no distance for isolation (ground is 0.2 mm away): for use indoors, without a surge test.

| Pins | Connection |
|---|---|
| 1,2 / 4,5 / 6,7 / 9,10 MDI0-3 +,- | T1 12,11 / 9,8 / 6,5 / 3,2; its pin 25 - n leads on: J1 pin n, J2 1,2 / 3,6 / 4,5 / 7,8 |
| 20 TXC; 18,17,16,15 TXD0-3; 19 TXCTL | E15; D16 C15 C16 B16; E16 |
| 27 RXC; 25,24,23,22 RXD0-3; 26 RXCTL | K16; G15 G16 F15 F16; H15 (22 ohm footprint in RXC, at PHY) |
| 12 PHYRSTB | D14, **4.7 k down** |
| 13 MDC; 14 MDIO | **C14; B15** (bank 2). MDC 4.7 k down; MDIO **1.5 k up to 2V5** [S]; test points |
| 31 INTB; 32-34 LEDs | open; straps below |
| 35 CLKOUT 125 MHz | 22 ohm - L16 |
| 36,37 XTAL | 25 MHz crystal (ESR <= 50 ohm, +-50 ppm), 18 pF C0G each to GND [C] |
| 39 RSET | 2.49 k 1 % to GND (**[E] reference designs; not in our datasheet**) |
| 29; 11, 40 | DVDD33: 3V3; AVDD33: 3V3 via ferrite; 100 nF each, 4.7 uF |
| 28 DVDD_RG | 2V5, 100 nF + 1 uF |
| 30 LDO_OUT; 3, 8, 38; 21 | 1V0 net: LDO_OUT to AVDD10 and DVDD10 only; 100 nF each, 1 uF at 30 |

**Straps**, read by the chip at reset: `CFG_EXT` (32) and `CFG_LDO0` (33) 4.7 k to 3.3 V, `CFG_LDO1` (34) 4.7 k down: the I/O supply of 2.5
V comes from outside. `TXDLY` (24) 4.7 k to 2.5 V. The other five have no resistor: `RXDLY` (25) and `PHYAD0` (22) up, `PLLOFF` (23),
`PHYAD1` (27) and `PHYAD2` (26) down are what the chip itself pulls to, and the FPGA pulls the same way. The maker asks for resistors on
all: **check on the first board that `RXDLY` is on.** If not, the gateware can drive these pins as it ends the reset.

**Timing**: for receiving, delay cells in the FPGA (`RX_DELAY`); for sending, the chip's own. Management at 1.5 MHz, address 1. No series
resistors towards the chip; the tracks of each direction are equal within 2 mm [E].

## 6. Connector, temperature, currents

What comes over the flat cable, and is it enough? **J1**: 40 ways, 0.5 mm, contacts below, flip lock, 2 mm high (AFC01-S40FCA-00). Pins:
[array-link.md](array-link.md) 2. It lies at KiCad (192, 167), angle 0, **its mouth down, away from the microphones, pin 1 on the left** (x
182.25) seen from the parts' side. For 12 mm before the mouth (x 181 to 203, y 170 to 182) nothing is higher than 0.6 mm. `DBG0`, `DBG1`
leave through 33 ohm (R780, R781).

The cable's supplies are nets of their own, `5V_CAR` and `2V2_CAR`, up to the switches or links of 11a, each with 10 uF X5R at J1 (C555,
C556).

| Rail at J1 | Typ / peak | Per way, peak | Drop to the regulators' inputs at the peak [C] |
|---|---|---|---|
| 2V2: core + mic LDOs | 128: 0.54 / 0.74 A; 208: 0.70 / 0.92 A [C from power.md] | 0.23 A | 48 mV or less |
| 5V: 3.3 V LDO incl. 2.5 V; R915 5 mA | 0.29 / 0.47 A [C] | 0.12 A | 29 mV |

- Calculated on the copper from J1 to switch or link: 2.2 V loses 40 mV at 0.92 A, 5 V 21 mV at 0.47 A, and on to the regulators 3 to 8 mV
  more. All ways to feed the board, there and back, are in `hardware/array/array.power.toml` and hold.
- From the carrier's converter to the microphones' regulators some 200 mV are lost at 0.92 A, and these need 2.0 V at their input. Therefore
  the carrier makes **2.32 V** ([power.md](power.md) 3).
- The 3.3 V regulator burns 0.5 W typically, 0.8 at the peak: 74 K at 93 K/W [C]. It needs copper and vias at its pad.

**The data lines cross both supply areas**, and their return current has to pass from one to the next. Four capacitors of **1 nF C0G** to
ground stand along each area for this (C560 to C563 on 5 V, C564 to C567 on 2.2 V). Estimated, not simulated.

**Temperature**: a TMP102 at the right edge, KiCad (206, 154), runs from the carrier's always-on 3.3 V and is read by the carrier's
controller at address 0x48. Pins: 1 SCL, 2 ground, 3 alert (open), 4 address (ground), 5 supply `3V3_MCU`, 6 SDA; 100 nF C0G. Its inputs
stand 4 V without supply.

## 7. Every net off a chip: power-up, reset, blank FPGA, carrier off

What happens on each connection while one side has no power or no program? The table goes through all of them.

| Driver to receiver | Held by | Result |
|---|---|---|
| FPGA clock to buffer | FPGA tri-state while blank; buffer's 300 k down [S] | low |
| Buffer to mic CLOCK | follows CLKIN | low: mics asleep, DATA high-Z |
| Mic DATA to banks 0, 1, 6, 7 | mics and banks on 1.8 V from one 2V2 rail | floats until clocks run. Banks 6, 7 clamp [S][lat]: both LDOs must rise together (EN to IN) |
| FPGA to PHY TX | PHY in reset | harmless |
| PHY RXC, RXD, RXCTL to bank 2 | DVDD_RG and VCCIO2 one rail | no back-feed |
| PHY CLKOUT to L16 | both 3V3 | level not given; a 3.3 V bank reads either |
| MDIO, PHY and B15 | 1.5 k to 2V5, the pad's and bank 2's rail | idle high; FPGA's weak pull-down loses; off with its rail |
| MDC, C14 to PHY | 4.7 k down | low while blank; 1.5 MHz bursts when the gateware polls, then low |
| `phy_rst_n` | 4.7 k down beats the blank FPGA | PHY held until the gateware releases it |
| Oscillator to P11 | same 3V3 (ferrite) | no back-feed |
| Flash DO, CSSPIN, DONE, INITN | 3V3 pull-ups | flash deselected in reset |
| '125 to JTAG pins | OE up to its own VCC | high-Z at power-up and down [S][lvc] |
| Host to J1 JTAG, array off | '125 `Ioff` | no path into 3V3; `nJTAG_EN` sees 100 k to a dead rail |
| USB in, carrier off or cable out | U38, U39 block; Q771 off; pull-ups at `3V3_MCU` | nothing on the cable but `DBG0`, `DBG1`, if the gateware drives them |
| Carrier on, USB out | U31, U38, U39 block; U34 open (Q801) | nothing on the port |
| Carrier on, USB in | carrier first; own converter off (Q902) | no rail joined to another; the FPGA starts anew when the carrier comes or goes |
| `nJTAG_EN`, host booting | 100 k up through Q771 | may be held low by the translator: '125 on, harmless to the FPGA |
| TMP102 | MCU's rail and bus | independent of array power |
| Powered host on the cable, array off | both transformers | no DC path into the PHY |
| Flat cable (J1) plugged live | nothing | **do not**: no hot-plug protection on JTAG or rails |

## 8. Test points

Pads of 1 mm with ground near: all nine supplies and `5V_SW` (TP18); `TCK`, `TMS`, `TDI`, `TDO`; `DBG0`, `DBG1`. Everything else is probed
at the pad of a resistor:

| Signal | At | Signal | At |
|---|---|---|---|
| DONE, INITN, PROGRAMN | R757, R756, R755 | MDC, MDIO | R741, R744 |
| 24 MHz, 125 MHz | R768, R725 | PHYRSTB | R740 |
| clocks to the buffers | R601 to R613 | current of 3.3 V, 1.1 V | links R776, R777 |

Data lines: at a via, or through the gateware at a `DBG` pad.

## 9. Layout rules, most important first

1. Land, port and ring of each microphone exactly as given; nothing on the front; no copper, mask or via into a port.
2. Ground unbroken under microphones, clocks, data and RGMII; a ground via beside each signal via.
3. Each microphone's capacitor at its pin; class 2 ceramics 10 mm or more from every port.
4. Regulators, FPGA, network chip and plugs on the tab. What switches (own converter, USB chip), with its ceramics, 25 mm or more from every
   port.
5. Buffers in the middle of their patch, the series resistor at the output; clock tracks of 50 to 60 ohm, not beside data for more than 20
   mm at less than 0.3 mm [E]. No matching of lengths at the microphones.
6. RGMII and MDI short, MDI over unbroken ground.
7. 3.5 mm round the centres of the screw holes, and the land of the gasket, free of parts.

## 10. Parts

Prices and stock at LCSC on 2026-12-24, for one piece. The order list comes from KiCad, see ORDER.md.

| Part (qty) | LCSC, $, stock | Alternative |
|---|---|---|
| SPH0655LM4H-1-8 (208; 128) | C22376158, 0.76 (0.55 at 30), 1843 | SPH0641LU4H-1 C2879853, 2.19, 2133 |
| 100 nF C0G 1206 1206N104J500CT (208+13+1) | C170182, 0.16 (0.11 at 150), 75000 | C97946 (Murata), 0.21, 65000 |
| LMK1C1104PWR (13) | C1855734, 1.43 (1.04 at 30), 9246 | LMK1C1104DQFR C3613454, other land |
| LFE5U-25F-7BG256I | C1550762, 24.27, 738 | -6BG256I C5272996, 39.8, **7** |
| W25Q128JVSIQ | C97521, 2.10, assembly 74000, shop 0 | W25Q32JVSSIQ C179173, 1.51, 610 |
| RTL8211FD-CG | C2687133, 2.33, 10677 | RTL8211FDI-CG C692886, 4.03, 5133 |
| 25 MHz X322525MOB4SI | C9006, 0.09, 77000 | C7473036, 0.07, 1520 |
| 24 MHz OXETGLJANF-24MHZ | C295524, 0.63, 2296 | C390803, 0.40, 4460 |
| TPS7A2018PDBVR (2) | C963430, 0.25, 29390 | TPS7A2018PDQNR C36996449, other land |
| TLV75801PDRVR | C2876308, 0.30, 290 | TLV75801PDBVR C2877852, other land |
| TLV75725PDBVR | C2872563, 0.23 | C507271 |
| LD39100PU33RY | C155574, 1.08, 751 | none looked for in this land |
| 74LVC125APW,118 | C6059, 0.15, 100000 | 74LVC125ABQ C282343, other land |
| TMP102AIDRLR | C99269, 0.59, 25902 | TMP112AIDRLR C28927, 0.69 |
| BLM18PG121SN1D (6) | C14709, 0.014 | BLM21PG221SN1D C85840 |
| J1 AFC01-S40FCA-00 | C262674, 0.23, 57420 | Hirose FH12-40S-0.5SH (check contact side and land) |
| 1 nF C0G 0402 GRM1555C1H102JA01D (8) | C76947, price and stock not looked up | any C0G |
| G2406S; HC-RJ45-5JA-1-2; TYPE-C-31-M-12 | C507595; C3000172; C165948 | as on the small board |
| CH347F; 74CBTLV3245PW; HT7533-1; TPD4E05U06DQAR | C18221627; C458790; C14289; C138714 | none looked for |
| TPS259470ARPWR; TPS62A02APDDCR; TPS2116DRLR (2) | C3662799; C25687169; C3235557 | none: the A of TPS259470A blocks backwards |
| M2 low-head screws and nuts (10) | any hardware shop, length with the case | pan head |
| 47 nH 0402 coil, Sunlord SDCL1005C47NJTDF (52) | C27151, 0.006, 97000 (parts list months old) | no wire-wound one: it rings |
| 0402: 0, 22, 33, 330 ohm | C17168, C25092, C25105, C25104 | any 1 % |
| 1 k, 1.5 k, 2.49 k, 4.7 k, 10 k, 100 k, 1 M | C11702, C25867, C25884, C25900, C25744, C25741, C26083 | any 1 % |
| 100 nF, 1 uF 0402; 10 uF 0603; 15 pF C0G | C1525, C52923, C19702 (10 V), C1548 | same ratings |

## 11. Cost

Five boards of which two are fitted with 128 microphones: about **USD 600, or 300 for each working board** [E, no offer]. Parts and spares
for two 280 (each: microphones 61, FPGA 24, capacitors 14, buffers 14, rest 15); boards 60 to 100; assembly with X-ray 150 to 200; shipping
and duty 50 to 100. Estimated before the parts for the PC were added.

## 11a. Alone at a PC

What does the board need to run without the carrier? The circuits, and most of their copper, are those of the [small board](small-board.md),
where the reasons stand.

- **Port "Program"**, USB-C J3 at the lower edge, 5.1 k at each CC pin: supply, and by a CH347F (U33) JTAG and a serial line. The chip lives
  on this port alone (HT7533-1). U34 (74CBTLV3245) parts it from the FPGA while the port is empty or the board off; through 330 ohm it gives
  way to the buffer of the flat cable. Sound does not go here: 800 Mbit/s need the network.
- **Supply from the port**: U31 (TPS259470A) blocks backwards, cuts off above 5.4 to 5.6 V and limits to 1.34 A (1.14 to 1.54). U32
  (TPS62A02A) makes 2.28 V. **The port must give 1.5 A**: the board draws 0.66 A typically and 0.95 at most [C]; 0.9 A is too little for the
  peak.
- **The carrier goes first**: U38 and U39 (TPS2116) take `5V_CAR` and `2V2_CAR` as soon as the cable's 5 V is above 4.3 V (4.0 to 4.6 [C]),
  and Q902 stops the board's own converter. When the carrier is switched off with its cable in, R915, 1 k from `5V_CAR` to ground, empties
  its 330 uF, so that the FPGA is back after 0.13 s and not after 5 ([changeover](../simulations/supply_changeover)). Each switch costs 40 mohm (61 when hot): 56 mV at 0.92 A. So 2.06 V are left at the microphones'
  regulators, of 2.0 needed. **Measure it with 208 microphones**; if it is too little, raise the carrier's 2.2 V.
- **Camera build** (variant `camera`): J2, J3, L1, U31 to U35, U38, U39, R915, D801, Q801, Q902, Y3 and what belongs to them stay out. R906 (5 V)
  and R909 with R914 (2.2 V), 0 ohm in 0805, take the place of the switches. **Never fit these links beside U38 and U39: USB would feed the
  carrier.** T1, Q771 and R913 stay. 733 parts instead of 788.
- **3.3 V: U26, LD39100PU33R**, 3 x 3 mm with a pad and 6 vias to the ground planes under its solder: 79 to 94 °C at the peak in 50 °C air
  ([heat](../simulations/heat)). EN hangs on its input, for it has no soft start: the 5 V must rise slowly.
- **Distance to the nearest port**: converter 49 mm, its coil 54, CH347F 35. Nearer than 25 mm are only C904 (22 uF, 21.7) and C807 (100 nF,
  21.0).

## 12. Open, and what decides it

- The case is modelled for a tab 12 mm shorter; it leaves 1.5 mm below this one.
- C556 (10 uF X5R) lies 9.4 mm from the port of MK17; the rule is 10.
- 94 of 102 data lines cross a gap in the plane below them, mostly the edges of the supply areas; `check_return.py` counts them. Whether it
  matters shows a scope on a data line beside the FPGA.
- For a second version: 100 nF from 3.3 V to ground near KiCad (137, 177), and from `1V8_LOG` to ground near (152, 172), where two clocks
  change their plane; a ground via at the five clock vias without one.
- Hole, ring, thickness, microphone, ringing on the data lines: the small board.
- Reading the bits at 4.8 MHz: a bit is surely valid only 100 to 109 ns after the edge at the microphone, which is 116 to 125 ns at the FPGA
  for a round trip of 16 ns. Below 11 ns of round trip the default setting of 120 ns misses. Scan the setting on the first board; the small
  board has shorter tracks and does not show it.
- RSET of the network chip (2.49 k, from reference designs, in no data sheet we have), the level of its 125 MHz, RGMII timing: the first
  board.
- JTAG from the computer module: speed, edges over the cable, `nJTAG_EN` at start.
- Reviewed on paper several times, the part for the PC on 2026-12-31; the finds are mended. The mended state has had no further reader.

## Checks

After every change, in `hardware/array/`: `kc py ../lib-tools/check_array.py` (microphones, clocks, balls, flat cable), and `kc export
netlist -o OUT --variant default`, then `python3 ../lib-tools/check_array_net.py OUT/array.net` (section 11a). From the repository's root:
`python3 gateware/scripts/check_board.py` (the gateware's pins against the board).

Sources: [jlc] https://jlcpcb.com/capabilities/pcb-capabilities ; [lmk] https://www.ti.com/lit/ds/symlink/lmk1c1104.pdf ; [lat]
[ECP5](../datasheets/ECP5-hardware.md) ; [lvc] [74LVC125A](../datasheets/74LVC125A.md) ; [tmp] [TMP102](../datasheets/TMP102.md) ; [rtl]
[RTL8211F](../datasheets/RTL8211F.md) ; [q6a] [Q6A headers](../datasheets/Q6A-headers.md) ; mic [SPH0655](../datasheets/SPH0655LM4H-1.md).
