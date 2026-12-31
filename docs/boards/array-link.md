# The flat cable between a microphone board and the carrier

One flat cable joins the array to the carrier: 40 ways, half a millimetre apart, off the shelf. It carries the sound as gigabit Ethernet,
two supplies, the wires to program the FPGA, and a temperature sensor. The [small board](small-board.md) has the same plug with the same
pins, so either board fits the camera. The same plug can serve a bench board that stands in for the carrier.

![The 40 ways of the flat cable: four pairs of Ethernet, 5 V and 2.3 V, JTAG, temperature sensor, spare lines](../figures/flat-cable.svg)

State: drawn and routed on all three boards, **not built**. Marks: **[S]** from a source, **[C]** calculated, **[E]** estimated or our
choice.

## 1. Why one flat cable

A network jack is 13 mm high and a box header with its plug 15; one flat plug of 2 mm lets the camera be flatter, and there is nothing to
crimp. Ethernet is kept as the way for the sound because it needs no driver and lets any computer take the carrier's place
([ARCHITECTURE.md](../ARCHITECTURE.md) 13).

## 2. The cable

Which cable, how does it lie, and what is on each way?

- **Cable**: plain FFC with contacts on the **same side** at both ends (type A), 40 ways, 0.5 mm, 0.3 mm thick, 15 cm, 0.5 A a way: LCSC
  C2857536 (price and stock not looked up). It is not made for 100 ohm, but short against the waves of gigabit Ethernet [E]. Shielded ones
  exist, should the first boards show errors.
- **Plug**, the same on all boards: JUSHUO AFC01-S40FCA-00 (C262674), 2 mm high, flip lock, contacts below; footprint
  `wcam:FFC_40P_0.5mm_AFC01-S40FCA-00`, from the maker's drawing.
- **How it lies** (x as the user sees it, from the array's middle): both plugs sit at x +42 on the sides that face each other, **both mouths
  down**. The cable leaves the array's plug downwards, runs straight for 12 mm or more, makes a **U-turn** away from the board and enters
  the carrier's plug from below. It is 20.5 mm wide, x +31.75 to +52.25.
- So **array pin n meets carrier pin 41 - n**. The table counts by the array's pins. On the array pin 1 is at the user's left (x +32.25),
  pin 40 at +51.75; on the carrier pin 1 is at the user's right.
- The mouths point down because upwards a capacitor and a microphone are 3 mm away. Before the array's mouth nothing is higher than 0.6 mm
  for 12 mm (`check_array.py`), and there is room for a finger at the lock.
- **Do not plug it while a board has power**: JTAG and supplies have no protection against it.

This table is read by `check_array.py` and `check_tile.py`.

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

- `3V3_MCU` is the carrier's always-on supply. `DBG0` and `DBG1` are spare pins of the FPGA: a time mark for the computer, or a scope on the
  bench.
- **The wrong cable** (type B, contacts on opposite sides) joins pin n to pin n. The supplies lie in the middle of the row and then meet
  themselves; only `MDI2` gets a supply, 3.3 V through 100 ohm.
- Current at the peak with 208 microphones [C]: 2.2 V 0.92 A in 4 ways, 5 V 0.47 A in 4 ways, back through 14 grounds.

## 3. Ethernet

Chip on the microphone board, its transformer, the cable, a transformer on the carrier, chip on the computer module: one transformer at each
end, as in every network. On the microphone board the jack hangs on the same pairs behind the transformer. **Only one of the two, cable or
jack, is ever plugged.**

![One pair from the network chip through both transformers to the module, with taps, jack and flat cable](../figures/network-path.svg)

## 4. Where it is on each board

| Board | Plug | Circuit |
|---|---|---|
| Array | J1, KiCad (192, 167) | [array.md](array.md) 5 and 6 |
| Small board | J5 | [small-board.md](small-board.md) |
| Carrier | J8, with transformer T1001 | [carrier.md](carrier.md) 4 |

## 5. Bench board

How is an array tested without the camera, before it goes into one? The array in its build for the PC and the small board need nothing: they
have their own USB-C and jack. For an array in the **camera build**, which has neither, a small bench board is proposed. It would also be
the test fixture for each array. **It is not drawn**, and whether it is still wanted is open.

| Block | What |
|---|---|
| Array | the same FFC connector |
| Network | RJ45 jack with magnetics, HR911130C (C50933): a patch cable to any PC |
| Supply in | USB-C, 5 V, 1.5 A or more; **or 4 mm / screw terminals for a quiet laboratory supply**; a switch chooses; TPS259470A as on the carrier (current limit, no backflow) |
| Rails | `5V`, and `2V2` by a TPS62A02A as on the carrier; a jumper in each to put in a meter, a filter, or an outside supply |
| Measuring | INA3221 (C181255): current and voltage of both rails and the input, read over USB |
| USB to the PC | on the same USB-C: CH347F (C18221627): JTAG (programs the FPGA and its flash with openFPGALoader), UART, I2C for INA3221 and the array's TMP102 |
| Debug | `DBG0`, `DBG1`: 2.54 mm pins, and one SMA to put in a trigger or take out a clock; JTAG pins for another adapter; loops for a probe at every rail and four grounds; a light per rail |

A PC's 5 V and the USB chip are loud beside microphones: for measurements take the laboratory supply, with USB unplugged or its part of the
board switched off.
