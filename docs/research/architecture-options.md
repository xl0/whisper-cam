# Electronics architecture: options for a 200-microphone handheld acoustic camera

> **A dated record.** Comparison of ways to build the electronics, 23 and 24 December 2026. **What became of it:** Its
> choice of one FPGA, gigabit Ethernet and a graphics processor stands ([ARCHITECTURE.md](../ARCHITECTURE.md)). Its
> method of beamforming, its battery, screen, costs and first experiment were replaced. Not kept up.

Written 2026-12-23/24 without reading the teardown, then reconciled with `docs/research/teardown/`,
`docs/research/fcc/`, `docs/research/microphones.md` and `docs/datasheets/`. Section 11 compares.

Tags: **[S:x]** sourced, key in "Sources". **[C]** calculated here. **[E]** estimated, no source.
Prices: quantity 1 unless stated, USD, JLCPCB assembly parts service, 2026-12-23 **[S:jlc]**.

> **The host is under review** (2026-12-24): `host-options.md`. The RK3588's 445-474 GFLOPS below
> appear to need Arm's closed driver; the one run found on the open driver gave 85. The capture
> side and the Ethernet link are not affected.
>
> **The eigenvector method advised below is superseded** by `array-simulation.md`: a matched grid with
> two-stage beams covers 2-100 kHz for 67 GMAC/s and keeps faint leaks; low rank costs as much and
> loses 2.6 dB on them.

## 1. Recommendation

**One small FPGA on the array board captures all microphones; an RK3588 module beamforms on its
GPU; gigabit Ethernet (UDP) joins them.**

| Block | Choice | Why |
|---|---|---|
| Microphones | 208 x Knowles SPH0655LM4H-1, PDM, two per line | $99; published data-valid time and 80 kHz curve; LU4H fits the same pads (7.4) |
| Capture | Lattice ECP5 LFE5U-25F-7BG256I, one chip | 197 I/O, 145 needed; $23.91, 738 in stock; open toolchain |
| PDM clock | 4.8 MHz, able to drop to 3.84 | 4.8 is quieter above 50 kHz, 3.84 has 25 ns more timing margin; same board (7.2) |
| Sample format | 240 kS/s, 16 bit = 799 Mbit/s | fits GbE; so does raw PDM at 3.84 MHz, for bring-up |
| Link | RGMII or GbE PHY, UDP | no driver; works with a laptop today and any host later |
| Host | RK3588 module (FriendlyELEC CM3588, 4 GB, $149, in stock) | 445-474 GFLOPS measured, 4 camera ports, DSI |
| Beamforming | frequency domain, in a compute shader | 6-82 GMAC/s for a 10 kHz band (3.2) |

The three facts that decide it:

1. **The data rate is modest, the beamforming is not.** 208 channels are 0.8 Gbit/s. A 10 kHz band
   on an 80 x 60 map is 41-82 GMAC/s, the full 2-100 kHz band 393-786 GMAC/s [C].
2. **That arithmetic is a dense matrix product**, which GPUs do well and which is far less work to
   change than FPGA logic. The FPGA then only has to capture, filter and packetise.
3. **Ethernet decouples the halves.** The array can be finished against a laptop, and the host can
   be swapped if 2026 memory prices or stock move again.

**First handheld: the same design with 64 microphones** (9, variant A64). It cuts risk, not much
cost.

Runner-up: same array, Raspberry Pi CM5 as host. Not first because it was out of stock where
checked, has two MIPI ports (camera and display use both) and roughly a quarter of the GPU
arithmetic.

## 2. Data rates and pins

### 2.1 Rates, Mbit/s [C]
| Mics | Data lines | PDM 2.4 MHz | 3.072 | 3.84 | 4.8 | PCM 200k/16b | 240k/16b | 250k/24b |
|---|---|---|---|---|---|---|---|---|
| 128 | 64 | 307 | 393 | 492 | 614 | 410 | 492 | 768 |
| **208** | **104** | 499 | 639 | **799** | 998 | 666 | **799** | 1248 |
| 256 | 128 | 614 | 786 | 983 | 1229 | 819 | 983 | 1536 |

- PDM rate = mics x clock. PCM rate = mics x sample rate x bits.
- **Decimation barely saves bandwidth**: 16 bit at 240 kS/s is 80 % of the 4.8 MHz PDM rate and
  equal to the 3.84 MHz one. It saves the host work, and allows sending only the bins of interest.
- GbE carries at most 1000 x 1472 / 1538 = 957 Mbit/s of UDP payload at 1500 MTU. So 208 channels
  fit (83 %), raw 4.8 MHz PDM does not, 256 channels do not.
- 200 kS/s is too low: the Nyquist limit is then exactly 100 kHz, with no room for a filter.

| Reduced payload, 208 channels [C] | Mbit/s |
|---|---|
| 11 FFT bins (10 kHz band), 32 bit complex, no overlap | 69 |
| Finished map, 80 x 60 x 16 bit x 25/s | 1.9 |

### 2.2 Pins for one FPGA [C]
| Signal | Pins |
|---|---|
| PDM data, two mics per line | 104 |
| PDM clock, to 13 four-way buffers (7.3) | 13 |
| RGMII, management, reset, interrupt | 16 |
| Configuration flash, host SPI, I2C, spare | 12 |
| **Total** | **145 of 197** (64 mics: 64; 256 mics: 172) |

### 2.3 One FPGA or one per sector
| | One FPGA | 4 sector FPGAs |
|---|---|---|
| Silicon | $24 | $96 plus a collector |
| Sample alignment | free | must be designed; one project dropped this route for that reason [S:prior] |
| Routing | 104 slow lines to one edge | shorter lines, serial links |
| Verdict | **take this** | only above about 240 mics (GbE limit), or if the array is split into boards |

**Placement trap:** the mics sit 7 mm apart over a 132 mm disc (docs/research/CRY8124.md). A 14 x 14 mm BGA
covers about four of them. The FPGA goes **outside the disc on the same board**, not behind its
centre.

