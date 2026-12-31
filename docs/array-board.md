# Array board: what to draw
Schematic and layout rules of the microphone board, drawn and routed in `hardware/array/`. **Nothing built or measured.** **[S]** sourced, **[C]** calculated, **[E]** estimated or our choice.
Positions: `array-208.csv`; lines, buffers, balls: `array-208-wiring.csv`; banks and signals:
`../gateware/README.md`; rails: `power.md` 2; other board: `carrier-board.md`.

## 1. Board
- **Outline** [E]: disc of radius 72.5 mm about the array centre, plus a tab below it, x +-60, down to
  y = -112 (front view), for FPGA, PHY, supplies, flat cable, network jack, USB-C. **145 x 184.5 mm**. Upwards the tab is fixed by the cable zone: below it
  stand transformer (11 mm), its pairs (3 mm) and jack (16 mm), one under the other.
- **Two builds of one board**, a design variant in KiCad: as drawn it runs **alone at a PC**; `camera` leaves out jack, USB-C and all that serves
  them (11a), 5 mm high at most then (the transformer).
- **4 layers, 1.0 mm, ENIG** (JLC04101H-3313 or the current 4-layer 1.0 mm controlled stack [E]).
  **All parts on the back**; the front (sound side) has copper under mask only. No panel of ours, no
  wash, no ultrasonic cleaning, at most 3 reflows [S] mic.
  **3 fiducials** on the back; let JLC add its edge rails (both required for standard assembly).
- Back: parts, signals, RGMII as one bundle without vias. In1: **unbroken ground**. In2: ground over the disc,
  3V3 over the tab, islands under the chips for 1V8_LOG, 1V1, 2V5 (FPGA bank 2) and 1V0; a few signals hop
  through it for some mm. Front: signals. Ground is poured on both outer layers. The cable's 5V and 2V2 cross
  the tab as areas in In2 (6), USB's 5V as a strip of 4 mm. 1V8_A, 1V8_B are tracks: the farthest microphones lose 59 mV at 0.29 A [C], of 1.8 V; they need 1.65 V [S] mic.
- **Four layers suffice**: all is routed. The order at the balls decided it, so the router chose the balls.
- **Holes**: 0.8 mm non-plated under each mic (208, fitted or not); 16 mm camera hole at (0, 0).
- **Mounting holes**, 3.2 mm non-plated: inner (37.5, 19.25), (-36.25, 24.5), (-35.75, -31.75),
  (17, -44.75); rim, at r = 67: (29.3, 60.3), (-53.4, 40.5), (-50.6, -44), (60.4, -28.9); tab
  (+-55, -95). Nearest port 6.9 mm (inner), 7.7 (rim); nearest part's courtyard 3.7 mm [C]. M2,
  **no grommets** (`device.md` 6); no part within 3.3 mm, no track or via within 2.75 mm (washers of 5 mm).
- **JLCPCB** [S][jlc]: via 0.45 pad / 0.25 drill (surcharge below 0.45), track 0.09, non-plated hole
  to copper 0.2, BGA pad 0.25 or more. So: 0.4 mm ball pads, dog-bone vias, 0.127 track, 0.11 space
  in the BGA (one track between pads or vias [C]). No via in pad.
- **At the limit**: a 0.8 mm hole in a ring opened to 1.2 mm ID leaves exactly 0.2 mm, before drill
  tolerance. Ask the fab; the tile tries it first (`tile-requirements.md`).

## 2. Microphones, clocks, their supply
**Per position** (208): SPH0655LM4H-1. Pins: 1 DATA, 2 SELECT, 3 ground ring, 4 CLOCK, 5 VDD [S].
Land: ring ID 1.2 (opened) / OD 1.625 about the port; four pads 0.725 x 0.522, **centres from the
port, seen from the parts' side** [C from S mic p.8]: x = +-0.8375; y = 1.252 (pins 2, 4) and 2.074
(pins 1, 5), towards the body; 1 and 2 left, 5 and 4 right.
- VDD: its group's supply; **100 nF C0G, 1206**, a pad within 1.85 mm (centres) of pin 5's. C0G of
  100 nF is not stocked below 1206. No class 2 ceramic within 10 mm [S].
- SELECT: hard wired from csv `select`: 1 to the group's VDD, 0 to ground.
- CLOCK: net `MCLK<clock>` (csv `clock` = 4 x buffer + output). DATA: net `PDM<line>`.

