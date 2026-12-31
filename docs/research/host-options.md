# Host processor: what runs on mainline Linux and still does the job

> **A dated record.** Comparison of computers by their Linux support, 24 December 2026, section 6a of 26 December.
> **What became of it:** It recommended the QCS6490. Since then the RK3588 on a module has been chosen for the carrier,
> and the QCS6490 board serves for development and as fallback ([ARCHITECTURE.md](../ARCHITECTURE.md) 7). Not kept up.

Checked 2026-12-24. Current mainline: Linux 7.4 [S:linux]. Nothing here was run on hardware.

Tags: **[S:x]** sourced, key in "Sources". **[C]** calculated here. **[E]** estimated, no source.
Prices USD, quantity 1, unless stated. GMAC/s = half the GFLOPS.

## 1. Recommendation

**Move to Qualcomm QCS6490 (Radxa Dragon Q6A now, CM-Q64 module when sold), after a test on one
board. Runner-up: keep RK3588 (CM3588), on mainline.**

| | QCS6490 | RK3588 |
|---|---|---|
| GPU on open driver, FP32 / FP16, GFLOPS | 809 / 1581 (Turnip) [S:q6avk] | 85 / 151 (PanVK) [S:panvk] |
| Share of peak needed, 41 GMAC/s, FP16 [C] | 5 % | 55 % |
| Hardware H.264 encode in mainline | yes (venus) [S:q6adts] | no [S:rkst] |
| Vendor kernel needed | no | no |

- **RK3588 does not need the vendor kernel** for USB camera + Ethernet + screen + GPU. No patches
  to port. What is missing is a video encoder and power management (section 4).
- **Its problem is the open GPU stack's speed.** `architecture-options.md` 3.4 plans on 445-474
  GFLOPS; runs in that range use Arm's closed driver [S:libmali] (inferred for the file it cites:
  not re-fetched). The one open-driver run found is **about 5 times lower** [S:panvk].
- QCS6490 costs openness lower down: a closed, signed boot chain. If that is unacceptable, take
  the runner-up.
- Ethernet capture keeps the host swappable. Do not freeze the choice; design the case and power
  so either board fits.

## 2. Comparison

| Candidate | GPU, open driver, GFLOPS FP32 / FP16 | Kernel | Closed blobs | Power, W (host) | Price, stock | Lifetime | Verdict |
|---|---|---|---|---|---|---|---|
| **QCS6490**: Dragon Q6A, SBC | 809 / 1581 measured, Vulkan [S:q6avk] | mainline, board file in 7.4 [S:q6adts] | whole boot chain, GPU, video | idle 1.7-4.7, peak 10-12 [S:q6apwr] | 8 GB: EUR 121, 2-4 weeks [S:tiny]; $184 third party [S:q6aws] | SoC to July 2036 [S:qlong] | **first** |
| **RK3588**: CM3588 | 85 / 151 measured, Vulkan [S:panvk] | mainline, module dts [S:cmdts] | DDR init, GPU firmware | board idle 2.4-3 [S:arch]; handheld PC 5.9 idle [S:mnt] | $149 (4 GB), $239 (8 GB), in stock [S:fe] | none found | **runner-up** |
| Intel N150: LattePanda IOTA | 384 / 768 theoretical [C]; none measured | mainline | BIOS, firmware | idle 3-5, load 15-22 [S:iotapwr] | 8 GB $252 out of stock; $339 [S:iota] | none found | price, power |
| Intel N100: LattePanda Mu | 288 / 576 theoretical [C] | mainline | BIOS, firmware | board idle 5-7 [S:mupwr] | 8 GB **$359** [S:mu] | none found | over budget |
| Pi CM5 | about 120 theoretical [S:arch]; no open measurement found | Raspberry Pi's tree; mainline not checked | boot firmware | idle 2, typical 4.5 [S:arch] | 4 GB $140, out of stock [S:arch] | to Jan 2036 [S:cm5] | fallback, CPU maths |
| Jetson Orin Nano | 2088 FP32 [S:arch], CUDA | vendor 6.8 [S:jp] | GPU stack | not checked | 8 GB $399 at 1000+ [S:jet] | not checked | closed, price |
| i.MX 95 | 64 / - (datasheet) [S:imx95] | not checked | - | - | - | - | too small |
| TI AM67A / AM69A | 50 (datasheet) [S:ti]; DSPs need TI tools | not checked | - | - | - | - | too small |
| MediaTek Genio | Mali-G57; none measured | not checked | - | - | $204 (510 module); 700 SMARC $543+ [S:genio] | SoC 10 years [S:genio] | small or dear |
| AMD embedded | none measured | mainline | BIOS, firmware | 15-45 TDP [S:aaeon] | R2000 COM Express $240-400 [S:aaeon] | not checked | power, size |
| RK3576 | about a third of RK3588 [S:arch] | less complete [S:fosdem] | as RK3588 | - | $128-184 [S:arch] | none found | too small |