## 3. Processing

### 3.1 Decimation, 208 channels, 4.8 MHz [C]
| Stage | Work | Note |
|---|---|---|
| 4-stage CIC, divide by 10 | 4.0 G adds/s | no multipliers |
| 47-tap half-band, divide by 2 | 0.65 GMAC/s | 13 distinct products; 7 multipliers at 100 MHz |
| CIC droop, mic response | 0 | correct as one complex gain per bin in the host |

- A CIC alone is not enough. Divide-by-20 gives only 12 dB between 100 kHz and its alias at 140
  kHz.
- Time-shared: 24 channels per lane at 115 MHz, 9 lanes [C].

**Does it fit an ECP5-25F?** (24k LUT, 56 block RAMs, 28 multipliers [S:ecp5]) Three measured
designs:

| Design | Measured | Scaled to 208 mics |
|---|---|---|
| Wang, 192 raw PDM + GbE, same FPGA [S:wang] | 3,701 LUT, 16 block RAM | about 4k LUT: fits easily |
| SonicCam, 64 ch, shared 3-stage CIC [S:sonic] | 7,316 LE (whole design, EP4CE10) | 23.8k at 49 MHz, about 12k at 100 MHz [C] |
| jduanen, 96 ch, one CIC+FIR per channel [S:jd] | 58,232 LUT = 607 per channel | 126k: needs an XC7A200T |

- My estimate for the shared version: 12-13k LUT, 30 block RAM, 7-14 multipliers, about half the
  chip **[E]**. **Not synthesised**: no FPGA tools on this machine.
- jduanen lists the ECP5-25F as too small. True for one filter per channel, not for shared
  filters. Their table also gives it 56 multipliers; the datasheet says 28 (56 is the block RAM
  count).
