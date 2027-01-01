# Does the capture gateware fit one ECP5-25F?

Written 2026-12-24. Synthesis, place and route with the open tools (OSS CAD Suite 2026-12-23:
Yosys, nextpnr) for the LFE5U-25F, and simulation in Verilator. **Nothing has run on hardware.**
Gateware and its interfaces: `README.md`. Tag **[C]**: calculated.

## Result

**Yes: 208 microphones fit, with room to spare.** 23 % of the logic, half the block RAM and half
the multipliers, 133 of 197 I/O (LFE5U-25F-7BG256). All clocks are met on every placement seed
tried, with 10 % to spare in the tightest one. The LFE5U-45F is not needed.

The estimate in `architecture-options.md` (3.1) was 12-13k LUT, 30 block RAM, 7-14 multipliers:
about right for RAM and multipliers, twice too high for logic.

| Microphones | 208 | 128 | 96 | 64 | LFE5U-25F |
|---|---|---|---|---|---|
| LUTs, with carry and LUT RAM | 5,631 | 4,302 | 3,898 | 3,456 | 24,288 |
| Flip-flops | 5,686 | 4,516 | 4,149 | 3,740 | 24,288 |
| Block RAM, 18 kbit | 28 | 22 | 20 | 18 | 56 |
| 18 x 18 multipliers | 14 | 8 | 6 | 4 | 28 |
| I/O | 133 | 93 | 77 | 61 | 197 |
| PLLs | 1 | 1 | 1 | 1 | 2 |
| 96 MHz clock: fmax over 4 seeds, MHz | 115-125 | 116-126 | 125-127 | 126-128 | - |
| 125 MHz transmit | 138-163 | 144-155 | 142-160 | 141-154 | - |
| 125 MHz receive | 147-160 | 162-169 | 178-186 | 169-190 | - |

Placed on the balls of the channel table (`array-208-wiring.csv`), not on arbitrary ones.

Not in the numbers: host SPI and I2C (not in the design), and the MDIO poller, link-speed check and
LED codes added since: at 208 they cost 383 LUT, 256 flip-flops and 2 I/O (on the i5 385 and 256), and
all clocks are still met: 116-120 MHz at 96, 147 and more at 125 (2 seeds); i5 106-107 and 129-132.

The link at 208 mics **[C]**: 799 Mbit/s of samples, 858 Mbit/s on the wire with all headers; raw
PDM at 3.84 MHz is 851.

## The array board's traces and the PDM timing

Lengths **[C]** from the table's geometry, straight lines x 1.2 (**assumed**), 6.7 ps and 0.11 pF
per mm (**assumed**). FPGA centre 82 mm below the array's, outside the 66 mm disc, so the board is
some 170 mm tall. No routing has been tried: lines from the top pass the camera hole and must go
round it.

| Trace | mm |
|---|---|
| FPGA to clock buffer | 40-163 |
| Buffer output through its 4 mics | 24-54 |
| Data line, FPGA through both mics | 29-177 |
| Clock and data, round trip per mic | 81-380, so **0.5-2.5 ns** |