### Load against each GPU [C]
Share of **measured synthetic peak**; a real matrix product gets less (plan on 20-40 % of peak,
`architecture-options.md` 3.4, so anything above 40 % here is a fail).

| Load | RK3588 FP32 / FP16 | QCS6490 FP32 / FP16 | N150 FP32 / FP16, on theory |
|---|---|---|---|
| Matched grid, 20-30 kHz, 6-12 GMAC/s | 14-28 / 8-16 % | 2-3 / 1-2 % | 3-6 / 2-3 % |
| Fixed 80 x 60, 10 kHz band, 41 GMAC/s | **96** / **55** % | 10 / 5 % | 21 / 11 % |
| Same, 50 % overlap, 82 GMAC/s | **192** / **109** % | 20 / 10 % | **43** / 21 % |
| Low-rank, 2-100 kHz, about 50 GMAC/s | **117** / **66** % | 12 / 6 % | 26 / 13 % |

## 3. Why QCS6490

**GPU.** vkpeak on Mesa 25.2.8, run published by Radxa [S:q6avk]: FP32 773-809, FP16 1106-1581
GFLOPS, buffer copy 9 GB/s. Vulkan compute through Turnip, in Mesa. Rusticl not checked.
- Even at 10 % of peak it gives 40 GMAC/s in FP32.
- Turnip does not expose the matrix or dot-product units (one report, another Adreno) [S:turnip].
  No matrix-product benchmark on this chip was found.
- Memory is 32-bit LPDDR5 [S:cmq64news]. The steering table is 0.55 GB/s [S:arch]: fine.

**Mainline, on the Q6A** (device tree read in `master`) [S:q6adts]:
- Enabled: GPU, display via DisplayPort to the HDMI bridge, venus video encode and decode, two
  PCIe (one carries the gigabit NIC), USB, UFS, eMMC, audio. A third party booted 7.0 with
  Ethernet, GPU, video and display working; Wi-Fi needed out-of-tree drivers [S:root].
- **Not enabled: DSI.** The board has a 4-lane DSI connector with touch and backlight lines
  [S:q6asch]. The SoC's DSI works in mainline on a phone of the same chip [S:fp5]. So this is
  device-tree and panel-driver work, which any host needs for our panel. A patch series calling
  DSI "not present" on this board was withdrawn and contradicts the schematic [S:q6apatch].
  An HDMI panel with USB touch avoids it altogether.
- Video encode: the SoC does 4K30 [S:cmq64news]. The venus driver has had runtime power-off
  trouble in one project's setup [S:nerves].
- Suspend: not verified.

**Openness and upkeep.**
- Radxa posts the board support upstream; Qualcomm calls its Linux 2.0 upstream-first
  [S:ql2].
- Closed and signed: XBL, TrustZone, hypervisor, UEFI in SPI flash [S:q6afw]; GPU, video and DSP
  firmware files. Chip documentation is far thinner in public than Rockchip's (my judgement).
- Board schematic, DXF and STEP are open downloads [S:q6adl].

