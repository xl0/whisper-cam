# Array gateware: PDM capture, decimation, UDP

32 to 208 PDM microphones, two per data line, decimated to 240 kS/s 16 bit (or raw) and sent over
RGMII gigabit Ethernet, on an ECP5 LFE5U-25F. Three tops with the same core:

- `top`: the camera's array board (`../hardware/array`), caBGA256 speed 7.
- `top_tile`: the small board, 32 microphones (`../hardware/tile`), caBGA256 speed 7 or 6.
- `top_i5`: Colorlight i5 v7.0 with an earlier 32-microphone board, never made.

Does it fit, and what is not tested: `FIT.md`. It has run in simulation only.

Gateware (`rtl/`, `coef/`, `sim/ecp5_sim.v`): CERN-OHL-S-2.0. Scripts, host and testbench: MIT.
No code taken from other projects.

## Use

```
sh scripts/fetch-tools.sh        # pinned OSS CAD Suite into ../.local/tools, Linux x64, 0.7 GB
python3 sim/run.py               # all tests, 4 at a time, some minutes; numpy, scipy, g++
python3 scripts/build.py         # 208, 128, 64 mics x seeds 1-4: resources, clocks, bitstreams
python3 scripts/build.py --board tile          # small board; --speed 6 for the cheaper chip
python3 scripts/check_board.py   # pins.py against the boards as drawn; also a test
python3 scripts/build.py --board i5            # 32 mics on the i5; --phy 1 for its other PHY
python3 scripts/filters.py       # redesign the filters: tables in coef/, computed response
python3 host/whisper_rx.py --seconds 5 --save samples.npy
```

The microphone count is the parameter `N_MICS` of the top (even, 32 to 208); the array board's
builds, which have pins, are 208, 128, 96 and 64: `build.py --mics 96`.
Simulated: 32, 64, 100, 128, 208.

| Path | Contents |
|---|---|
| `rtl/top_ecp5.v`, `top_i5.v` | clocks of each board |
| `rtl/top_tile.v` | the small board's: clocks, plugs, the PHY's power, the USB device and its chip's registers |
| `rtl/ulpi.v` | the USB3320's bus: packets, register access, line state, I/O cells |
| `rtl/usb_device.v` | the USB device, **made by `usb/device.py`** with LUNA: never edit it |
| `rtl/usb_source.v` | from the packets' ring to the USB endpoint; the test counter |
| `rtl/io_ecp5.v` | resets, I/O cells; shared by the tops |
| `rtl/core.v` | registers, status, clock domain crossings, link speed, LED |
| `rtl/mdio.v` | the PHY's management port: poller, the host's register access |
| `rtl/pdm_capture.v` | PDM clock, sampling point |
| `rtl/decim_s1.v` | 48-tap FIR on the 1-bit streams to 480 kS/s; raw words; stuck-line detection |
| `rtl/decim_s2.v` | 48-tap symmetric FIR to 240 kS/s, droop correction, gain, saturation |
| `rtl/packetizer.v`, `eth_tx.v`, `eth_rx.v` | packet buffer, UDP out, control in |

Clocks: 96 MHz (PDM clock, all processing), transmit 125 MHz, RGMII RXC (control), and on the small
board 60 MHz from the USB3320. PDM 4.8 MHz is
96/20; 3.84 MHz is 96/25 (high for 12 of the 25).

| Top | 96 MHz from | Transmit clock |
|---|---|---|
| `top`, `top_tile` | 24 MHz oscillator, one PLL | 125 MHz from the PHY's CLKOUT |
| `top_i5` | 25 MHz oscillator, both PLLs (25 -> 120 -> 96) | RXC: **gigabit link only** |

## Microphone start-up

After reset the PDM clock runs at 2.4 MHz for 100 ms (`MIC_START` periods, 240000: the
microphones need 50 ms from their supply, which rises within 12), then at the
configured rate: the SPH0641LU4H datasheet forbids powering up into its ultrasonic clock. Nothing
is streamed until then. That type also wants a duty of 48 to 52 % above 2.4 MHz: 4.8 MHz has 50, 3.84 MHz
(high for 12 of 25) exactly 48, no margin. A microphone board powered or plugged in **later** needs the start again:
write register 0x02.

