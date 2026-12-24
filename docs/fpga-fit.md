# Does the capture gateware fit one ECP5-25F?

Written 2026-12-24. Synthesis, place and route with the open tools (OSS CAD Suite 2026-12-23:
Yosys, nextpnr) for the LFE5U-25F, and simulation in Verilator. **Nothing has run on hardware.**
Gateware and its interfaces: `../gateware/README.md`. Tag **[C]**: calculated.

## Result

**Yes: 208 microphones fit, with room to spare.** 23 % of the logic, half the block RAM and half
the multipliers, 133 of 197 I/O (LFE5U-25F-7BG256). All clocks are met on 8 of 8 placement seeds,
with 15 % to spare in the tightest one. The LFE5U-45F is not needed.

The estimate in `architecture-options.md` (3.1) was 12-13k LUT, 30 block RAM, 7-14 multipliers:
about right for RAM and multipliers, twice too high for logic.

| Microphones | 208 | 128 | 64 | LFE5U-25F |
|---|---|---|---|---|
| LUTs, with carry and LUT RAM | 5,631 | 4,324 | 3,449 | 24,288 |
| Flip-flops | 5,686 | 4,516 | 3,740 | 24,288 |
| Block RAM, 18 kbit | 28 | 22 | 18 | 56 |
| 18 x 18 multipliers | 14 | 8 | 4 | 28 |
| I/O | 133 | 88 | 52 | 197 |
| PLLs | 1 | 1 | 1 | 2 |
| 96 MHz clock: fmax over 8 seeds, MHz | 121-125 | 117-127 | 124-129 | - |
| 125 MHz transmit | 151-161 | 145-163 | 143-155 | - |
| 125 MHz receive | 171-189 | 158-184 | 163-180 | - |

Not in the design, so not in the numbers: MDIO, host SPI, I2C.

The link at 208 mics **[C]**: 799 Mbit/s of samples, 858 Mbit/s on the wire with all headers; raw
PDM at 3.84 MHz is 851.

## The 32-microphone tile on a Colorlight i5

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
| 208, 128, 100, 64 mics, both PDM clocks; 32 on the i5 top | every sample of every mic equals an integer model of the filters |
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
  registered in its I/O cell (the build checks the count), but pad delays are not analysed.
  Crossings between the three clocks are not analysed either.
- **The PHY**: RGMII with a real part and its delay straps.
- **Pins**: the array board's are a placeholder. A real pinout can move the timing; 104 inputs
  toggling on the 1.8 V banks have not been looked at.
- **The i5**: pins taken from published files, never on a module. Its transmit clock is the PHY's
  RXC, so it streams on a gigabit link only; with no link there is no clock there.
- A full link (packets dropped, the counter and its clear register), gains other than 0, 1 and 4.
- A receiver at 80,000 packets/s from a real network card (loopback only:
  `../gateware/README.md`).
- Power; a build with Lattice's own tool; the LFE5U-45F.