**Fit and supply.**
- SBC, about 85 x 56 mm [E], fits the case. It wants **12 V** [S:q6apin]: a 2S pack needs a boost.
- GbE for the FPGA; PCIe 3.0 x2 on M.2 if ever needed; USB 3 for the camera.
- Stock is patchy: 8 GB not in stock at one EU shop [S:tiny], 12 GB out at a US one [S:q6aus].
- CM-Q64 (55 x 40 mm, 5 V, -20 to 85 C, DSI, up to 16 GB, guaranteed to July 2036) has **no price
  or sale date**, and its brief is a draft [S:cmq64news] [S:cmq64].
- Other QCS6490 modules exceed the budget: Firefly $349 up [S:firefly], MNT EUR 569 [S:mnt6490].

## 4. RK3588 on mainline, today

From Collabora's status table, updated 2026-12-24 [S:rkst], unless marked.

| Block | State |
|---|---|
| GPU kernel (Panthor) | 6.10 |
| Vulkan | PanVK, 1.4 conformant on G610 [S:mesa] |
| OpenCL | Rusticl, 3.0 conformant [S:mesa]; on by default from Mesa 26.2 [S:rusticl]; no G610 figure found |
| DSI | controller 6.16; **no DSI in the CM3588 board file** [S:cmdts]: we add it |
| HDMI out | 4K30 6.15; 4K60 queued for 7.5 |
| Ethernet, PCIe, USB | done (6.1 to 6.10) |
| Video decode | H.264/H.265 7.0, AV1 6.7 |
| JPEG encode | 6.12 |
| **H.264 / H.265 encode** | **none**. Collabora is writing an H.264 driver (Vulkan Video), no date |
| ISP | posted, not merged. Irrelevant with UVC |
| NPU | 6.18 [S:rkst], Mesa Teflon [S:fosdem]. Irrelevant |
| Memory frequency scaling | **not done**: DRAM stays at one speed, costing idle power [E] |
| Suspend | PCIe and USB resume fixes still landing [S:rkst] |
| CPU frequency, thermal | done |

**Is anything left for the vendor kernel? Only hardware video encode**, and there are ways round:
1. Record MJPEG on the mainline JPEG encoder. 1920 x 1200 x 30 is 69 Mpixel/s [C]; the datasheet
   gives 90 [S:ds]. Throughput through the driver not checked.
2. x264 on the A76 cores: 1-2 cores for 1080p30 [E].
3. Carry the VEPU580 driver: one patch of 121 KB, about 4k lines [E], **H.265 only**, tested on
   6.19-rc8, uses Rockchip's user-space library, maintained by one person, "not intended for
   upstream" [S:vepu]. A standalone module version exists [S:rkvenc]. Self-contained, so carrying
   it is realistic; it breaks when kernel interfaces move.

**GPU speed is the open question.**
- vkpeak: PanVK 85 FP32, 85 / 151 FP16 scalar / vec4 [S:panvk] (2025-09, Mesa version not given);
  Arm's driver 468 / 977 on the same chip [S:libmali]. Copy 12 GB/s.
- Newer Mesa may differ. Its new compiler (default in 27.0) does not raise clpeak: 88-100 % of the
  old one in plain FP32 and FP16, about 150 % in mixed [S:kraid].
- Matrix shaders on Mali are very sensitive to form: one llama.cpp change went from 9 to 150
  GFLOPS on a newer Mali with Arm's driver [S:mali-mm].
- A report that mainline could not clock the GPU above 850 of 1000 MHz (2025-01) [S:clk]: whether
  fixed, not checked.

**Power.** No mainline measurement under GPU load was found.

**For:** most open boot chain here (BL31 is open source [S:collab]; DDR init and GPU firmware are
not), manuals readily available [S:fosdem], module in stock, PCIe 3.0 x4.

## 5. Others

- **x86** is the least porting work: fully mainline, UEFI, ordinary drivers, QSV video. But modules
  that are in budget were not found, SBCs sit at or above $250, and load power of 15-22 W means
  capping TDP to 6 W and hoping [S:iotapwr]. IOTA's eDP is 2 lanes to 1080p60 [S:iota]: our
  1920 x 1200 panel would go on HDMI.
- **CM5** with beamforming on the CPU: the matched grid (6-12 GMAC/s) is 8-16 % of 4 x A76 [C].
  No GPU driver risk, the longest-supported ecosystem, but no headroom and no video encoder.
  The same CPU route is a fallback on either recommended board.