- **Fallback with no DSP at all:** stream raw PDM at 3.84 MHz (Wang's design, slightly faster) and
  decimate in the host.

### 3.2 Beamforming cost [C]
Delay-and-sum in the frequency domain: `4 x G x M x B x v` real MAC/s. G directions, M = 208 mics,
B bandwidth, v = 1 (no overlap) or 2 (50 %). **FFT length cancels out.** FFTs: 0.4-0.8 GMAC/s,
negligible.

| Map | 10 kHz band, v=1 / v=2 | 2-100 kHz, v=1 / v=2 | Steering table, 10 kHz / full |
|---|---|---|---|
| 40 x 30 | 10 / 21 GMAC/s | 98 / 197 | 5.5 / 52 MB |
| **80 x 60** | **41 / 82** | 393 / 786 | 22 / 210 MB |
| 160 x 120 | 165 / 330 | 1573 / 3145 | 88 / 839 MB |

Table entries are 8 + 8 bit. Rounding weights to 8 bits changes neither gain nor sidelobes in my
simulation of the reference geometry; even 4 bits barely does.

| Other methods, 80 x 60, 10 kHz band, 25 maps/s | GMAC/s | Comment |
|---|---|---|
| Cross-spectral matrix (CSM), accumulate | 1.8 | 3.8 MB; allows averaging, diagonal removal |
| Map from the full CSM | 57 | beats direct only above 52 snapshots per map |
| **Map from the top 4 eigenvectors** | **4.4** | SonicCam does this [S:sonic]; also gives functional beamforming |
| Time domain, 240 kS/s, 4-tap interpolation | 958 | covers all bands at once; no |
| Time domain on raw PDM | 4,800 G one-bit adds | 1,833-sample delay lines with random access; no |

Memory: 1 s of samples is 100 MB, one 40 ms map 4 MB. Reading the 22 MB table once per map is 0.55
GB/s. **4 GB of RAM is plenty; 2 GB would do.** That matters at 2026 prices.

### 3.3 How fine a map is worth computing [C]
The power map of an aperture D is fully sampled at a step of lambda / 2D in sin(angle). For D =
131 mm and the reference's 94 x 76 degree view:

| Frequency | -3 dB beam | Grid needed | Worst peak loss with 40x30 / 80x60 / 160x120 |
|---|---|---|---|
| 20 kHz | 7.5 deg | 22 x 19 | 0.5 / 0.1 / 0 dB |
| 30 kHz | 5.0 deg | 34 x 28 | 1.1 / 0.3 / 0.1 dB |
| 50 kHz | 3.0 deg | 56 x 47 | 3.3 / 0.8 / 0.2 dB |
| 100 kHz | 1.5 deg | 112 x 94 | 18.8 / 3.3 / 0.8 dB |

Compute each bin on its own grid and interpolate for display. A 20-30 kHz band then costs **6-12
GMAC/s** instead of 41-82, the full band 290-580 instead of 393-786.

### 3.4 What fits where
Share of peak arithmetic needed, 10 kHz band, v = 1:

| Engine | Peak GMAC/s | 80 x 60 fixed | Matched grid | Full band, matched |
|---|---|---|---|---|
| RK3588 GPU, FP32 | 230 (half of 445-474 GFLOPS measured [S:clpeak]) | 18 % | 3 % | no (126 %) |
| RK3588 GPU, FP16 | 450 (half of 883-917 GFLOPS measured [S:clpeak]) | 9 % | 1 % | 64 %, marginal |
| CM5 CPU, 4 x A76, FP32 | 77 [C] | 54 % | 8 % | no |
| CM5 GPU | 60 (theoretical [S:cpumonkey]) | 69 % | 10 % | no |
| Orin Nano GPU | 1,044 [C] | 4 % | 1 % | 28 % |
| i.MX 8M Plus GPU | 8 (16 GFLOPS [S:toradex]) | no | 74 % | no |
| XC7A100T, 240 DSP at 250 MHz | 60 [C] | 69 % | 10 % | no |
| Kria K26, 1,248 DSP at 300 MHz | 374 [C] | 11 % | 2 % | 78 % |
| RK3588 NPU, INT8 | 3,000 nominal | possible | possible | closed runtime; a bonus, not a plan |

**Peak is not throughput. Plan on 20-40 % of it [E]:** 46-92 GMAC/s in FP32, 90-180 in FP16.
- No measured matrix product on a Mali-G610 was found. On an older Mali (T628, peak 38 GFLOPS
  [S:clblast]) CLBlast reached 8 GFLOPS and a hand-tuned kernel 13.5 [S:rovder]: 21 and 36 % [C].
  The two papers count that peak differently, so the true share may be lower.
- An Intel integrated GPU reached about 52 % with CLBlast in FP16 [S:clblast].
- A naive kernel is far worse: time-domain delay-and-sum on a Jetson Orin Nano runs at 8 % of peak
  [C from S:cosys].

| Load on the RK3588 GPU at 20-40 % efficiency [E] | GMAC/s | FP32 | FP16 |
|---|---|---|---|
| Fixed 80 x 60, 10 kHz band, v = 1 | 41 | 45-89 % | 23-46 % |
| Same, v = 2 | 82 | 89-178 %, **no** | 46-91 % |
| Matched grid, 20-30 kHz, v = 1 to 2 | 6-12 | 6-26 % | 3-13 % |
| Matched grid, 30-50 kHz, v = 1 to 2 | 29-57 | 31-124 % | 16-63 % |

So: matched grid, FP16 weights and samples. The reference allows a band of at most 20 kHz
[S:teardown], which this covers up to about 50 kHz; above that, use the eigenvector method, about
12 GMAC/s for 20 kHz [C]. The experiment (section 10) measures it.

## 4. FPGA options

| Part | User I/O | 18-bit mult. | RAM | JLCPCB price, stock | Package | Toolchain | Verdict |
|---|---|---|---|---|---|---|---|
| **ECP5 LFE5U-25F-7BG256I** | 197 | 28 | 1.0 Mb | **$23.91, 738** | 0.8 mm | open, mature | **capture** |
| ECP5 LFE5U-45F-7BG256I | 197 | 72 | 1.9 Mb | $28.59, 1 | same footprint | open | upgrade path |
| ECP5 LFE5U-85F | 205-365 | 156 | 3.7 Mb | none | 0.8 mm | open | no stock |
| CrossLink-NX LIFCL-40 | 162 (BG256) | 56 | 2.5 Mb | $180, 3 | 0.8 mm | open, experimental | hard MIPI, but price |
| CertusPro-NX LFCPNX-100 | 165-305 | 156 | 7.3 Mb | none; DigiKey $106.50 | 0.5-1.0 mm | open: early work only | no |
| Efinix Ti60 F225 | 163 | 160 | 2.6 Mb | none; about $31 at 168 | 0.65 mm | vendor | not at JLCPCB |
| Efinix Trion | not checked | | | none | | vendor | not at JLCPCB |
| Gowin GW5AT-15 MG132 | **53** | 28 | 0.6 Mb | $28.40, 328 | 0.5 mm | vendor | CSI bridge only |
| Gowin GW5AST-138 | 271-311 | 298 | 6.1 Mb | $150, 116 | 1.0 mm | vendor; open in progress | expensive |
| **Artix-7 XC7A35T-2FGG484I** | 250 | 90 | 1.8 Mb | **$24.34, 265** | 1.0 mm | free Vivado; openXC7 | **fallback**, needs a new layout |
| Artix-7 XC7A100T-2FGG484I | 285 | 240 | 4.9 Mb | $51.82, 929 | 1.0 mm | same | candidate B |
| Spartan-7 XC7S50 CSGA324 | 210 | 120 | 2.7 Mb | $64.98, 178 | 0.8 mm | same | dearer than Artix |
| Zynq XC7Z020 CLG484 | 200 | 220 | 4.9 Mb | $51.19, 606 | 0.8 mm | same | weak CPU, no GPU |
| Zynq US+ XCZU3EG | not checked | | | $172, 29 | 0.8 mm | same | needs DDR4 layout |
| Kria K26 module | 69 + 116 | 1,248 | 5.1 Mb + 64 URAM | not at JLCPCB; $406-422 | module | same | candidate C |
| PolarFire MPF100T | 244-284 | not checked | 7.8 Mb | $115, 1 | 0.8-1.0 mm | vendor | no stock |
| Pango PG2L50H-6IFBG484 | 250 | 120 | 3.1 Mb | $17.71, 100 | 1.0 mm | vendor, licence by application | the reference's part; has PCIe |

Sources: Lattice [S:ecp5] [S:clnx] [S:cpnx]; Efinix [S:efx]; Gowin [S:gowin]; AMD [S:ds180]; K26
[S:k26]; PolarFire from a distributor listing title; Pango `docs/datasheets/PG2L50H.md`.

- JLCPCB assembles BGAs down to 0.3 mm ball spacing in Standard, 0.5 mm in Economic; double-sided
  and boards over 6 layers need Standard [S:jlccap].
- The same part differs 2-5 x in price by package and grade. Fix the exact order code.
- LFE5U has no serial transceivers, so no PCIe. The XC7A35T in FGG484 has four.
- Open tools: ECP5 through Project Trellis built Wang's design [S:wang]. Nexus support is called
  experimental by its authors [S:nexus]. Current AMD licensing lists all 7-series and Kria as free
  [S:vivado].

## 5. Host options

| Host | Compute | Camera / display | Power | Price, stock | Openness |
|---|---|---|---|---|---|
| **RK3588, CM3588** | 445-474 GFLOPS, Vulkan or OpenCL | 4 x CSI 4-lane; 2 x DSI, HDMI | idle 2.4-3 W board, +5 W all CPUs | **$149 (4 GB), $239 (8 GB), in stock** | see below |
| RK3588S2, Radxa CM5 | same | CSI 4 + 2 lane; DSI, eDP | same | no reliable price; resellers out | same |
| RK3576, Core3576 | about 130 GFLOPS theoretical [E] | 3 x CSI, DSI, HDMI; 2 x RGMII | 2.7 W idle, Rock 4D | $128-184 | less mature |
| **Raspberry Pi CM5** | 120 GFLOPS theoretical | **2 MIPI ports in total**; HDMI | 2 W idle, 4.5 W typical | $140 (4 GB, 32 GB), $97.50 (2 GB); **out of stock** | best documented |
| Jetson Orin Nano 8 GB | 2,090 GFLOPS [C], CUDA | 8 CSI lanes; DP/HDMI | 7-25 W modes | $399 at 1,000 pcs | closed CUDA stack |
| i.MX 8M Plus, Olimex SOM | 16 GFLOPS | 2 x CSI; DSI, LVDS, HDMI | not checked | EUR 214 (4 GB), in stock | **certified open hardware** |
| Kria K26 | FPGA fabric; GPU draws only | in fabric; DP | not found | $406-422 | vendor tools |

Sources: CM3588 [S:cm3588]; Radxa [S:radxa]; RK3576 [S:ws] [S:rk3576]; CM5 [S:cm5] [S:pishop];
Jetson [S:jetson]; Olimex [S:olimex]; Kria price [S:kriaprice] is an undated distributor snapshot.

- **Memory prices drive host cost.** A 16 GB CM5 now lists at $375-415 [S:cnx11]; the Orin Nano
  module went from $299 to $399 in July [S:jetson]. Buy 4 GB.
- **RK3588 openness, the real weak spot.** PanVK passed Vulkan 1.4 conformance on it [S:fosdem].
  The camera image processor (ISP) has **no mainline driver** [S:collabora]; raw capture was still
  under review in
  2026. The vendor kernel (6.1) has the ISP but uses vendor GPU drivers.
- **Way out:** use a camera that does its own processing (USB UVC, or MIPI with YUV output). Then
  either kernel works. Do this from the start.

## 6. Link between FPGA and host

Needed: 799 Mbit/s = 100 MB/s.

| Link | Realistic rate | FPGA side | Host side | Verdict |
|---|---|---|---|---|
| **GbE, UDP** | 957 Mbit/s max; 715 on the wire shown by Wang | LiteEth; ECP5 RGMII | none: a socket | **first** |
| MIPI CSI-2, FPGA as camera | ECP5 about 800 Mbit/s per lane, 2 lanes enough; host 2.5 Gbit/s per lane | resistor network; no open ECP5 transmitter found | dummy sensor driver, device tree | **later**, saves power |
| PCIe 2.0 x1 | 411-453 MB/s (Microchip core) | needs transceivers: PG2L50H or XC7A35T | LitePCIe driver | if data grows 3 x |
| USB 3, FT601 | 340-380 MB/s | $13.13 chip, 32-bit bus | closed driver, or open Rust one | one report of data loss on Jetson |
| SPI | 50 MHz: 50 Mbit/s | trivial | in kernel | maps only |
| Parallel video (DVP) | 16 bit x 150 MHz = 2.4 Gbit/s | 19 pins | driver as CSI | pins on module not checked |

Sources: [S:wang] [S:ecp5] [S:rk3588] [S:mchppcie] [S:ft601] [S:ft601bad].

**Skip the PHYs on the CM3588.** All 12 RGMII signals of the RK3588's first Ethernet controller
reach its connector as 1.8 V GPIOs (GPIO2_A6, A7, B0-B3, B6, B7, C0-C2, GPIO4_C2) [C from
S:cm3588pin and S:rk3588]. The FPGA can wire straight to them. Linux calls this `fixed-link`; an
RK3588 board already does it to a switch chip [S:fixedlink]. Fallback: an RTL8211F PHY ($1.21,
53,000 in stock) to the module's own Ethernet port.

## 7. Clocks, signal integrity, power

### 7.1 Skew tolerance [C]
At 100 kHz the period is 10 us, so **1 degree = 27.8 ns = 9.5 um of sound path**. Simulated with
the reference's 208 positions, random phase error per microphone:

| Phase error, rms | Equivalent skew | Gain loss | Mean sidelobes |
|---|---|---|---|
| 5 deg | 139 ns | 0.03 dB | unchanged |
| 10 deg | 278 ns | 0.13 dB | +0.1 dB |
| 20 deg | 556 ns | 0.6 dB | +0.6 dB |
| 45 deg | 1.25 us | 2.7 dB | +2.7 dB |

| Source of error | Size at 100 kHz | Action |
|---|---|---|
| 131 mm of trace | 0.9 ns = 0.03 deg | **no length matching needed** |
| Buffer to buffer | 0.5 ns = 0.02 deg [S:jd] | none |
| Left/right mic of a pair | half a clock: 3.75 deg at 4.8 MHz, 4.7 at 3.84 | known; put it in the steering weights |
| Microphone 0.1 mm out of place | up to 10.5 deg | rigid single board; placement is fine |
| Mic-to-mic phase spread | **no data at ultrasound** | measure and calibrate per frequency |
| 10 C change in air temperature | 1.8 % in sin(angle), 1 deg at the edge | temperature sensor |
| Clock jitter 1 ns rms | 64 dB signal-to-noise | any crystal oscillator is far better |

So clock *distribution* is easy. The hard limit is reading the data bit in time.

### 7.2 PDM read timing: SonicCam's 4 ns, checked against datasheets
Two mics share a line, so each has half a clock period.

| Microphone | Data valid after clock edge | Hold | Allowed clock |
|---|---|---|---|
| **SPH0655LM4H-1**, rev D [S:sph0655] | 100 ns max, at 110 pF | 5 ns min | 1.1-4.8 MHz |
| SPH0641LM4H-1 (SonicCam's), rev D [S:lm4h] | 100 ns max, at 140 pF | 3 ns min | 1.0-4.8 MHz |
| SPH0641LU4H-1, rev B | **no value given**; line driven by 40 ns max | not given | 3.072-4.8 MHz |
| Infineon IM72D128 / IM73D122 | 100 ns max | high-Z 5 ns min | 2.9-3.3 or 4.56-5.04 MHz |

SPH0655, 48 % duty, before skew and receiver setup [C]:

| Clock | Margin, read at the next edge | Window, adjustable read point | Same at our 75 pF [E] | Extra noise at 50 / 80 kHz |
|---|---|---|---|---|
| **4.8 MHz** | **0 ns** (4 at 50 % duty) | 5 ns | 26 ns | reference |
| 3.84 MHz | 25 ns | 30 ns | 51 ns | +4 / +7 dB |
| 3.072 MHz | 56 ns | 61 ns | 82 ns | +10 / +16 dB |

- **SonicCam's 4 ns is right** at a perfect 50 % clock, and 0 at 48 %.
- So **never latch on the clock edge**. Read later, at a point set per line (PLL phase, or 4 ns
  oversampling), and scan it at bring-up.
- 75 pF = 55 (other mic) + 20 (trace, FPGA pin). The 26 ns scales the last 65 ns by load; not a
  guarantee.
- Noise: the rough scaling in `docs/research/microphones.md`, unmeasured. It is why 4.8 MHz is the target.
- **3.84 MHz is the fallback**: 4.8 / 20 and 3.84 / 16 both give 240 kS/s, so only gateware
  changes. Infineon's mics do not allow it.

### 7.3 Clock nets and faults
- An SPH0655 clock pin is 15 pF (LM4H 5). Datasheet timing assumes edges of 3 ns or less. Eight
  mics are about 132 pF: 6.4 ns through 22 ohm. **Four mics are 72 pF**: the buffer's own 60 ohm at
  1.8 V gives about 2.5 ns, so **0 ohm in series** (footprint kept), on tile and array; 15 ohm on top
  would pass 3 ns [C].
- So 52 nets of four, as in the reference, from 13 LMK1C1104 buffers at 1.8 V ($0.88 at 100, 9,324
  in stock [S:lmk]) with a resistor per output.
- If LU4H is fitted: start below 2.475 MHz, then switch to ultrasonic mode [S:lu4h].
- **Assembly yield is a design input.** Wang had about half of the 8-mic arms working at first. If
  faults are independent that is 8 % per mic: 17 bad mics on a 208 board [C]. Losing 17 costs only
  0.4 dB of gain, so the board must *survive* faults: per four mics, a clock resistor and a
  removable supply link; mask dead mics in software.

### 7.4 Which microphone
| | **SPH0655LM4H-1** | SPH0641LU4H-1 | SPH0641LM4H-1 |
|---|---|---|---|
| Output at 30 / 40 / 50 kHz, vs 1 kHz | +7.5 / +12 / +2.5 dB | +12 / +8 / +8.5 dB | +11 / 0 / -5 dB |
| Output at 60 / 80 kHz | +1 / +5.5 dB | **+8 / +13 dB** | -8.5 / -7 dB |
| Sensitivity; overload at 1 kHz | -37 dBFS; **132.5 dB** | -26 dBFS; 120 dB | -26 dBFS; 120 dB |
| Noise density at 10 kHz | -145 dBFS/Hz | not published | -134 dBFS/Hz |
| Data valid | 100 ns | not published | 100 ns |
| 208 pieces; stock | **$99**; 2,605 | $455; 2,133 | $120; 4,043 |

Curves and noise read off plots; details in `docs/research/microphones.md`.

**Decision: SPH0655.** My first choice was LU4H, for 7 dB more output at 60-80 kHz. That is not 7
dB more *sensitivity*: what counts is output over noise, and nobody publishes noise above 20 kHz.
Below it the SPH0655's 11 dB lower output comes with 11 dB lower noise than the LM4H, the LU4H's
sibling.
- Its sharp resonance (36 kHz, Q about 7) is less harmful than it looks: a 3 % rms spread is 24
  deg rms at the peak, **0.8 dB of gain uncorrected** [C]; calibration should remove most of it.
- **The tile decides.** Fit LU4H on the same pads (+$356) if its noise in dB SPL is 6 dB or more
  lower at 60 and 80 kHz, or if the SPH0655 stays above 20 deg rms after calibration.
- Nothing is published above 80 kHz for any of them. "100 kHz" is unproven.

### 7.5 Power and heat, average [E unless marked]
| Load | W |
|---|---|
| Host: RK3588 module, one third loaded | 5.0 |
| Display at about 500 nits (a 800-nit, 8 inch panel's backlight: 18 V x 160 mA = 2.9 W [S:lcd]) | 2.8 |
| Microphones, 208 x 1.85 mA x 1.8 V at 4.8 MHz [C]; clock tree 0.1 | 0.8 |
| FPGA (0.085 W static [S:ecp5]) | 0.5 |
| Camera, radio, audio | 1.1 |
| Conversion losses, 10 % | 1.1 |
| **Total** | **11.3 W: 4.2 h on 47.5 Wh** (reference: 9.5 W, 5 h) |

Heat is not a problem at the array (about 1.3 W over the board). The host needs a path to the
case; keep it away from the mics, because warm air bends sound.

## 8. Camera, thermal, display, battery

Only to show that the host can carry them.

| Item | Example | Host interface |
|---|---|---|
| Camera | 13 MP OV13855 module, about $44-53 [S:ov]; or a UVC module | CSI or USB |
| Thermal | 256 x 192 UVC module, $219-349 retail; appears as a USB camera [S:anand] | USB 2.0 |
| Display | 8 inch 1200 x 1920, 460 nits, MIPI 4-lane, AUO G080UAN02.2 [S:avnet] | DSI |
| Battery | 2S, 47.5 Wh; charger BQ25798 ($2.82, 11,896), gauge BQ40Z50 ($1.76, 15,632) | I2C |
| USB-C power | FUSB302B ($0.80, 32,163) | I2C |

A 600-nit 8 inch 1920 x 1200 panel with a public datasheet was **not found**. Pick the panel
early: it fixes the case.

## 9. Candidates

### A. Capture FPGA plus GPU host (recommended)
```mermaid
flowchart TD
  subgraph ARR["Array board"]
    M["208 PDM mics"] -->|"104 lines"| F["ECP5-25F"]
    F -->|"13 buffers, 52 clocks"| M
  end
  subgraph HOST["Carrier + RK3588"]
    G["GPU: FFT, map"] --> O["Overlay"]
  end
  F -->|"RGMII, 0.8 Gbit/s"| G
  C["Camera"] --> O
  T["Thermal USB"] --> O
  O --> D["8 inch DSI"]
```

### B. FPGA beamforms, small host
```mermaid
flowchart TD
  subgraph ARR["Array board"]
    M["208 PDM mics"] -->|"104 lines"| F["XC7A100T: FFT, map"]
  end
  subgraph HOST["Carrier + CM5"]
    O["Overlay, UI"]
  end
  F -->|"GbE: maps, some raw"| O
  C["Camera"] --> O
  O --> D["8 inch DSI"]
```

### C. One chip: Kria K26
```mermaid
flowchart TD
  M["208 PDM mics"] -->|"104 lines, connector"| P["K26 fabric: all DSP"]
  subgraph K26["Kria K26 on carrier"]
    P --> A["4x A53, Linux"]
    A --> V["Overlay, DP out"]
  end
  C["Camera"] --> P
  V --> D["Display via bridge"]
```

### Comparison
| | A | B | C |
|---|---|---|---|
| BOM, SPH0655 mics [E] | **$720** | $770 | $980 |
| BOM, LU4H mics [E] | $1,080 | $1,130 | $1,340 |
| Power [E] | 11.3 W | 11.3 W | 13 W |
| Boards | array, carrier | array, carrier | array, carrier with two 240-pin connectors |
| FPGA work | small: capture, filter, UDP | **large**: FFT, steering, accumulate | **large**, plus camera and display |
| Host work | GPU shader, UI | UI | embedded Linux on vendor tools |
| Changing the algorithm | edit a shader | redesign logic | redesign logic |
| Headroom, fixed 80 x 60, 10 kHz band | against peak 2.8-5.6 x in FP32, 5.5-11 x in FP16; expected 0.6-2.2 x and 1.1-4.4 x (3.4) | 69 % of multipliers used at 80 x 60 | good |
| Main risk | RK3588 drivers; GPU efficiency | logic effort; too small for full band | cost, effort, closed tools |

BOM for A [E, except mics, FPGA and host]: mics 99, FPGA 24, clock/regulators/flash/passives 40,
host 149, display 70, camera 35, battery and power 55, boards and assembly 130, carrier parts 60,
case 60. Small quantities, no shipping or duty.

Evidence that B and C are harder than they look:
- LeakCam600 beamforms **64** mics in a Zynq UltraScale+ module, uses about 80 % of the logic,
  targets 15 frames/s [S:encl].
- A Zynq-7020 acoustic camera runs 12 mics; its authors put the ceiling at 52 [S:m3ac].

### Variant A64: 64 microphones, a possible first handheld
Same FPGA, link, host, carrier and display; a smaller array board and case.

| | A, 208 mics | A64 |
|---|---|---|
| Aperture at the same spacing [C] | 131 mm | 73 mm (the reference's sibling: about 50 mm) |
| Beam at 20 / 50 kHz [C] | 7.5 / 3.0 deg | 13.6 / 5.4 deg |
| Gain against microphone noise [C] | 23 dB | 18 dB |
| Data; raw PDM at 4.8 MHz | 799; 998 Mbit/s, does not fit GbE | 246; 307 Mbit/s, fits |
| FPGA pins; decimator lanes | 145; 9 | 64; 3 |
| Beamforming, fixed 80 x 60, 10 kHz | 41-82 GMAC/s | 13-25 |
| Full 2-100 kHz, matched grid | 290-580, no | 27-55, **fits in FP16** |
| Boards with no bad mic, at 0.5 % faults per mic | 35 % | 73 % |
| BOM; power [E] | $720; 11.3 W | $620; 10 W |

- **FPGA package:** 64 pins would fit a 144-pin TQFP (98 I/O), but JLCPCB has only the 12F, 4
  pieces at $35. Keep the BGA.
- **Host:** an RK3576 module ($128-184) is no cheaper than the CM3588 ($149) and has roughly a
  third of the GPU. Worth it only for a phone-size, 15 Wh device like the CRY8024.
- **Thrown away at 208:** array board, front, seal, case, per-mic calibration. **Kept:** carrier,
  host software, power, display, camera, link, and the gateware with more lanes, *if* mic count is
  a parameter and the array connector is sized for 208 from the start.
- **Advice: build it first.** One extra array board and case buys a working instrument before the
  risky board.

### What would change my mind
| If | Then |
|---|---|
| GPU kernel stays under 10 % of peak on RK3588 | eigenvector method (4.4 GMAC/s); else Orin Nano |
| RK3588 kernel, GPU and camera will not work together | CM5 host, 4 GB; the array board is unchanged |
| Full-band 2-100 kHz at 25 maps/s is a must at 208 mics | eigenvector method, about 50 GMAC/s; else Orin Nano |
| More than 240 mics, or raw 4.8 MHz PDM recording | PCIe, with PG2L50H or XC7A35T |
| Real power must stay under 9.5 W | smaller host, or dimmer display |

## 10. First experiment: a 32-microphone tile

**Biggest risk:** the array board. It is the expensive one to respin, and four things about it are
unproven: response at 80-100 kHz, phase spread, bit timing, assembly yield. The host can be
swapped; the array cannot.

**Build** (about $500 [E], plus the CM3588 and a carrier for it):
- 80 x 80 mm board, 32 mics at the final 7 mm spacing: **16 SPH0655 and 16 LU4H**, same footprint.
  Eight clock nets of four, two buffers. Order five, assembled: 160 mics of yield data.
- An off-the-shelf ECP5 board with GbE: Colorlight i5, the one Wang used. No BGA in this step. Its
  I/O is likely 3.3 V, so repeat the timing scan at 1.8 V on the final board.
- A laptop first, then the CM3588 with its carrier.
- **The FPGA pads the stream to 208 channels**, so the link and the GPU see the full load from day
  one.

| Question | Confirms A | Refutes, and then |
|---|---|---|
| Bit timing: scan the read point at 3.84 and 4.8 MHz, all lines | common window of 15 ns or more at 4.8 | run at 3.84; under 15 ns there too: one mic per line |
| Response **and noise** in dB SPL, 20-100 kHz, against a reference mic | SPH0655 within 6 dB of LU4H at 60 and 80 kHz | fit LU4H; if neither hears 100 kHz, specify 80 |
| Phase spread after calibration | under 20 deg rms, also at the 36 kHz peak | fit LU4H, or lower the band limit |
| Yield | 0 faults in 160 (then under 1.9 % per mic, 95 %) | over 2 %: split the array into boards |
| Link: 799 Mbit/s for one hour on the RK3588 | no lost packets | CSI-2 or PCIe |
| GPU: 80 x 60, 11 bins, 25 maps/s, FP16, camera and display running | under 40 % GPU load | matched grid; then change host |

The four-mic clock group repeats: 8 times on the tile, 16 on A64, 52 on the full board, same
gateware.

## 11. Compared with the reference product and prior art

### 11.1 CRY8124 and its 64-mic sibling CRY8024 [S:teardown] [S:fcc]
**Agrees:** 208 PDM mics, two per line, four per clock net; an RK3588 module; an FPGA without
external RAM, on a card called AUDIOCARD (CRY8024: PCIEDAQ). That suggests capture only, with the
maths in the host. Inferred, not proven.

| Difference | Reference | Candidate A | Still holds? |
|---|---|---|---|
| PDM conversion | 26 x ADAU7118 beside the mics | in the FPGA | **Yes.** The chip stops at 192 kS/s; with a 4.8 MHz mic clock it manages 150. 26 cost $124; JLCPCB has 226. Chip-to-chip phase unpublished |
| FPGA position | own card, two flat cables | on the array board | **Yes, because of the row above.** Converters cut 104 data lines to 26, which a flat cable can carry. Price: a bad BGA costs the whole array board |
| Link | PCIe 2.1 (inferred) | Ethernet | **Yes, up to 240 mics.** 83 % full, no driver, works with a laptop. PCIe has room to spare but needs an FPGA with transceivers and a driver |
| FPGA | PG2L50H, $17.71 | ECP5, $23.91 | **Yes**, for the open toolchain. If PCIe becomes necessary, theirs is the cheapest candidate |

Worth copying: the four-mic clock cell, the bare front face, the camera through a hole in the
centre.

### 11.2 Prior art
| Topic | Prior art | Here |
|---|---|---|
| 208 raw PDM over GbE | "does not fit, decimate" | agree at 4.8 MHz (998 > 957). At 3.84 MHz it does fit |
| Data rate | about 80 MB/s | 100 MB/s, at 240 kS/s |
| PDM margin at 4.8 MHz | about 4 ns | confirmed; 0 ns at 48 % duty |
| ECP5-25F for filtering | too small (jduanen) | fits if filters are shared [E]; must be synthesised |
| Mic and clock power | 185 mA at 3.3 V for 96, scales to 1.3 W | 0.8 W, at 1.8 V |

## 12. Not checked

- No synthesis, no GPU kernel, no hardware. Timing at real load is an estimate.
- Distributor prices other than JLCPCB come from search snapshots without dates. PolarFire, Trion
  and Zynq UltraScale+ details are incomplete.
- RK3588 power under GPU load, K26 power, RK3576 GPU speed: no source found.
- LMK1C1104 output impedance and supply current: datasheet not read.
- CM5 stock: one US reseller. CM3588 price: shop page; whether it stays is anyone's guess.
- ECP5 as a CSI-2 transmitter: Lattice lists it, no working open example found.
- Knowles LU4H "data valid" time: ask Knowles.
- Mic acoustics (port, board thickness, mesh): see `docs/research/prior-art.md` and `docs/research/microphones.md`.

## Sources

JLCPCB prices are public parts queries on 2026-12-23 and 24; look parts up by number: LFE5U-25F
C1550762, LFE5U-45F C1550826, LIFCL-40 C3292428, XC7A35T C1521727, XC7A100T C410276, XC7S50
C1521730, XC7Z020 C157624, XCZU3EG C1550463, GW5AT-15 C54067362, GW5AST-138 C54795596, MPF100T
C2614845, PG2L50H C44407746, SPH0655 C22376158, ADAU7118 C654437 and C654438, LMK1C1104 C1855734,
LU4H C2879853, LM4H C497724, FT601 C1550513, RTL8211F C187932, BQ25798 C2876593, BQ40Z50 C2845123,
FUSB302B C132291.

PDFs marked * are in `.local/datasheets/` with the prefix `arch-`.

| Key | Source |
|---|---|
| jlc | https://jlcpcb.com/parts |
| jlccap | https://jlcpcb.com/capabilities/pcb-assembly-capabilities |
| ecp5 | * FPGA-DS-02012-3.4, https://www.latticesemi.com/view_document?document_id=50461 |
| clnx, cpnx | https://www.latticesemi.com/Products/FPGAandCPLD/CrossLink-NX , /CertusPro-NX ; price https://findchips.com/search/lfcpnx-100-8cbg256c |
| nexus | https://github.com/gatecat/prjoxide , https://github.com/YosysHQ/nextpnr |
| efx | https://www.efinixinc.com/products-titanium.html ; price https://www.futureelectronics.com/p/5193797 |
| gowin | https://www.gowinsemi.com/en/product/detail/60/ ; open tools https://nlnet.nl/project/nextpnr-GW-5/ |
| ds180 | * https://www.fdi.ucm.es/profesor/mendias/das/docs/ds180_7Series_Overview.pdf ; Zynq * https://www.eetree.cn/wiki/_media/cost-optimized-product-selection-guide.pdf |
| vivado | https://www.amd.com/en/products/software/adaptive-socs-and-fpgas/vivado/vivado-licensing-options.html (seen as a search summary) |
| k26 | * DS987, https://www.sundance.com/wp-content/uploads/docs/k26-som-Data-Sheet.pdf |
| kriaprice | https://www.digikey.com/en/product-highlight/x/xilinx/kria-k26-som ; https://www.mouser.com/c/embedded-solutions/computing/?m=AMD |
| cm3588 | https://wiki.friendlyelec.com/wiki/index.php/CM3588 ; price https://www.friendlyelec.com/index.php?route=product/product&product_id=294 |
| cm3588pin | * https://wiki.friendlyelec.com/wiki/images/3/37/CM3588_Pinout_Interfaces.pdf |
| rk3588 | * https://wiki.friendlyelec.com/wiki/images/9/95/Rockchip_RK3588_Datasheet_V1.7-20231117.pdf |
| clpeak | https://monolithe.proj.lip6.fr/assets/benchmarks/clpeak/clpeak_opi5_gpu.txt |
| RK3588 power | https://www.linuxlinks.com/orangepi5-max-single-board-computer-power-consumption/4/ ; https://forum.radxa.com/t/rock-5b-debug-party-invitation/10483 |
| fosdem | https://fosdem.org/2026/events/attachments/KLFW73-no-line-like-mainline-rockchip/slides/267550/no-line-l_vrjwxmj.pdf |
| collabora | https://collabora.com/news-and-blog/news-and-events/mainline-video-capture-and-camera-support-for-rockchip-rk3588.html |
| fixedlink | https://lists.infradead.org/pipermail/linux-rockchip/2025-June/059420.html |
| radxa | * https://dl.radxa.com/cm5/radxa_cm5_product_brief_Revision_1.3.pdf |
| ws | https://www.waveshare.com/product/core3576-module.htm |
| cm5 | * https://pip-assets.raspberrypi.com/categories/944-raspberry-pi-compute-module-5/documents/RP-008180-DS-7-cm5-datasheet.pdf |
| pishop | https://www.pishop.us/product/raspberry-pi-compute-module-5-wireless-4gb-ram-32gb-emmc-cm5104032/ |
| cpumonkey | https://www.cpu-monkey.com/en/igpu-broadcom_videocore_vii |
| cnx11 | https://www.cnx-software.com/2026/11/03/when-will-this-stop |
| jetson | https://www.cnx-software.com/2026/07/22/nvidia-increases-the-price-of-jetson-modules-and-devkits-by-up-to-101/ ; https://connecttech.com/ftp/pdf/nvidia_jetson_orin_datasheet.pdf |
| toradex | https://toradex.com/computer-on-modules/verdin-arm-family/nxp-imx-8m-plus |
| olimex | https://www.olimex.com/Products/SOM/NXP-iMX8/iMX8MP-SOM-4GB-IND/ |
| ft601 | https://github.com/apertus-open-source-cinema/ft60x-rs ; https://www.cnblogs.com/Easun-Dongyang/p/18796110 |
| ft601bad | https://forums.developer.nvidia.com/t/extremely-poor-usb-3-performance-on-the-jetson-agx-orin-64-gb-dev-kit-with-ftdi-ft601/347017 |
| mchppcie | https://onlinedocs.microchip.com/oxy/GUID-E54C85EF-C33B-4E1E-A006-276B04B0FF9B-en-US-12/GUID-252B4F8A-BA70-4A1E-BCC0-16660878F362.html |
| lu4h | * https://akizukidenshi.com/goodsaffix/SPH0641LU4H-1.PDF (rev B) |
| lm4h | * https://media.digikey.com/pdf/Data%20Sheets/Knowles%20Acoustics%20PDFs/SPH0641LM4H-1.pdf (rev D) |
| Infineon | * IM72D128 v1.01; * https://www.infineon.com/assets/row/public/documents/30/49/infineon-im73d122-datasheet-cn.pdf |
| lcd | https://p.globalsources.com/IMAGES/PDT/SPEC/619/K1235311619.pdf (800 x 1280) |
| avnet | https://embedded.avnet.com/?p=13426 |
| ov | https://www.newegg.com/p/2TP-005J-00BU7 and similar listings |
| anand | https://at-web1.www.anandtech.com/show/21200/infiray-p2-pro-and-topdon-tc001-thermal-cameras-capsule-review |
| wang | https://benwang.dev/2023/02/26/Phased-Array-Microphone.html ; https://github.com/kingoflolz/mic_gateware |
| sonic | https://github.com/jlcjak/sonic_camera , `docs/ASSEMBLY_AND_BRINGUP.md`, `fpga/soniccam_top.v` |
| jd | https://github.com/jduanen/Acoustic-Camera , `PHASE4.md` |
| cosys | https://arxiv.org/html/2511.09165v2 |
| encl | https://www.enclustra.com/en/projects/real-time-acoustic-imaging-for-industrial-gas-leak-detection/ |
| m3ac | https://www.mdpi.com/2079-9292/10/3/317 |
| prior | `docs/research/prior-art.md` |
| teardown, fcc | `docs/research/teardown/README.md`, `docs/research/fcc/README.md`; converter limits `docs/datasheets/ADAU7118.md` |
| sph0655 | `docs/datasheets/SPH0655LM4H-1.md` |
| clblast | https://ar5iv.labs.arxiv.org/html/1705.05249 , table 2 |
| rovder | https://www.dcs.gla.ac.uk/~josecr/pub/2019_multiprog.pdf |
| rk3576 | https://macrogroup.ru/upload/iblock/5ae/pcppugofyszbwkpynnc1pn5ceaxyd0sg/RK3576-Brief-Datasheet.pdf ; idle power https://www.linuxlinks.com/radxa-rock-4d-single-board-computer-running-linux-power-consumption/ |
| lmk | https://www.ti.com/product/LMK1C1104 |