## Board interface, i5

`scripts/pins.py --board i5 [--phy 0|1]`. All LVCMOS33: **its microphones run at 3.3 V**.
Data lines and clocks on header P3, balls in `pins.py`. PHY 0 is used
by default. RXD and RX_CTL are delayed about 1 ns in the FPGA (`RX_DELAY`, see `top_i5.v`) and TXC
by the PHY. The LED (U16) is low when "on" (see "The PHY and the LED"). MDC is N5 and MDIO P5 (the
FPGA's pull-up on), one pair for both PHYs.

## Board interface, small board

`scripts/pins.py --board tile`. Oscillator, PHY, flash and LED are on the array's balls.

| Bank | VCCIO | Signals (standard: balls used) |
|---|---|---|
| 0 | 1.8 V | `pdm_d` 8 (LVCMOS18) |
| 1 | 1.8 V | `pdm_clk` 2 (LVCMOS18); `pdm_d` 8 (LVCMOS18) |
| 2 | 2.5 V | `phy_mdc` C14 (LVCMOS25); `phy_mdio` B15 (LVCMOS25); `phy_rst_n` D14 (LVCMOS25); `rgmii_rx_ctl` H15 (LVCMOS25); `rgmii_rxc` K16 (LVCMOS25); `rgmii_rxd` 4 (LVCMOS25); `rgmii_tx_ctl` E16 (LVCMOS25); `rgmii_txc` E15 (LVCMOS25); `rgmii_txd` 4 (LVCMOS25) |
| 3 | 3.3 V | `clk125` L16 (LVCMOS33); `clk_osc` P11 (LVCMOS33); `led` R16 (LVCMOS33); `uart_rx` T13 (LVCMOS33); `uart_tx` R12 (LVCMOS33) |
| 6 | 1.8 V | nothing |
| 7 | 1.8 V | `ulpi_clk` J1 (LVCMOS18); `ulpi_d` 8 (LVCMOS18); `ulpi_dir` K1 (LVCMOS18); `ulpi_nxt` J2 (LVCMOS18); `ulpi_rst_n` K3 (LVCMOS18); `ulpi_stp` K2 (LVCMOS18) |
| 8 | 3.3 V | configuration: SPI flash and JTAG, 3.3 V; `car_on` R7 (LVCMOS33); `dbg` 2 (LVCMOS33); `usb_vbus` T6 (LVCMOS33) |

- Port `pdm_d[i]` is line `i` of `../docs/array-32.csv`; channel `2i` its microphone with select 1. `pdm_clk[0]`
  clocks lines 0-7, `pdm_clk[1]` 8-15: the two sampling groups. The host has the file for `--mics 32`.
- **`USB_VBUS` and `CAR_ON` have no pull** (`PULLMODE=NONE`): one inside would shift their dividers.
- `DBG0` (bit 20 of the time stamps' counter: it rises every 21.8 ms, at stamps of `(2n + 1) x 2^20`) and `DBG1` (as the LED) are driven only
  while `CAR_ON` is high.
- `UART_TX` sends back what comes in at `UART_RX`, to try the pins. Nothing else uses them.
- The USB3320 is **in reset** until "Data" is plugged or register 0x41 lets it go. Then its registers can be read and written
  (0x42; for trying only: it writes 0x04 and 0x0A itself), and it tells the state of D+ and D-.
- Its clock pin and bus are pulled down in the FPGA: high on `CLKOUT` at the end of reset would make it wait for a
  clock from us. It holds its outputs only 1.0 ns, an I/O register wants up to 3.3: all come through 3.2 ns of
  `DELAYG`. nextpnr looks at neither; `build.py` adds up both directions (`ulpi_margins`).
- **PHY off** (register 0x40): over MDIO, register 0 bit 11, only while "Data" is plugged. **Pulling that plug
  always brings the network back**; without it the board could not be reached. Off by itself: after 11 s without a link,
  if bits 1 and 2 are set. While it is off its 125 MHz may stand, and a network cable plugged in is
  not noticed. The LED blinks as for "no link".

First steps on the board: 1. LED and network as below. 2. The USB chip and the
socket "Data": "First steps with USB on the board", at the end.

## Board interface, array

One table maps positions to channels, made by `scripts/wiring.py` from the positions (numpy,
scipy): columns `clock`, `line`, `select` of `../docs/array-208.csv`, and per line buffer, output,
balls and estimated trace in `../docs/array-208-wiring.csv`. **Never edit them by hand**: change the
settings at the top of the script (FPGA place and turn, banks, balls fixed by the layout) and run it,
then the tests.

- Line = `8 x buffer + 2 x output + h`: 13 buffers (LMK1C1104), 8 lines and 16 microphones near each
  other on each; 4 outputs, 4 microphones each. The mic farther from the FPGA has SELECT = VDD.
- **Partial builds** (128, 96, 64): the gateware is built for that count and its constraints
  (`scripts/pins.py N`) connect port `pdm_d[i]` to the i-th fitted line in line order. All 13 clocks
  are driven. So the stream carries only fitted mics and raw PDM runs at 4.8 MHz up to 128, while
  lines are numbered by geometry alone. (Numbering the 128 build's lines first would stretch every
  buffer's patch; capturing all 208 costs 858 Mbit/s and raw at 4.8 MHz.)
- Channels `2i`, `2i+1` = SELECT VDD (drives after the rising edge, read while CLK is high) and GND
  of port `i`'s line. Knowles SPH0655LM4H-1, Table 7.
- Sampling group `g` is ports `8g` to `8g+7`: one buffer's lines at 208; 3 or 4 buffers' in partial
  builds.
- Unfitted lines are not read. Keep their pull footprints; what the bitstream leaves on an unused
  ball was not checked.

### Banks and their supplies

| Bank | VCCIO | Signals (standard: balls used) |
|---|---|---|
| 0 | 1.8 V | `pdm_clk` 4 (LVCMOS18); `pdm_d` 20 (LVCMOS18) |
| 1 | 1.8 V | `pdm_clk` 3 (LVCMOS18); `pdm_d` 28 (LVCMOS18) |
| 2 | 2.5 V | `phy_mdc` C14 (LVCMOS25); `phy_mdio` B15 (LVCMOS25); `phy_rst_n` D14 (LVCMOS25); `rgmii_rx_ctl` H15 (LVCMOS25); `rgmii_rxc` K16 (LVCMOS25); `rgmii_rxd` 4 (LVCMOS25); `rgmii_tx_ctl` E16 (LVCMOS25); `rgmii_txc` E15 (LVCMOS25); `rgmii_txd` 4 (LVCMOS25) |
| 3 | 3.3 V | `car_on` M16 (LVCMOS33); `clk125` L16 (LVCMOS33); `clk_osc` P11 (LVCMOS33); `dbg` N16 (LVCMOS33); `led` R16 (LVCMOS33); `uart_rx` T13 (LVCMOS33); `uart_tx` R12 (LVCMOS33) |
| 6 | 1.8 V | `pdm_clk` 2 (LVCMOS18); `pdm_d` 29 (LVCMOS18) |
| 7 | 1.8 V | `pdm_clk` 4 (LVCMOS18); `pdm_d` 27 (LVCMOS18) |
| 8 | 3.3 V | configuration: SPI flash and JTAG, 3.3 V; `dbg` R6 (LVCMOS33) |

VCCAUX is 2.5 V. The table is `pins.py --table`; `pins.py` refuses a signal whose I/O standard is not
its bank's voltage (nextpnr and ecppack do not check), and `run.py channels` compares this copy.
**The left and right banks (2, 3, 6, 7) conduct when an input is above their supply.**

- **Bank 3 is at 3.3 V for the clocks.** The 24 MHz oscillator is a 3.3 V part, on a PLL input. The
  PHY's 125 MHz `CLKOUT` is not an RGMII pad, and by the RTL8211F datasheet's power table everything
  else is on 3.3 V (**my reading**: it gives no level for `CLKOUT`). A 3.3 V input reads it either
  way; it must not move to bank 2.
- Data lines: **no pull** on fitted ones, the line must hold its level between drivers. Clocks go to
  **non-inverting** buffers.
- RGMII at 2.5 V: the PHY's `DVDD_RG` on the same rail, strapped for an external supply; it adds both
  clock delays. RXD and RX_CTL also pass a delay in the FPGA (`RX_DELAY`, `io_ecp5.v`): without it
  the I/O registers need 3.0 ns of hold, and the PHY gives 1.2. Neither simulation nor place and route
  would notice. `PHYRSTB` is a 3.3 V input of the PHY and reads 2.5 V.
- MDC C14, MDIO B15 (the board's 1.5 k pull-up): see "The PHY and the LED".
- No I2C or host SPI. Trace lengths and what they do to the timing: `FIT.md`.

## The PHY and the LED

**MDIO** (`mdio.v`): MDC 1.5 MHz. Every 175 ms registers 1, 4, 5, 9 and 10 are read: standard
ones, so the RTL8211FD and the i5's B50612D alike. A PHY answers if it pulls the turnaround bit
low; no answer reads as "no PHY, no link", never as a link. The array board's PHY is at address 1
(straps); the i5's addresses are **in none of our sources**: until one PHY has answered, all 32
addresses are tried. On the i5 the first may be the other port's: set it with register 0x32. MDIO
decides nothing about the stream.

**Below gigabit** nothing is streamed. The gateware has no 10 or 100 Mbit/s mode (208 and 128
microphones would not fit 100 Mbit/s anyway): it measures RXC, 25 MHz at 100 Mbit/s, and holds the
stream until it is 125 MHz again. It cannot receive control packets or send status at that speed, so
**the host learns it from its own network card** (`/sys/class/net/*/speed`) and the board from the
LED. A packet in the host therefore always reports gigabit.

| LED | State |
|---|---|
| on | streaming, by network or USB |
| off | gigabit link, or the PHY not yet polled; not asked to stream |
| fast blink, 6 Hz | the PHY does not answer on MDIO, and nothing streams |
| slow blink, 0.7 Hz | the PHY says: no link |
| bursts of fast blinks | RXC is not 125 MHz: a 10 or 100 Mbit/s link |

A blank or unclocked FPGA leaves it dark. The blink rates are not simulated.

**A register**: `whisper_rx.py --mdio 1` reads, `--mdio 9=0x0200` writes, at the polled address;
`--phy-address N` changes that. Both need a working gigabit link: without one the LED is all there
is. A page other than 0 (RTL8211F: register 31) makes the poll read that page: set it back.

## Sampling point

Per group, in half periods of 96 MHz (hc, 5.2 ns) after the clock edge: the rising-edge mics this
long after the rising edge, their partners the same time after the falling edge.

- Default 23 (120 ns). Accepted 10 to 23 at 4.8 MHz, 10 to 27 at 3.84; other values are clamped,
  so that a setting cannot move far enough to read the partner.
- These are times at the I/O registers. At the pins the sample is earlier by the FPGA's
  clock-to-output plus input delay: a few ns, not modelled.
- Simulated with a 100 ns mic and 14 ns round trip, only 23 and later read correctly; a fast mic
  reads correctly from 10. Sweep it at bring-up (`--offset`) on raw data.

## Network

FPGA: `192.168.77.2`, MAC `02:57:43:00:00:01`, UDP port 5000. No ARP, no ping. Give the host
`192.168.77.1/24` and raise `net.core.rmem_max`. The stream goes to the sender (MAC, IP, port) of the
last valid control packet. Control is accepted by port and payload alone, so broadcast works. There
is no authentication: keep it on its own link.

## Control packet

6 bytes of UDP payload, little-endian: `"WC"`, u16 address, u16 value. No reply; read back from the
status fields of the stream.

| Address | Value |
|---|---|
| 0x00 | bit 0 stream on; bit 1 raw PDM (above 128 mics forces 3.84 MHz); bit 2 PDM 3.84 MHz; bits 6:4 gain (x 2^n) |
| 0x01 | any: clear the dropped-packet, lost-link and idle-error counters |
| 0x02 | any: run the microphone start-up again (60 ms) |
| 0x10 + g | sampling point of group `g`, hc |
| 0x30 | the data of the next MDIO write |
| 0x31 | MDIO access: bit 15 write, bits 12:8 PHY address, bits 4:0 register |
| 0x32 | PHY address to poll, bits 4:0 |
| 0x40 | small board, PHY's power and the stream's way: bit 0 PHY off now; bit 1 off by itself when there is no link and bit 2 is set; bit 2 the stream goes over USB instead of the network; bit 3 with bit 2: over both. Default 0; all only while "Data" is plugged, and 0 again when its host is gone |
| 0x41 | small board: bit 0 lets the USB3320 out of reset without a plug too; bit 1 hides the board from a USB host (and holds the chip in reset, without bit 0) |
| 0x42 | small board, one access to a USB3320 register: bit 15 write, bits 13:8 address (not 0x2F), bits 7:0 data. Ignored in reset and while one runs |
| 0x43 | small board: bit 0 sends a counter over USB while the stream does not go there |

A change of rate or format restarts capture and filters.

## Stream packets

26-byte header, little-endian, then the records.

| Offset | Type | Field |
|---|---|---|
| 0 | 2 bytes | `"WC"` |
| 2 | u8 | version, 1 |
| 3 | u8 | format: 0 PCM, 1 raw PDM |
| 4 | u16 | channels (`N_MICS`) |
| 6 | u16 | records in this packet |
| 8 | u32 | sequence number; a gap is lost packets |
| 12 | u48 | time of the first record, 96 MHz ticks since reset |
| 18 | u16 | bits 2:0 gain, bit 8 PDM at 3.84 MHz, bit 9 packets were dropped before this one |
| 20 | u16 | number of bad microphones |
| 22 | u16 | status address (one per packet, 0 to 63 in turn) |
| 24 | u16 | status value |

| Status address | Value |
|---|---|
| 0 | control register |
| 1 | `N_MICS` |
| 2 | packets dropped in the FPGA |
| 3 | number of bad microphones |
| 16 + g | sampling point of group `g` in use (after clamping) |
| 32 + w | bad microphones `16w` to `16w+15`, bit 0 first |
| 48 | PHY: bit 0 answers, bit 1 link, bits 3:2 speed (0 10M, 1 100M, 2 1000M, 3 not negotiated), bit 4 full duplex, bit 5 RXC at 125 MHz, bits 12:8 its address |
| 49 | times the link was lost since reset or 0x01 |
| 50 | idle errors counted by the PHY's 1000BASE-T receiver (register 10), summed; 0x01 clears |
| 51 | last finished MDIO access: bit 15 write, bit 14 answered (reads), bit 13 toggles with each, bits 12:8 PHY, 4:0 register |
| 52 | what it read |
| 56 | small board: bit 0 "Data" is plugged, bit 1 the carrier feeds, bit 2 PHY told to be off, bit 3 USB3320 out of reset, bit 4 access running, bit 5 a USB host has configured the board, bit 6 at high speed, bit 7 suspended, bit 8 the stream goes over USB |
| 57 | last finished USB3320 access: bit 15 write, bit 14 toggles with each, bits 13:8 address, 7:0 what was read or written |
| 58 | USB3320: bits 7:0 its last RX CMD (1:0 D- D+, 3:2 VBUS, 3 is valid, 6 ID), bits 15:8 how many got here, modulo 256 |
| 59 | periods of its 60 MHz / 8 in 65536 clocks: 5120 |
| 60 | most packets of 32 that waited for the USB host, since the stream's start or 0x01 |

**PCM**: a record is one sample of every channel, i16, channel 0 first; 400 ticks apart. Full-scale PDM is
+-32768 at gain 0. Records per packet: 3 at 208 mics, 5 at 128, 11 at 64, 22 at 32.

**Raw**: a record is one PDM period of every mic, one bit each in `ceil(N_MICS/16)` u16 words, mic
`m` in bit `m % 16` of word `m / 16`; 20 ticks apart at 4.8 MHz, 25 at 3.84. Records per packet:
54 at 208 mics, 88 at 128, 177 at 64, 355 at 32.

## What a receiver must keep up with

| Stream | Packets/s | UDP payload, bytes | On the wire, Mbit/s |
|---|---|---|---|
| PCM, 208 mics | 80,000 | 1274 | 858 |
| Raw, 208 mics, 3.84 MHz | 71,100 | 1430 | 851 |
| Raw, 128 mics, 4.8 MHz | 54,500 | 1434 | 661 |
| PCM, 32 mics | 10,900 | 1434 | 129 |
| Raw, 32 mics, 4.8 MHz | 13,500 | 1446 | 164 |

By network the FPGA sends evenly, holds 4 packets and never resends. Linux's default receive buffer (212,992
bytes) is one or two milliseconds of the 208 stream: a receiver stalled for longer loses packets.
Raise `net.core.rmem_max`, or spread the stream over several sockets as `host/` does.

Measured on loopback, `wcam play` as the sender, on a heavily loaded machine (load 30, 16 cores) with
the default limit:

- 208 PCM rate: `whisper_rx.py` (one socket) lost 10-30 %; `wcam record` (16 sockets) lost 0 to 21
  of 400,000 packets.
- 32 PCM rate: `whisper_rx.py` lost 0 to 1 %.

Not measured over a real network card. `whisper_rx.py` is a bring-up tool for the tile, not a
receiver for 208.

**Time**: a sample holds the sound of 54.15 us before its stamp (55.4 at 3.84 MHz): the filters'
group delay, 53.85 us (55.08), and 28 ticks of pipeline, the newest PDM period of its window having
begun that long before the stamp. Stamps and recordings keep this; the host takes it off where it
turns them into its own time (`host/src/engine/timebase.h`; it could not be done here, the host
measures its clock against the stamps). `run.py pulse` checks both ends. Mic `2i+1` is sampled half a
PDM period after mic `2i` (104 ns; 125 ns at 3.84): correct it in the steering weights.

**Bad microphone**: over 17 ms its bit never changed, or never differed from its partner's. A dead
mic leaves the line holding the partner's bit, so **both** mics of its pair are flagged; so are both
on a stuck or shorted line. Updated every 17 ms, valid after the first.

## USB device

The small board's socket "Data" (`usb/device.py`, `rtl/ulpi.v`, `rtl/usb_source.v`). **Simulated against our model of a host and of the
USB3320, never on hardware.** The device is LUNA's ([luna-usb](https://github.com/greatscottgadgets/luna), BSD-3-Clause), described in
Amaranth; the Verilog made from it, `rtl/usb_device.v`, is in git, so building and simulating need no packages. To change it:

```
uv sync --inexact --group usb                 # in the repository, once: luna-usb, usb-protocol, amaranth and what they need
.venv/bin/python gateware/usb/device.py       # writes rtl/usb_device.v; --check compares, and so does `run.py usbmade`
```

**What a host sees**: 1209:0001 "Whisper Cam, small board, 32 microphones", high speed, 500 mA, one vendor interface with one endpoint.
**The number is not ours**: it is the one [pid.codes](https://pid.codes) keeps for tests, and no board may be given away with it. Ours is still
to be chosen: a free one from pid.codes (open hardware qualifies), the OpenMoko list, or a bought one. It stands in `usb/device.py`,
`../host/src/engine/usb.cpp` and `../host/udev/60-whisper-cam.rules`. Windows takes its own WinUSB, without a driver of ours, by the Microsoft OS 1.0 descriptors
(untried on a Windows).

| Way | What |
|---|---|
| Bulk IN 0x81, 512 bytes | the stream packets above, byte for byte; each ends in a short USB packet, so **one packet is one transfer** |
| Vendor request 0x40, number 1, `wValue` = value, `wIndex` = address, no data | a control write; same registers as by network |
| The same endpoint after 0x43 = 1, stream off | a counter: transfers of 4095 u32, each one more than the last |

- **Who streams**: the network, until bit 2 of 0x40 sends the stream to USB instead; both at once only with bit 3 too. Each way has its own sequence
  numbers, its own count of dropped packets (status 2) and its own ring of packets. By USB the numbers begin at 0 with every start.
- **The host's order**: 0x00 = 0; 0x40 = 5 (stream to USB, network chip off); fetch; 0x00 = 1. The first transfer may be the rest of an old packet,
  too short: throw it away.
- **Ring for USB**: 32 packets in 32 block RAM, **2.9 ms of PCM, 2.4 ms of raw**. A host that stays away longer loses whole packets, which are counted
  and told as on the network. Status 60 says how full it ever was: watch it on real hosts.
- **Plugged in**: the USB3320 comes out of reset and the board shows itself. **Pulled, deconfigured or reset by the host**: a stream that
  went to USB stops, 0x40 becomes 0 and the network chip wakes. A program that only dies leaves things as they are; its next start sets them.
- **Sleep of the host** (suspend): the stream stops and begins again with number 0. **The board does not save current then**: it goes on taking some
  0.25 A where the standard allows 2.5 mA. Hosts seldom enforce that, but it is a breach.
- **Current**: 500 mA are asked for; calculated 0.26 typical, 0.40 peak with the network chip off ([small-board.md](../docs/boards/small-board.md),
  "Supply"). Before a program has written 0x40 the network chip is awake, and before the host has configured the board the standard allows
  only 100 mA. A USB-C socket gives 500 from the start.
- **At full speed** (12 Mbit/s: an old hub, a bad cable) the board answers but sends nothing: the host sees the speed and says so.

Changed about LUNA, in `usb/device.py`: an endpoint hears only ACKs to its own packets (LUNA gives every ACK to all, so one for the sound
could end a request half done); the DATA0/1 toggle and old data go at each configuration. The bus to the chip is ours: LUNA's own has no
registers in the I/O cells, and the set-up at the chip would not hold.

What the tests `usb`, `usbraw`, `usbnoise`, `usbplug`, `usbtest` show: enumeration with chirp as Linux does it and Windows' questions; answers after
at most 9 clocks of the 14 that ULPI allows; every sample equal to the model while the host stops 12 times for 0.5 ms and once for 2.5; raw PDM; by both ways;
one USB packet in 50 spoilt, in either direction; a stop of 5 ms (24 packets lost, all counted); suspend; the plug pulled and put in again;
390 Mbit/s by the counter. The host model sends up to 13 packets in a microframe.

### First steps with USB on the board

Each step tries one thing more. Do the steps of "Board interface, small board" first, by network.

| Step | Do | See | If not |
|---|---|---|---|
| 1 | by network, "Data" still empty: `whisper_rx.py --write 0x41=3 0x42=0` | `USB chip: 60.00 MHz, register 0x00 read: 0x24` | solder of U33, `1V8_USB`, `ULPI_RESETB`, the 24 MHz |
| 2 | `--write 0x41=3 0x42=0x96A5 0x42=0x1600`, other values than A5 too | `register 0x16 read: 0xa5` | timing or a line of the ULPI bus |
| 3 | `--write 0x41=0`, then plug "Data" into a PC | `sudo dmesg`: "new high-speed USB device"; `lsusb -d 1209:0001 -v`: the name | "full-speed": the chirp failed; nothing: D+ and D-, the other side of the plug |
| 4 | `lsusb -t` | `480M` beside it | another cable, a socket at the PC itself |
| 5 | udev rule (`../host/udev`), then `wcam usb --seconds 20` | counter above 300 Mbit/s, **0 errors** | errors: the ULPI bus or the FPGA's timing, not the microphones |
| 6 | its last lines | sound: 5400 packets in 0.5 s, 0 lost, few of 32 waited, 0 microphones bad | |
| 7 | `wcam live --usb --mics 32 --seconds 60`, then `wcam view --usb --mics 32` | lost 0; the map follows a source | |
| 8 | a meter in the cable: awake, streaming, network chip off | 0.26 A, below 0.5 always | not at a phone before this is right |
| 9 | pull and plug while it runs; the PC asleep and awake; other PCs, hubs, a phone | it goes on by itself | |
