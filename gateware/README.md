# Array gateware: PDM capture, decimation, UDP

32 to 208 PDM microphones, two per data line, decimated to 240 kS/s 16 bit (or raw) and sent over
RGMII gigabit Ethernet, on an ECP5 LFE5U-25F. Two tops with the same core:

- `top`: the camera's array board, caBGA256 speed 7. The board does not exist; pins are placeholders.
- `top_i5`: Colorlight i5 v7.0 with the 32-microphone tile (`../docs/tile-requirements.md`).

Does it fit, and what is not tested: `../docs/fpga-fit.md`. It has run in simulation only.

Gateware (`rtl/`, `coef/`, `sim/ecp5_sim.v`): CERN-OHL-S-2.0. Scripts, host and testbench: MIT.
No code taken from other projects.

## Use

```
sh scripts/fetch-tools.sh        # pinned OSS CAD Suite into ../.local/tools, Linux x64, 0.7 GB
python3 sim/run.py               # all tests, 4 at a time, 2 to 3 min, numpy
python3 scripts/build.py         # 208, 128, 64 mics x seeds 1-4: resources, clocks, bitstreams
python3 scripts/build.py --board i5            # 32 mics on the i5; --phy 1 for its other PHY
python3 scripts/filters.py       # redesign the filters: tables in coef/, computed response
python3 host/whisper_rx.py --seconds 5 --save samples.npy
```

The microphone count is the parameter `N_MICS` of the top (even, 32 to 208): `build.py --mics 96`.
Simulated: 32, 64, 100, 128, 208.

| Path | Contents |
|---|---|
| `rtl/top_ecp5.v`, `top_i5.v` | clocks of each board |
| `rtl/io_ecp5.v` | resets, I/O cells; shared by the tops |
| `rtl/core.v` | registers, status, clock domain crossings |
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

After reset the PDM clock runs at 2.4 MHz for 60 ms (`MIC_START` periods, 144000), then at the
configured rate: the SPH0641LU4H datasheet forbids powering up into its ultrasonic clock. Nothing
is streamed until then. A microphone board powered or plugged in **later** needs the start again:
write register 0x02.

## Board interface, i5

`scripts/pins.py --board i5 [--phy 0|1]`. All LVCMOS33: **the tile's microphones run at 3.3 V**.
Data lines and clocks as in the table of `tile-requirements.md`, on headers P3 and P4. PHY 0 is used
by default. RXD and RX_CTL are delayed 2 ns in the FPGA and TXC by the PHY, as LiteEth does on this
board. The LED (U16) is low while streaming.

## Board interface, array

`scripts/pins.py N_MICS` writes the constraints. The pin assignment is a **placeholder**.

| Signal | Count at 208 | Bank voltage | Notes |
|---|---|---|---|
| `pdm_d[i]` | 104 | 1.8 V | no pull: the line must hold its level between drivers |
| `pdm_clk[g]` | 13 | 1.8 V | one per 8 lines, to a **non-inverting** buffer (both boards) |
| RGMII, `phy_rst_n` | 13 | 2.5 V | the PHY adds both clock delays (straps) |
| `clk125`, `clk_osc`, `led` | 3 | 2.5 V | 125 MHz from the PHY; 24 MHz; LED on while streaming |

- Line `i` carries mics `2i` (SELECT = VDD: drives after the rising edge, read while CLK is high)
  and `2i+1` (SELECT = GND). Knowles SPH0655LM4H-1, Table 7.
- Lines `8g` to `8g+7` form group `g`, clocked by `pdm_clk[g]`.
- No MDIO, I2C or host SPI.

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
| 0x01 | any: clear the dropped-packet counter |
| 0x02 | any: run the microphone start-up again (60 ms) |
| 0x10 + g | sampling point of group `g`, hc |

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

**PCM**: a record is one sample of every mic, i16, mic 0 first; 400 ticks apart. Full-scale PDM is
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

**Time**: the newest PDM period in a sample's filter window began 28 ticks before the stamped time.
The filters' group delay, 53.85 us (55.08 at 3.84 MHz), comes on top. Mic `2i+1` is sampled half a
PDM period after mic `2i` (104 ns; 125 ns at 3.84): correct it in the steering weights.

**Bad microphone**: over 17 ms its bit never changed, or never differed from its partner's. A dead
mic leaves the line holding the partner's bit, so **both** mics of its pair are flagged; so are both
on a stuck or shorted line. Updated every 17 ms, valid after the first.