- **FPGA beamforming (candidate B).** Openness does not favour it. It moves the difficulty to
  Artix-7 logic, built with closed Vivado or the less mature openXC7, and makes algorithms hard to
  change. With a mainline host that has 5-20 times the needed compute, there is nothing to gain.

## 6. Power against the budget

`architecture-options.md` 7.5: everything but the host is 6.3 W, so 10 W total leaves about 4 W
and 11.3 W leaves 5 [C]. QCS6490 at 1.7-4.7 W idle and 10-12 W peak [S:q6apwr] should average
4-6 W with the GPU 10-20 % busy [E]. N150 boards start at 3-5 W idle. For RK3588
under GPU load, unknown.

## 6a. On our own board: module or bare chip (2026-12-26)

Prices and stock seen that day. "Built" adds a guess for board and assembly ($60-120, no quote), five boards.

| Way | Price each | To be had |
|---|---|---|
| CM-Q64 (QCS6490) | none published | no: no shop, date, pinout or schematic |
| Dragon Q6A 8 GB, by cable | $139 [arace], $180 [allnet] | sold out at both; 6 GB $199, 12 GB $250 [ameridroid] |
| Radxa CM5 (RK3588S2), 4 / 8 GB | $159 / $219 [arace] | in stock; not a drop-in for the Pi's CM5, see below |
| Bare RK3588, 4 / 8 GB | parts $209-233 / 271-281; built $270-350 / 330-400 | LCSC: chip $64 (182), RK806 power chip, LPDDR4X $74-79 / 124 |
| Bare RK3576, 4 GB | parts about $140; built $200-260 | LCSC: chip $22 (581); GPU too weak for more than the lightest load |
| Bare QCS6490 | parts $230 and more | no: its power chips were not found in small numbers; 0.35 mm pitch; signed boot chain |

- **A module is cheaper than its own parts.** Memory is the reason: 4 GB costs $74-79.
- Bare RK3588: the full one (1088 balls, 0.65 mm), not the S (0.4 mm). Datasheet with ball map is public though marked
  confidential; closed DDR-init blob; recovers over USB. **No proven KiCad board with it was found.** Expect two spins.
- **The GPU is the open question for the RK3588**, module or chip: the one open-driver run is from September 2025, 151
  GFLOPS FP16 = 75 GMAC/s. Of that the matched grid needs 8-16 % at 20-30 kHz, 39-76 % at 30-50 kHz [C]; the fixed
  grid 55 %. No run with a 2026 Mesa was found.
- **The Radxa CM5's socket** (its schematic V2.21; every pin beside the Pi CM5's in `../radxa-cm5-pins.csv`): three 100-pin
  Hirose DF40C-100DP, the Pi's two and `J1`. Of the 200 shared places 114 are the same, 36 partly, 50 not.
  - Supply 3.6-5.2 V, best 4 V, 3 A: Radxa warns of audible hum at 5 V. For us that is a reason, not a remark.
  - Both USB host ports and USB 3 are on `J1` only; the other two connectors have one USB 2, also used for flashing.
  - `GPIO1` is 1.8 V. JTAG on pins 24, 28, 30, 31: 3.3 V here, GPIOs on the Pi and the CM-Q64.
  - Power key pin 99 (Pi 92; 92 is reset here); maskrom 93; pin 78 is a 3.3 V **output**.
  - Ethernet PHY on the module, magnetics on the carrier. No Wi-Fi, codec or clock chip on it. 41 x 56 mm.
  - Upstream Linux has a device tree for it with Radxa's IO board: HDMI, Ethernet, GPU, USB; no DSI, no audio.
  - One carrier can take it, the Pi CM5 and probably the CM-Q64: supply 4 or 5 V and the power key selectable.
- **To time our software**: Radxa CM5 8 GB $219, its IO board $27, cooler $7.50, 12 V supply $9: **about $262** (4 GB:
  $202). No cheaper RK3588 board was confirmed. No open-driver speed figure from 2026 was found.
- CM-Q64: product brief is now 1.0; the product page says 0 to 60 C.

