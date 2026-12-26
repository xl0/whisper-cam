# Array gateware: PDM capture, decimation, UDP

32 to 208 PDM microphones, two per data line, decimated to 240 kS/s 16 bit (or raw) and sent over
RGMII gigabit Ethernet, on an ECP5 LFE5U-25F. Two tops with the same core:

- `top`: the camera's array board, caBGA256 speed 7. The board is not drawn; pins are a first
  assignment.
- `top_i5`: Colorlight i5 v7.0 with the 32-microphone tile (`../docs/tile-requirements.md`).

Does it fit, and what is not tested: `../docs/fpga-fit.md`. It has run in simulation only.

Gateware (`rtl/`, `coef/`, `sim/ecp5_sim.v`): CERN-OHL-S-2.0. Scripts, host and testbench: MIT.
No code taken from other projects.

## Use

```
sh scripts/fetch-tools.sh        # pinned OSS CAD Suite into ../.local/tools, Linux x64, 0.7 GB
python3 sim/run.py               # all tests, 4 at a time, some minutes; numpy, scipy, g++
python3 scripts/build.py         # 208, 128, 64 mics x seeds 1-4: resources, clocks, bitstreams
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
| `rtl/io_ecp5.v` | resets, I/O cells; shared by the tops |
| `rtl/core.v` | registers, status, clock domain crossings, link speed, LED |
| `rtl/mdio.v` | the PHY's management port: poller, the host's register access |
| `rtl/pdm_capture.v` | PDM clock, sampling point |
| `rtl/decim_s1.v` | 48-tap FIR on the 1-bit streams to 480 kS/s; raw words; stuck-line detection |
| `rtl/decim_s2.v` | 48-tap symmetric FIR to 240 kS/s, droop correction, gain, saturation |
| `rtl/packetizer.v`, `eth_tx.v`, `eth_rx.v` | packet buffer, UDP out, control in |

Clocks: 96 MHz (PDM clock, all processing), transmit 125 MHz, RGMII RXC (control). PDM 4.8 MHz is
96/20; 3.84 MHz is 96/25 (high for 12 of the 25).

| Top | 96 MHz from | Transmit clock |
|---|---|---|
| `top` | 24 MHz oscillator, one PLL | 125 MHz from the PHY's CLKOUT |
| `top_i5` | 25 MHz oscillator, both PLLs (25 -> 120 -> 96) | RXC: **gigabit link only** |

## Microphone start-up

After reset the PDM clock runs at 2.4 MHz for 100 ms (`MIC_START` periods, 240000: the
microphones need 50 ms from their supply, which rises within 12), then at the
configured rate: the SPH0641LU4H datasheet forbids powering up into its ultrasonic clock. Nothing
is streamed until then. A microphone board powered or plugged in **later** needs the start again:
write register 0x02.

## Board interface, i5

`scripts/pins.py --board i5 [--phy 0|1]`. All LVCMOS33: **the tile's microphones run at 3.3 V**.
Data lines and clocks as in the table of `tile-requirements.md`, on header P3. PHY 0 is used
by default. RXD and RX_CTL are delayed about 1 ns in the FPGA (`RX_DELAY`, see `top_i5.v`) and TXC
by the PHY. The LED (U16) is low when "on" (see "The PHY and the LED"). MDC is N5 and MDIO P5 (the
FPGA's pull-up on), one pair for both PHYs.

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
| 3 | 3.3 V | `clk125` L16 (LVCMOS33); `clk_osc` P11 (LVCMOS33); `led` R16 (LVCMOS33) |
| 6 | 1.8 V | `pdm_clk` 2 (LVCMOS18); `pdm_d` 29 (LVCMOS18) |
| 7 | 1.8 V | `pdm_clk` 4 (LVCMOS18); `pdm_d` 27 (LVCMOS18) |
| 8 | 3.3 V | configuration: SPI flash and JTAG, 3.3 V |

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
- MDC F14, MDIO F15 (the board's 1.5 k pull-up): see "The PHY and the LED".
- No I2C or host SPI. Trace lengths and what they do to the timing: `../docs/fpga-fit.md`.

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
| on | streaming |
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

The FPGA sends evenly, holds 4 packets and never resends. Linux's default receive buffer (212,992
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