Loads: clock net 66 pF at most, data line 82 pF (the SPH0655's limit is 110). No length matching.

**At 4.8 MHz, worst-case SPH0655.** A bit is surely valid from 100 ns after its clock edge until
5 ns (hold) after the next one: **9 ns at 50 % duty**, 5 ns at 48 %. Round trip through FPGA out,
buffer (LMK1C1104 at 1.8 V: 1.5-3 ns, part to part 0.9 ns), traces and FPGA in: about 5-10 ns
(**estimate**; 1.8 V I/O delays not included). The FPGA samples in steps of 5.2 ns, one setting per
8 lines.

| Sampling group | Spread of traces + buffers | Left of 9 ns | A step inside? |
|---|---|---|---|
| 208 build: one buffer | 0.54 ns | 8.4 ns | always |
| 128 build: up to 3 buffers | 1.5 + 0.9 ns | 6.6 ns | always, 1.4 ns spare |
| One setting for the whole board | 2.0 + 0.9 ns | 6.1 ns | 0.9 ns spare: scan per group anyway |

- So it closes **if each group's setting is scanned at bring-up** and the clock stays at 50 %. At
  48 % nothing is guaranteed: 5 ns is less than a step. The buffer's datasheet gives 45-55 % output
  duty, measured at 156 MHz; taken as 0.3 ns of pulse skew here (**my reading**).
- In practice the window is likely much wider: the next mic starts driving 18 ns after the edge at
  the earliest and an undriven line holds its level. Not guaranteed by the datasheet; scope it.
- The default setting (23 = 120 ns) is inside the guaranteed 9 ns only if the round trip is over
  11 ns. Do not trust it on the real board without the scan.
- 3.84 MHz has 30 ns and no such question.

## The small board (`hardware/tile`), 32 microphones

`top_tile`, placed on the balls of the board as drawn (`gateware/scripts/check_board.py` compares them with its copper).
6,455 LUTs (27 %), 5,313 flip-flops (22 %), **50 of 56 block RAM** (32 of them the ring for USB), 2 multipliers, 55 I/O, 1 PLL. The USB
device with its ring takes some 2,800 LUTs of it.

| MHz, 8 seeds | needed | Speed 7 (fitted) | Speed 6 (cheaper) |
|---|---|---|---|
| Processing | 96 | 118-129 | 105-110 |
| Transmit | 125 | 148-164 | 136-147 |
| Receive | 125 | 150-169 | 132-149 |
| USB, ULPI | 60 | 82-86 | 68-72 |

- **At speed 6 take a bitstream from a seed that meets all clocks** (`build.py` lists them). The tight way is block RAM to the register after
  it, 5.8 ns of the 8 being the block RAM itself.
- **ULPI at the pins**, worst case **[C]** (`build.py`, `ulpi_margins`: fabric from nextpnr, the clock's way in from the ECP5 datasheet, table 3.22;
  USB3320C table 4-3): set-up at the USB3320 2.3 ns to spare at speed 7, 1.4 at speed 6; set-up in the FPGA 5.4 and 4.7; hold 1.2 and 0.9.
  **Hold holds only by the inputs' `DELAYG`** of 3.2 ns: the chip keeps its outputs for 1.0 ns, a register in the I/O cell wants 3.0 to 3.3.
- In simulation: every sample equals the filters' model (PCM, raw); registers of a model of the USB3320 through the network; the ULPI
  block alone, 520,000 accesses while the chip takes the bus at any moment; PHY off and on; `DBG` driven only while the carrier feeds;
  a source of 40 kHz found within 0.2 degrees, from the ports as drawn to the host's positions.
  USB: [README.md](README.md), "USB device".

## 32 microphones on a Colorlight i5

`top_i5`, LFE5U-25F-6BG381C (**speed grade 6**): 3,011 LUTs, 3,349 flip-flops, 16 block RAM, 2
multipliers, 33 I/O, both PLLs.

| fmax, MHz | PHY 0, 12 seeds | PHY 1, 4 seeds |
|---|---|---|
| 96 MHz clock | 105-113 | 109-113 |
| 125 MHz (RXC, both directions) | 131-140 | 129-138 |

The margin at 125 MHz is 3 to 12 %. The slower grade needed pipelining after block RAM outputs: at
first one seed of 4 missed.

**1.8 V microphones do not connect directly.** Lattice FPGA-TN-02032-1.3, Table 4.2: a bank at
VCCIO 3.3 V takes 1.2, 2.5 and 3.3 V inputs, not 1.8 V, and LVCMOS18 high would need 0.65 VCCIO =
2.15 V (FPGA-DS-02012, Table 3.12). All banks of the i5 are at 3.3 V. **So the tile's microphones
run at 3.3 V.** nextpnr and ecppack accept an LVCMOS18 input beside LVCMOS33 outputs without a
word, so a build proves nothing here. LVCMOS12 (fixed threshold) is allowed there and might read
1.8 V signals: untried.

## Filters

Two FIRs: 48 taps on the 1-bit stream down to 480 kS/s (table lookups, no multipliers), then 48
taps, symmetric, down to 240 kS/s. The second also **corrects the droop** of the first (+0.05,
-0.04 and -0.29 dB at 40, 80 and 100 kHz at 4.8 MHz). The microphone's own response is left to the
host.

Pass band 0-100 kHz: within +-0.01 dB at either PDM clock. Group delay 53.85 us (55.08 at 3.84).

| dB | | 40 kHz | 80 kHz | 100 kHz |
|---|---|---|---|---|
| Response, 4.8 MHz | computed | +0.005 | +0.004 | -0.009 |
| | simulated | +0.005 | +0.003 | -0.009 |
| Response, 3.84 MHz | computed | +0.005 | +0.004 | -0.009 |
| | simulated | +0.005 | +0.004 | -0.009 |
| Strongest alias landing there, 4.8 MHz | computed | -73.5 | -74.5 | -72.4 |
| | simulated | -73.6 | -75.0 | -75.8 (1) |
| Strongest alias landing there, 3.84 MHz | computed | -79.3 | -79.4 | -78.0 |
| | simulated | -78.5 | -78.6 | -76.4 (1) |

(1) At or near the simulation's own noise floor there: a bound more than a measurement.

Worst alias anywhere in 0-100 kHz: -72.5 dB at 4.8 MHz (from 860 kHz), -77.0 dB at 3.84.

**Word lengths.** Stage 1 cannot overflow (its table sum bounds it) and rounds to 17 bits; stage 2
accumulates in full and rounds once to 16, after the gain, saturating. The 16-bit rounding is
-101 dBFS. The microphone's datasheet noise, -145 dBFS/Hz up to 20 kHz, would be -95 dBFS over
100 kHz if flat, so rounding would add about 1 dB at gain 0 and 0.25 dB at gain 1 **[C]**. Real
ultrasonic noise is probably higher and hides it. No high-pass: the mic's DC offset stays.

## What was checked in simulation

The whole design from the pins, with control packets in over RGMII and UDP frames out. The
microphone model follows Table 7 of the datasheet, not the RTL: two mics drive one line, with
clock-out, buffer and data delays, and drive and settling times after each edge.

| Check | Result |
|---|---|
| 208, 128, 100, 64 mics, both PDM clocks; 32 on the i5's and the small board's top | every sample of every mic equals an integer model of the filters |
| Which mic is which | partners carry different tones; with the pair exchanged in the RTL the tests fail |
| Phase between channels | one common delay; residue under 0.003 deg |
| Noise to 100 kHz | same as in the input bit streams, within 0.1 dB |
| Frames | FCS, IP and UDP headers; sequence without gaps; timestamps contiguous and tied to the PDM period |
| Raw mode | 32, 100 and 128 mics at 4.8 MHz, 208 at 3.84: bit for bit |
| Microphone start-up | 2.4 MHz after reset and on request, no pulse under 100 ns, no packets during it (run with 300 periods, not 144,000) |
| Saturation | gain 16 on tones at a quarter of full scale: clips as the model does |
| Stuck and dead lines | injected faults reported; corrupt control frame ignored |
| Sampling point | see below; no setting reads the partner |

The test's own sigma-delta modulator sets the noise floor, -60 dBFS to 100 kHz at 4.8 MHz, far
above a real mic's. So noise below that rests on the arithmetic, not on the FFT.

Sampling point (hc = 5.2 ns after the edge, 23 by default), mics of 64 read wrongly:

| Simulated mics | 10-21 | 22 | 23 and later |
|---|---|---|---|
| Fast: 25 ns to valid, 3 ns round trip | 0 | 0 | 0 (at 3.84 MHz, 9 at the last setting) |
| Slow: 100 ns (datasheet maximum), 14 ns round trip | 64 | 22 | 0 |

**The margin for a worst-case mic is thin**, as `architecture-options.md` (7.2) says. At 4.8 MHz
the default is also the last setting allowed, and it leaves about 5 ns beyond a 14 ns round trip.

## Predictions and outcomes

| Question | Would confirm | Would refute | Outcome |
|---|---|---|---|
| Fits, as estimated at half the chip | under 100 % of each resource | anything over | confirmed, with less logic |
| Meets timing | every seed at 96 and 125 MHz | any seed below | confirmed, after pipelining: at first 84 and 93 MHz, later 2 of 8 seeds at 95 |
| The i5 top meets timing at speed 6 | every seed | any seed below | confirmed, after more pipelining |
| Filters as designed | simulated within 0.01 dB of computed | more | confirmed |

## Not tested

- **Silicon.** The I/O cells and the PLL are behavioural models (`gateware/sim/ecp5_sim.v`). The
  latency of the input DDR cell was not confirmed against Lattice's documentation; one clock of
  difference moves the sampling point by 10.4 ns. Scan the sampling point first at bring-up.
- **I/O timing.** nextpnr has no input or output delay constraints. Every PDM and RGMII signal is
  registered in its I/O cell (the build checks the count), but pad delays are not analysed. RGMII
  receive was checked by hand against the ECP5 datasheet (table 3.22), and needed `RX_DELAY`.
  Crossings between the three clocks are not analysed either.
- **The PHY**: RGMII with a real part and its delay straps; MDIO, which has only met a model
  (`gateware/sim/tb.cpp`); where the i5's PHYs answer on it.
- **Pins**: compared with both boards as drawn, not on one that is built. A moved ball needs a new place and route; 104
  inputs toggling on the 1.8 V banks have not been looked at.
- **ULPI and the PHY's power-down**: against models written from the datasheets (`sim/usb3320.h`, `sim/tb.cpp`). Whether the PHY's
  125 MHz stops in power-down the datasheet does not say; the model stops it.
- **The i5**: pins taken from published files, never on a module. Its transmit clock is the PHY's
  RXC, so it streams on a gigabit link only; with no link there is no clock there.
- A full link (packets dropped, the counter and its clear register), gains other than 0, 1 and 4.
- A receiver at 80,000 packets/s from a real network card (loopback only:
  `README.md`).
- Power; a build with Lattice's own tool; the LFE5U-45F.