[arace]: https://arace.tech/products/radxa-dragon-q6a
[allnet]: https://shop.allnetchina.cn/products/radxa-dragon-q6a
[ameridroid]: https://ameridroid.com/products/radxa-dragon-q6a

## 7. Test, and what would change this

**Cheapest test: one Q6A** (about $140-185) and, beside it, the CM3588 already planned, both on
current mainline and Mesa. No array needed.

| Step | Confirms QCS6490 | Refutes |
|---|---|---|
| vkpeak | within 20 % of section 1 | far lower |
| Complex matrix product, 208 x 4800 x 11 bins, FP16, 25/s, 30 min | under 30 % of GPU time, no throttling | over 60 % |
| Wall power with that load, screen off, UVC and Ethernet running | 6 W or less | over 7 W |
| DSI panel (or HDMI) with touch; H.264 record; 799 Mbit/s UDP for 1 h | all work | DSI or venus needs real driver work |

| If | Then |
|---|---|
| RK3588 reaches 40 % or less of GPU time for 41 GMAC/s on current Mesa | RK3588 is fine for the 10 kHz band; prefer it if boot openness matters more than headroom |
| Closed signed boot firmware is unacceptable | RK3588 |
| CM-Q64 stays unsold, and Q6A stock does not recover | RK3588 for the product, Q6A for development |
| Both GPUs disappoint | matched grid on the CPU, or an x86 board |
| Hardware H.264/H.265 is not needed (MJPEG will do) | one point less for QCS6490 |

## 8. Not checked

- No hardware. All GPU figures are synthetic, from others, on different Mesa versions.
- Turnip conformance on Adreno 643, Rusticl on it, sustained speed and thermals.
- Boot time and suspend on either board. Q6A operating temperature.
- Q6A power under GPU load: the figures found are idle and CPU or unstated load.
- CM5, i.MX 95, AM67A/AM69A, Genio kernel status; Genio and AMD GPU speed; Jetson power.
- Other Qualcomm parts (IQ-8275, IQ-9075, 8cx Gen 3): assumed over budget or power.
- Whether a kernel accepts UVC, DSI and our panel together on either board.
- Several figures below come from search summaries, not the page itself: prices [S:q6aws]
  [S:q6aus] [S:iota] [S:jet] [S:genio] [S:aaeon] [S:firefly] [S:mnt6490], power [S:q6apwr]
  [S:iotapwr] [S:mupwr], and [S:turnip] [S:nerves] [S:ql2] [S:q6afw]. Recheck before buying.

## Sources

