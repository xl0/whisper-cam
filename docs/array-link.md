# One flat cable between array and carrier, and the bench board

2026-12-26. Decided: the array's RJ45 jack (13.3 mm high) and its 2 x 10 box header (15 mm with plug) go; one **40-way FFC, 0.5 mm
pitch**, takes their place. **Array drawn and routed; not reviewed, not built.** Replaces `carrier-board.md` J5 and J8.
**[S]** sourced, **[C]** calculated, **[E]** estimated or our choice.

## 1. Why

- Those two plugs are what pushes the batteries back: without them the camera may lose about 8 mm of depth (67 to 59) [C from
  `hardware/case/`, to be tried]. One plug instead of two, nothing to crimp.
- **Ethernet stays**: no driver to write, the array works with any computer, the computer can be exchanged. The FPGA (ECP5 without
  SERDES) has no PCIe and no USB 3; a camera link (CSI) would need a kernel driver of our own.

## 2. The cable

A plain **FFC** (flexible flat cable; white, blue tabs) off the shelf, not a made-to-order FPC: 40 ways, 0.5 mm, 0.3 mm thick, 15 cm, 0.5 A a
way; **contacts on the same side** (type A, LCSC C2857536; price and stock not looked up). Not matched to 100 Ohm, but short against
the wave of 1000BASE-T [E]; shielded ones exist, should the first board show errors. **Both ends the same part**: JUSHUO
AFC01-S40FCA-00 (C262674, $0.23, 57000), 2 mm high, flip lock, bottom contact; footprint `wcam:FFC_40P_0.5mm_AFC01-S40FCA-00` from
the maker's drawing, the same in both boards' libraries.

**How it runs** (x_user = seen by the user, from the array's middle): both connectors on parts' sides facing each other's way, at
x_user +42, **both mouths down**. The cable leaves the array's connector downwards, runs straight for 12 mm or more, makes a
**U-turn** away from the board and enters the carrier's from below. So array pin n joins **carrier pin 41 - n**: the table below
is by the array's pins. On the array **pin 1 is at the user's left** (x_user +32.25), pin 40 at +51.75; on the carrier pin 1 is at
the user's right. 20.5 mm wide, so x_user +31.75 to +52.25.

- Why the mouth is down: turned up, it faced a 1206 capacitor and a microphone 3 mm away, and the cable could not go in.
- In front of the array's mouth (KiCad x 181 to 203, 12 mm) nothing is higher than 0.6 mm (`check_array.py`), and there is room
  for a finger at the flip lock.
- The MDI ways are in the order the PHY's pins need with the pads turned away from the mouth: MDI3 first, - before +.

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | GND | 23, 24 | `5V` |
| 2, 3 | `MDI3` -, + | 25, 26 | GND |
| 4 | GND | 27 | `TCK` |
| 5, 6 | `MDI2` -, + | 28 | GND |
| 7 | GND | 29 | `TMS` |
| 8, 9 | `MDI1` -, + | 30 | `TDI` |
| 10 | GND | 31 | `TDO` |
| 11, 12 | `MDI0` -, + | 32 | `nJTAG_EN` |
| 13-16 | GND | 33 | GND |
| 17, 18 | `5V` | 34, 35 | `SCL`, `SDA` |
| 19-22 | `2V2` | 36 | `3V3_MCU` (100 Ohm at the carrier) |
| | | 37 | GND |
| | | 38, 39 | `DBG0`, `DBG1` (FPGA, 3.3 V; 33 Ohm at the array) |
| | | 40 | GND |

- **The wrong cable (type B) joins pin n to the carrier's pin n**, the row turned round: the supplies lie in the middle and meet
  themselves. Nothing gets a supply but `MDI2`, 3.3 V through 100 Ohm.
- Current [C]: `2V2` 0.92 A peak in 4 ways, `5V` 0.47 A in 4, back through 14 grounds.
- `DBG0`, `DBG1`: spare FPGA pins; to the carrier for a time mark (camera frame, clock), to the bench board for a logic analyser.

## 3. Ethernet

PHY of the array - cable - **transformer on the carrier** - PHY of the computer module. One transformer in the link, as with the jack, so nothing
unproven: neither voltage-mode PHY needs a bias at its centre taps [S: `carrier-board.md` review]. Candidates: one G2406S (C507595, $0.47, 40000; 24 pins,
height to check, 5 mm allowed) or four TDK ALT4532M-171 (C2858578, $1 each, 4.5 x 3.2 mm). Centre taps on the cable's side 100 nF to ground each,
on the module's side as Radxa's IO board. No ESD parts: both ends inside one case. 100 Ohm pairs on both boards; the cable is not
matched, see 2. The array's 1 nF || 1 M at the jack goes.

## 4. Changes to the boards

- **Array** (done): J1 (box header), J2 (bench JTAG: the bench board has it; pads `TCK`-`TDO` stay), J3 and the jack's parts out; the
  FFC on the parts' side of the tab; outline unchanged. Microphones, FPGA, PHY, RGMII stay as they lie.
- **Carrier** (placed): J5 with its eight 0 Ohm places and J8 out; FFC and transformer in.
- **Case**: cable's way through the frame; then thinner.

## 5. Bench board

For testing the array without the camera, on any PC. Small, 2 or 4 layers, screw feet.

| Block | What |
|---|---|
| Array | the same FFC connector |
| Network | RJ45 jack with magnetics, HR911130C (C50933): a patch cable to any PC |
| Supply in | USB-C, 5 V, 1.5 A or more; **or 4 mm / screw terminals for a quiet laboratory supply**; a switch chooses; TPS259470A as on the carrier (current limit, no backflow) |
| Rails | `5V`, and `2V2` by a TPS62A02A as on the carrier; a jumper in each to put in a meter, a filter, or an outside supply |
| Measuring | INA3221 (C181255): current and voltage of both rails and the input, read over USB |
| USB to the PC | on the same USB-C: CH347F (C18221627): JTAG (programs the FPGA and its flash with openFPGALoader), UART, I2C for INA3221 and the array's TMP102 |
| Debug | `DBG0`, `DBG1`: 2.54 mm pins, and one SMA to put in a trigger or take out a clock; JTAG pins for another adapter; loops for a probe at every rail and four grounds; a light per rail |

- **Noise**: a PC's 5 V and the CH347 are loud next to microphones: for measurements the laboratory supply, and the USB unplugged or its part of the board
  switched off.
- It is also the test fixture for every array board before it goes into a camera.