**Per group of four** (52 clock nets): an 0402 in series at the buffer output, **0 ohm fitted** (the
buffer's own 60 ohm [S][lmk] matches the trace; 15 ohm more would take the mics' edges past the
datasheet's 3 ns: 2.5 ns at 0 ohm [C]); a **0 ohm 0402 supply link** from the 1.8 V pour to the four
VDD pins (and their SELECTs). Lifting a link, lift the series resistor too.
**Buffers**, 13 x LMK1C1104PWR (TSSOP-8) [S][lmk]: 1 CLKIN, 2 1G, 3 Y0, 4 GND, 5 Y2, 6 VDD, 7 Y3,
8 Y1. Buffer b's Yn drives csv clock 4b+n. 1G to VDD. At VDD: 100 nF C0G 1206, no ferrite, no
class 2 [E; TI suggests ferrite + 10 uF + 1 uF + 0.1 uF: not by microphones].

**Placement**: `array-208-placement.csv`, **a proposal the layout may change**, made and checked by
`agent-loop/array/place.py`: ports at the csv positions, mics turned about them in 15 degree steps,
each capacitor, series resistor and link, the buffers within 7 mm of the csv's `buffer_x_mm,
buffer_y_mm` (those are patch centres, partly on top of mics). **All 546 courtyards fit**, clear of
ports (0.8 mm or more from a hole's edge), screws and camera hole; each buffer's pin 6 is turned to
its capacitor [C; traces and vias not tried].

**Clock from the FPGA**: `pdm_clk[b]` - 33 ohm at the **FPGA** end (source) - buffer CLKIN. LVCMOS18,
`SLEWRATE=FAST`.
**Data**, each of 104 lines: mics - trace - ball `data_ball`, nothing between. A resistor at the FPGA would stand
at the receiving end; if the test board shows ringing, it belongs at the microphones. The leaving microphone is
high-Z 5-16 ns after the edge, the coming one drives at 18-35 [S]; load at most 84 of 110 pF [C]. Lines without
microphones: the FPGA's own pull-down.

**1.8 V**: two TPS7A2018 in the tab, from 2V2, EN to IN, 1 uF in and out, a ferrite footprint before
each. `1V8_A`: buffers 0-5 (96 mics; 66 in the 128 build) and, through a ferrite, `1V8_LOG` (FPGA
banks 0, 1, 6, 7). `1V8_B`: buffers 6-12 (112; 62). At 208 mics `1V8_B` takes up to **0.28 of
0.3 A** (mics 224 mA at 2 mA, data lines 36, buffers 20 [C]): measure it.

**128 build**: rows with `fit` <= 128. Leave out 80 mics and their caps; on clock nets **27, 33, 35,
38, 41, 42** also the series resistor and the link. All 13 buffers fitted.

## 3. FPGA: LFE5U-25F-7BG256I
At (0, -84), back face, turned 45 degrees: corner A1 towards the disc, the network's side towards the PHY.
Which line lands on which ball was chosen by the router together with the tracks: `array-208-balls.csv`. Balls [S][lat]:

| Supply | Balls | Voltage | At the balls [S][lat] |
|---|---|---|---|
| VCC | G6 G7 G9 L8 L9 L10 | 1V1 | 3 x 10 uF + 5 x 100 nF; regulator senses behind R777 |
| VCCAUX (PLLs too: no separate pin) | G11 L7 | 2V5 via 120 ohm bead | 10 uF + 100 nF each |
| VCCIO0, 1 | F6 F7, F10 F11 | 1V8_LOG | per bank 10 uF + 100 nF per ball |
| VCCIO6, 7 | J6 J7, H6 H7 | 1V8_LOG | the same |
| VCCIO2 | H11 J11 | 2V5 | the same |
| VCCIO3 | K11 L11 | 3V3 | the same |
| VCCIO8 | L6 | 3V3 | 1 uF + 100 nF |

**No class 2 part along the FPGA's upper edge** (y = -75, ports from -65), 100 nF included (C0G 1206
there if needed). Left, right, below: 5 mm or so from the balls, wide pours, 100 nF nearest.

GND: A1 A16 D2 D15 F8 F9 G8 G10 H1 H8 H9 H10 H16 J8 J9 J10 K6 K7 K8 K9 K10 N2 N15 T1 T5 T12 T16.
Sequence and LDOs: `power.md` 2. Unused I/O: open.
**Configuration: master SPI**, x1 (CFG[2:0] = 010) [S][lat].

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

**Flash**: W25Q128JVSIQ, SOIC-8 208 mil, VCC pin 8 on 3V3, 4 GND, 100 nF + 1 uF. 16 Mbit would do (a
bitstream is at most 5.4 Mbit [S][lat]).
**24 MHz**: TAITIEN OXETGLJANF 3.3 V oscillator (1 OE, 2 GND, 3 OUT, 4 VDD [S]); OE up; VDD
from 3V3 through a ferrite, 100 nF + 1 uF; OUT - 33 ohm - **P11**.
**LED**: **R16** - 1 k - red LED (2 V; a green one wants 3) - GND (on while streaming). `clk125` L16. RGMII: section 5.
**Also**: `UART_TX` R12, `UART_RX` T13 (to the CH347F), `CAR_ON` M16 (high: the carrier feeds), `DBG0` N16, `DBG1` R6. Not in the gateware's `pins.py` yet; `CAR_ON` and
`UART_RX` want `PULLMODE=NONE`, and `DBG0`, `DBG1` may be driven only while `CAR_ON` is high, else they feed a dead carrier.
Mic balls: `array-208-wiring.csv` (clocks of buffers 0-12: B13 A8 B10 B14 B6 B4 D1 C4 F3 L3 J1 P2 D3).

## 4. Reprogramming in the closed case
**The host writes the flash over JTAG, through the carrier and the flat cable**: the computer module's SPI0 (Radxa CM5: MOSI, MISO, CLK, CS0
as `TDI`, `TDO`, `TCK`, `TMS`; `carrier-board.md` 2), by openFPGALoader's libgpiod or spidev cable. **Untried.**
JTAG works whatever the configuration pins and flash hold [S][lat], so **it cannot brick and needs no
golden image**. Time: minutes [E]. Over Ethernet was rejected: needs gateware that does not exist,
and a bad image would cut the only path.

**74LVC125APW (Nexperia)** between connector and FPGA, VCC 3V3, 100 nF. Its `Ioff` keeps every pin
high-impedance with VCC = 0 [S][lvc]; TI's SN74LVC125A states no `Ioff`: do not substitute it.
Gates, input pin to output pin: 2-3 J1 TCK to T10; 5-6 J1 TMS to T11; 9-8 J1 TDI to R11; 12-11 TDO
M10 - 330 ohm - J1. The '125 and what hangs on it lie left of the jack (KiCad (173, 203)). J1 side: TCK 100 k down, TMS and TDI 100 k up to
**`3V3_MCU`**, the carrier's (weak, for hosts behind level translators as the Q6A's [S][q6a]). All four OE (1, 4, 10, 13) on `JTAG_OE`, **100 k up to 3V3**;
Q771 (2N7002, gate at the cable's 5 V) joins it to `nJTAG_EN`: a carrier that is off cannot switch the '125 on. A host pin Linux has not claimed may still be held low: the host
**drives `nJTAG_EN` high from boot**, and low only to program.
**At a PC**: the CH347F (11a), `openFPGALoader -c ch347f_jtag`. For another adapter on the bare board: 1 mm pads `TCK`, `TMS`, `TDI`, `TDO` (TP34-TP37) on the FPGA's side of the '125, left of it. **Use them with `nJTAG_EN`
high or the cable out**, so the '125 cannot fight it.

## 5. Ethernet
**RTL8211FD-CG - transformer T1 (G2406S) - flat cable J1 or jack J2; only one of the two is ever plugged.** The carrier has its own transformer: one at each
end is the usual case. PHY side: T1's four taps together, 100 nF to ground. Cable side: 75 ohm from each tap to one 1 nF 2 kV to the shield, that by 1 nF 2 kV
and 1 M to ground. Jack HC-RJ45-5JA-1-2: green LED = gigabit link, yellow = only 100 Mbit, nothing is streamed.
- `MDI` (PHY to T1): on the parts' side over In1's ground, no via, 29-39 mm. `LINE`: from T1 on the parts' side to J1's pads, 22-24 mm; from vias at T1's
  pins on the sound side to the jack, 23-26 mm. So **the way that is not used is a stub** of about 25 mm, some 1.6 pF, -26 dB at 100 MHz [C]; through J1's pads and
  on to the jack there is no way: the data lines fill the sound side there.
- Solved on the board, on the assumed stack: median 99 ohm; 111 at J1's pads, some 115 where a pair parts for its pins, 2 to 4 mm. Two sides of a pair within 2 mm, but
  `LINE1` within 3: its N hops over pair 2 at the jack, whose pins cross the pairs.
- No isolation distance on the cable side: ground 0.2 mm away, `H_` lines and `3V3_MCU` pass there. Indoors, no surge test (as `tile-requirements.md`).

**PHY** (QFN-40; EPAD 41 to GND with vias) [S][rtl]:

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

**Straps**: CFG_EXT (32) and CFG_LDO0 (33) 4.7 k to 3V3, CFG_LDO1 (34) 4.7 k down (external 2.5 V I/O);
TXDLY (24) 4.7 k to 2V5. The other five have no resistor: RXDLY (25) and PHYAD0 (22) up, PLLOFF (23), PHYAD1 (27)
and PHYAD2 (26) down are what the chip pulls to at reset [S][rtl table 6], and the FPGA, which holds the PHY in
reset until it runs, pulls the same way (`PULLMODE` in `pins.py`). Realtek asks for resistors on all [S][rtl 7.8]:
**check on the first board** that RXDLY is on. If not, the gateware can drive these pins while it ends the reset.
**Timing**: receive uses the FPGA's delay cells (`RX_DELAY`, `io_ecp5.v`), transmit the PHY's. MDC and
MDIO are driven by the gateware (`rtl/mdio.v`: 1.5 MHz, PHY address 1). No series resistors on TX;
each direction's group length-matched +-2 mm [E].

## 6. Connector, temperature, currents
**J1**: flat cable connector, 40 ways, 0.5 mm, bottom contact, flip lock, 2 mm high (AFC01-S40FCA-00); pin table and cable
in `array-link.md`. At KiCad (192, 167), angle 0: **the mouth down, away from the microphones, pin 1 on the left** (x 182.25)
seen from the parts' side. The cable runs on downwards for 12 mm (x 181 to 203, y 170 to 182): nothing there above 0.6 mm.
`DBG0`, `DBG1` leave through 33 ohm (R780, R781).

The cable's rails are nets of their own, `5V_CAR` and `2V2_CAR`, up to U38, U39 or the links (11a). 10 uF X5R on arrival, above J1's pads (C555, C556).

| Rail at J1 | Typ / peak | Per way, peak | Drop to the regulators' inputs at the peak [C] |
|---|---|---|---|
| 2V2: core + mic LDOs | 128: 0.54 / 0.74 A; 208: 0.70 / 0.92 A [C from `power.md`] | 0.23 A | 48 mV or less |
| 5V: 3.3 V LDO incl. 2.5 V | 0.29 / 0.47 A [C] | 0.12 A | 29 mV |

Both run as areas in In2 from J1 to the left (KiCad y 152-161) and down to the switches at (100, 182) and (110, 182). Solved for DC, from J1 to the switch or link: `2V2` 40 mV at 0.92 A, `5V` 21 mV
at 0.47 A; on to the regulators 3-8 mV. Paths there and back, for all ways to feed: `hardware/array/array.power.toml`, `kp power`: all hold.
In all some 200 mV are lost in the camera from the carrier's converter to the microphone LDOs at the full 0.92 A (its copper, cable, both connectors, ground return, ferrites),
and they need 2.0 V in (205 mV dropout at most [S]): therefore the carrier makes **2.32 V** (`power.md` 3). The 3.3 V LDO burns 0.5 W typical, 0.8 W peak: 74 K at
93 C/W [C]: give its pad copper and vias.

**The data lines cross both areas**, and their return current, in In2 0.1 mm away, has to get from one net to the next.
Along each area four **1 nF C0G 0402** to ground (C560-C563 on 5V, C564-C567 on 2V2; x about 110 to 180) give it a way
[E: without them an area is a line of some 10 ohm over the planes, and lines that switch together add up in it; neither
simulated nor measured].

**Temperature**: TMP102AIDRLR at the right edge beside J1, KiCad (206, 154) (array x -56, y -54): at the old place, on the
other side, its three lines crossed the whole board. 1 SCL, 2 GND,
3 ALERT (open), 4 ADD0 (GND: 0x48), 5 V+ = **3V3_MCU**, 6 SDA; 100 nF **C0G 1206**. Read by the
carrier's MCU on its I2C1 (pull-ups there), so it never loads the bus when the array is off. Inputs
stand 4 V unpowered [S][tmp].

## 7. Every net off a chip: power-up, reset, blank FPGA, carrier off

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
1 mm pads, ground near: all nine rails and `5V_SW` (TP18); `TCK`, `TMS`, `TDI`, `TDO`; `DBG0`, `DBG1` (N16, R6, 3.3 V), spare balls for the
gateware. All else is
probed at a resistor's pad: DONE R757, INITN R756, PROGRAMN R755, CLK24 R768, CLK125 R725, MDC R741, MDIO R744,
PHYRSTB R740, the clocks R601-R613. 3V3 and 1V1 have a 0 ohm link each (R776, R777) for measuring their current. Data
lines: at a via or through the gateware on a `DBG` pad.
## 9. Layout rules, most important first
1. Mic land, port and ring exactly; nothing on the front; no copper, mask opening or via into a port.
2. Ground unbroken under mics, clocks, data, RGMII; a ground via by each signal via.
3. Mic cap at the pin; class 2 ceramics at least 10 mm from every port (FPGA's and LDOs' in the tab).
4. LDOs, FPGA, PHY, connectors in the tab. What switches (own converter, CH347F) and its class 2 ceramics 25 mm or more from every port; it is all off or absent in the camera.
5. Buffers by their patch, the series footprint at the output; clock traces 50-60 ohm, not beside
   data for more than 20 mm at under 0.3 mm [E]. No length matching of mic traces.
6. RGMII and MDI short; MDI pairs over unbroken ground.
7. Keep 3.5 mm from mounting hole centres and any gasket land free of parts.

## 10. Parts (LCSC, 2026-12-24: price of one, stock)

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
| TLV75725PDBVR; TLV75733PDYDR | C2872563, 0.23; C22399950, 0.30 | C507271; clone C55114419 |
| 74LVC125APW,118 | C6059, 0.15, 100000 | 74LVC125ABQ C282343, other land |
| TMP102AIDRLR | C99269, 0.59, 25902 | TMP112AIDRLR C28927, 0.69 |
| BLM18PG121SN1D (6) | C14709, 0.014 | BLM21PG221SN1D C85840 |
| J1 AFC01-S40FCA-00 | C262674, 0.23, 57420 | Hirose FH12-40S-0.5SH (check contact side and land) |
| 1 nF C0G 0402 GRM1555C1H102JA01D (8) | C76947, price and stock not looked up | any C0G |
| G2406S; HC-RJ45-5JA-1-2; TYPE-C-31-M-12 | C507595; C3000172; C165948 | as on the small board |
| CH347F; 74CBTLV3245PW; HT7533-1; TPD4E05U06DQAR | C18221627; C458790; C14289; C138714 | none looked for |
| TPS259470ARPWR; TPS62A02APDDCR; TPS2116DRLR (2) | C3662799; C25687169; C3235557 | none: the A of TPS259470A blocks backwards |
| M2 low-head screws and nuts (10) | any hardware shop, length with the case | pan head |
| 0402: 0, 22, 33, 330 ohm | C17168, C25092, C25105, C25104 | any 1 % |
| 1 k, 1.5 k, 2.49 k, 4.7 k, 10 k, 100 k, 1 M | C11702, C25867, C25884, C25900, C25744, C25741, C26083 | any 1 % |
| 100 nF, 1 uF 0402; 10 uF 0603; 15 pF C0G | C1525, C52923, C19702 (10 V), C1548 | same ratings |

## 11. Cost: 5 boards, 2 assembled, 128 build [E, no quote]
About **$600, or $300 a working board**: parts and spares for two 280 (each 128: mics 61, FPGA 24,
caps 14, buffers 14, rest 15 [C]); 5 PCBs 145 x 175, ENIG 60-100; assembly (some 20 extended parts,
X-ray, no hand soldering) 150-200; shipping and duty 50-100.

## 11a. Alone at a PC
The circuits, parts and most of the copper are the small board's (`hardware/tile/`; reasons in `tile-requirements.md`). Sheets Program, Supply, Ethernet.
- **Port "Program"**, USB-C J3 at the lower edge: 5.1 k at each CC, TPD4E05U06; CH347F (U33) for JTAG and a serial port, on the port's VBUS alone (HT7533-1). No sound
  data: 800 Mbit/s goes by the network. U34 (74CBTLV3245, `Ioff`) parts it from the FPGA while the port is empty or the board off; behind 330 ohm it gives way to the '125.
- **Supply from the port**: U31 (TPS259470A) blocks backwards, off above 5.4-5.6 V, limit 1.34 A (1.14-1.54). `2V2` from U32 (TPS62A02A, 2.28 V).
  **Ask for a port of 1.5 A**: the board draws 0.66 A typical, 0.95 A at most, the CH347F 0.05 more [C]; at a port of 0.9 A the peak is too much.
- **The carrier goes first**: U38 and U39 (TPS2116) take `5V_CAR` and `2V2_CAR` as soon as the cable's 5 V is above 4.3 V (4.0-4.6 [C]), and Q902 stops the own converter. Each
  costs 40 mohm (61 at 85 C): 56 mV at 0.92 A, so some 2.06 V are left at the microphone LDOs of 2.0 needed. Enough, but measure it with 208 microphones; more: raise the carrier's `2V2`.
- **Camera build** (variant `camera`): J2, J3, L1, U31-U35, U38, U39, D801, Q801, Q902, Y3 and their resistors and capacitors stay out; **R906 (`5V`), R909 and R914 (`2V2`, two side by
  side), 0 ohm 0805, take the switches' place. Never fit them beside U38, U39**: USB would feed the carrier. T1 with its passives, Q771 and R913 (`CAR_ON` high) stay.
  That is the board as it was, but for the transformer and Q771. 733 parts instead of 787.
- **Distances to the nearest port** [C from the board]: converter 49 mm, its coil 54, CH347F 35. Nearer than 25: C904 (22 uF, 5 V behind U38) 21.7, C807 (100 nF at U34) 21.0;
  the regulators' own ceramics and C555, C556 stand as before.
- **Copper, in KiCad's mm**: the port's 5 V and `5V_CAR`, `2V2_CAR` in In2; `5V` and `2V2_REG` between switches and converter as areas on the parts' side (x 101-108). Data line `PDM82`
  goes round the CH347F on the sound side; no other data or clock line was moved.

## 12. Open, and what decides it
- The case is made for a tab 12 mm shorter (`hardware/case/body.py` leaves 1.5 mm below it).
- C556 (10 uF X5R) lies 9.4 mm from MK17's sound port, the rule is 10: there is no room to move it alone.
- Ground under the data lines (In2, 0.1 mm below them): no long way runs there any more, 0.32 m of track in all (0.90 m
  before), mostly short hops of data and configuration lines near the FPGA. 94 of 102 lines still
  cross a gap, mostly the edges of the supply areas: `lib-tools/check_return.py` counts them. Whether it matters, the first
  board shows: a scope on a data line beside the FPGA.
- For a second version: 100 nF from 3V3 to GND near (137, 177) and from 1V8_LOG to GND near (152, 172), KiCad mm, where
  CLKB11 and FCLK7 change the plane they run over; a ground via at the five clock vias without one.
- Hole, ring, thickness, mic part, ringing on the data lines: the tile; a scope at bring-up.
- PDM timing (`design.md` risk 2), 4.8 MHz: a bit is surely valid only 100-109 ns after the edge at
  the mic, later at the FPGA by the round trip (116-125 at 16 ns; below 11 ns the default 120 misses).
  Scan the offset on the first board; the 3.3 V tile will not show it.
- FPGA below the disc (184.5 mm tall) or beside it (`FPGA_AT`, rerun `wiring.py`): the case.
- 4 layers, widths: routing. RSET (in no datasheet we have), CLKOUT level, RGMII timing: a
  reference design, the first board. A soft ring round the stack: the built case.
- JTAG from the computer module: speed, edges over the flat cable, `nJTAG_EN` at boot: a module and any ECP5 board. Ripple on ceramics near mics: listen.

## Reviewed
The part for the PC (11a, T1, jack, longer tab) is not reviewed yet.

2026-12-27, by a reader who had not seen the work, after the change to the flat cable: nothing to mend on the board; the cable's 40 ways found right on
both boards, the supply areas under the data lines harmless (some 50 mV a line against 600 mV of margin, by hand).

Before that: Twice on paper by a second reader (2026-12-24): **the board may be drawn**. Found right: PHY, FPGA
balls and configuration, pins of chips and the jack of that time, JTAG (cannot brick), no back-feed, csv counts, BGA
rules; a coarse check finds room to route.

[jlc]: https://jlcpcb.com/capabilities/pcb-capabilities
[lmk]: https://www.ti.com/lit/ds/symlink/lmk1c1104.pdf
[lat]: datasheets/ECP5-hardware.md
[ofl]: https://github.com/trabucayre/openFPGALoader/blob/master/src/cable.hpp
[lvc]: datasheets/74LVC125A.md
[tmp]: datasheets/TMP102.md
[rtl]: datasheets/RTL8211F.md
[q6a]: datasheets/Q6A-headers.md
[rad]: https://docs.radxa.com/en/dragon/q6a/hardware-use/pin-gpio