| Key | Source |
|---|---|
| arch | `docs/research/architecture-options.md` |
| ds | `docs/datasheets/RK3588.md` |
| linux | https://raw.githubusercontent.com/torvalds/linux/master/Makefile |
| rkst | https://gitlab.collabora.com/hardware-enablement/rockchip-3588/notes-for-rockchip-3588/-/blob/main/mainline-status.md |
| cmdts | `rk3588-friendlyelec-cm3588.dtsi`, `-nas.dts`, in https://github.com/torvalds/linux/tree/master/arch/arm64/boot/dts/rockchip |
| q6adts | https://raw.githubusercontent.com/torvalds/linux/master/arch/arm64/boot/dts/qcom/qcs6490-radxa-dragon-q6a.dts |
| fp5 | https://raw.githubusercontent.com/torvalds/linux/master/arch/arm64/boot/dts/qcom/qcm6490-fairphone-fp5.dts |
| q6avk | https://docs.radxa.com/en/dragon/q6a/system-config/vulkan |
| panvk | https://blog.yazawaniko.com/index.php/archives/307/ |
| libmali | https://gist.github.com/allanmac/d1711d77008af979a93042895f48aed8 (driver string g24p0, Arm's) |
| mesa | https://docs.mesa3d.org/drivers/panfrost.html |
| rusticl | https://phoronix.com/news/Mesa-Rusticl-Panfrost-Default |
| kraid | https://www.collabora.com/news-and-blog/news-and-events/panfrost-is-now-using-kraid.html |
| mali-mm | https://github.com/ggml-org/llama.cpp/pull/15800 |
| clk | https://forum.radxa.com/t/16-more-gpu-performance-for-panthor/25260 |
| fosdem | https://archive.fosdem.org/2026/events/attachments/KLFW73-no-line-like-mainline-rockchip/slides/267550/no-line-l_vrjwxmj.pdf |
| collab | https://www.collabora.com/news-and-blog/news-and-events/rockchip-rk3588-upstream-support-progress-future-plans.html |
| vepu | https://github.com/rcawston/rockchip-rk3588-mainline-patches |
| rkvenc | https://github.com/simonswine/rockchip-rk3588-rkvenc |
| mnt | https://community.mnt.re/t/module-power-and-performance-benchmarking/2398 |
| fe | https://www.friendlyelec.com/index.php?route=product/product&product_id=294 |
| root | https://rootcommit.com/2026/board-bring-up-radxa-dragon-q6a-with-mainline-linux-and-yocto/ |
| q6asch | https://dl.radxa.com/dragon/q6a/hw/radxa_dragon_q6a_schematic_v1.21.pdf |
| q6adl | https://docs.radxa.com/en/dragon/q6a/download |
| q6apin | https://docs.radxa.com/en/dragon/q6a/hardware-use/power-header |
| q6apatch | https://ratatoskr.run/linux-arm-msm/2026/05/17017934/t |
| q6afw | https://docs.radxa.com/en/dragon/q6a/low-level-dev/spi-fw |
| q6apwr | reviews, among them https://sbcwiki.pages.dev/news/articles/radxa-dragon-q6a-unboxing-and-first-look |
| tiny | https://www.tinytronics.nl/en/development-boards/single-board-computers/radxa-dragon-q6a-qcs6490-8gb |
| q6aws | https://www.newegg.com/p/3C6-012R-02481 |
| q6aus | https://ameridroid.com/products/radxa-dragon-q6a |
| qlong | https://www.qualcomm.com/products/internet-of-things/product-longevity-program ("commercially reasonable efforts", conditions apply) |
| ql2 | https://www.cnx-software.com/2026/06/19/qualcomm-promises-a-major-reset-with-upstream-first-qualcomm-linux-2-0-for-dragonwing-iot-platforms/ |
| nerves | https://github.com/monoflow-ayvu/nerves_system_dragon_q6a |
| turnip | https://github.com/ArborPopuli/termux-harness |
| cmq64 | https://dl.radxa.com/cm-q64/docs/radxa_cm_q64_product_brief.pdf |
| cmq64news | https://linuxgizmos.com/radxa-previews-qualcomm-based-cm-q64-and-vmarc-q9075-compute-modules/ |
| firefly | https://www.firefly.store/products/core-6490l-qcs6490-ai-system-on-module |
| mnt6490 | https://shop.mntre.com/products/mnt-quasar-6490-processor-module |
| iota | https://ameridroid.com/products/lattepanda-iota-n150-sbc-8gb-64gb , https://www.dfrobot.com/product-2989.html |
| iotapwr | https://the-diy-life.com/lattepandas-new-iota-sbc-a-palm-sized-n150-board-for-makers/ |
| mu | https://www.dfrobot.com/product-2820.html |
| mupwr | https://www.cnx-software.com/2024/07/30/lattepanda-mu-intel-n100-som-and-carrier-board-review-part-2-ubuntu-24-04/ |
| cm5 | https://www.raspberrypi.com/products/compute-module-5/ |
| jp | https://forums.developer.nvidia.com/t/jetpack-7-2-jetson-software-goes-agentic-with-jetson-linux-39-2/372060 |
| jet | https://www.cnx-software.com/2026/07/22/nvidia-increases-the-price-of-jetson-modules-and-devkits-by-up-to-101/ |
| imx95 | https://www.nxp.com/docs/en/data-sheet/IMX95IEC.pdf |
| ti | https://www.ti.com/product/AM69A |
| genio | https://www.digikey.com/en/product-highlight/m/mediatek/genio-700-soc , https://genio.mediatek.com/genio-700 |
| aaeon | https://eshop.aaeon.com/com-express-type-6-amd-ryzen-embedded-r2000-com-r2kc6.html |
