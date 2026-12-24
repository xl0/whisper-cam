# RK3588 compute modules an individual can buy (checked 2026-12-24)

Needed: PCIe to the FPGA (80 MB/s: one lane is enough), a camera (MIPI CSI), a screen (MIPI DSI),
a published pinout or schematic. SoC facts: `RK3588.md`.

**Recommendation: FriendlyElec CM3588, 8 GB, $239.** Full RK3588, in stock in an individual's
shop, module schematic + pinout + carrier design files openly downloadable, device tree in
mainline Linux. Take the 4 GB at $149 only for bring-up (our choice of RAM, not a requirement
from a source).

## Comparison
| Module | SoC | Connector | PCIe | DSI / CSI | Price (USD), stock | Documents | Mainline dts |
|---|---|---|---|---|---|---|---|
| **FriendlyElec CM3588** | RK3588 | 4 x DF40C-100DP (400 pins) | 3.0 x4 (splittable) + 2 x 2.1 x1 | 2 x DSI 4-lane / 2 x D/C-PHY 4-lane + 2 x D-PHY | 149 (4/64), 239 (8/64), in stock [f] | schematic, pinout, DXF, carrier schematic [fw] | yes (CM3588 NAS) |
| FriendlyElec CM3588 Plus | RK3588, LPDDR5 | as above | as above | as above | 358 (16/64), +87 for 32 GB, in stock [fp] | schematic, DXF [fw] | not checked |
| Turing RK1 | RK3588 | 260-pin SO-DIMM (Jetson) | 3.0 (x4 per shop) | listed, but the docs contradict themselves on DSI lanes [t2] | 379 / 519 / 1049 (8/16/32 GB), **all out of stock** [t] | no schematic found | yes |
| Mixtile Core 3588E | RK3588 | 260-pin SO-DIMM (Jetson TX2 NX) | 3.0 x4 + 2.1 x1 | **no DSI listed** / 3 x 4-lane CSI | 132-338, stock not shown [m] | datasheet, schematic V1.1.0, pin comparison [m2] | none found |
| Radxa CM5 | RK3588S2 | 3 x board-to-board (CM4-like) | **2.1 only**, 2 x x1 | DSI 4 + 2 lane / CSI 4 + 2 lane [r] | no list price; reseller snippets: 188 (4/32), 194 EUR (8/64, out of stock) [r2] | schematic V2.21, pinout xlsx, DXF, IO board sources [rd] | yes (IO board) |
| Orange Pi CM5 | RK3588S | 3 x DF40C-100DP | 2.1 only, 2 x x1 (shared with USB 3 / SATA) | DSI 4 + 2 lane / CSI 4 + 2 x 2 lane [o] | 90 (8/32) at 2024 launch; a third party saw 256 on Amazon, April 2026 [o2] | schematic and mechanical on Google Drive [o] (not opened) | yes (base board) |
| Firefly Core-3588J | RK3588 | 314-pin edge (**unverified**) | not obtained | not obtained | 229 (4/32), 309 (8/64) at 2022 launch [y] | **not obtained** | none found |

- "Mainline dts": a board file for the module is in Linux `master` (7.4) on 2026-12-24 [k]. It
  does not mean every block works: see the software table in `RK3588.md` (no ISP, no encoder).
- All ship a Rockchip vendor kernel; FriendlyElec's images are 6.1.y (Debian, Ubuntu, Android) [fw].

## CM3588: what matters to a carrier
From `CM3588-pinout.pdf` (V1.0, 2023/11/28, 12 pages, sha256
`a7de8e3a5cdb048c0096a4ba7a428797b2af043c7b357666de26da323a3920bc`) and the wiki [fw].
The schematic is `CM3588-schematic.pdf` (2309, sha256
`a32b69eed91f13a98e1c33b3ba4467ae4b2282b6a8d9fe28fde8bc493e6ac568`), not reviewed.

- Module 55 x 65 mm, 6.6 mm stacked; mate DF40HC(3.0)-100DS; 5-20 V in, 20 W at most; 0-70 C.
- PCIe 3.0 on CON3: **the carrier supplies the 100 MHz reference** (PCIE30_PORTx_REFCLKP/N_IN are
  inputs), so one clock generator feeds the module and the FPGA.
- AC coupling: PCIe 3.0 TX capacitors are on the module, RX ones are the carrier's job. The 2.1
  ports are the same, but give a reference clock out (PCIE20_x_REFCLK).
- DSI on MIPI_DPHY0_TX / DPHY1_TX (CON2); CSI on CON1 and CON2.
- **Rated 0-70 C.** The CRY8124 operates from -20 to +50 C: below 0 C is outside this module's
  rating.

## Not checked
- CM3588 carrier design in detail; which PCIe split and DSI panel its kernel accepts out of the box.
- Shipping, taxes, long-term supply; no module maker's longevity statement was found.
- Firefly: its shop refused (HTTP 429), the product and wiki URLs tried gave 404 or a bad
  certificate. The CRY8124's J1 is a 314-pin edge socket, so its module may follow Firefly's
  pinout: a guess to check.
- Boardcon, ArmSoM AIM7 and other SO-DIMM modules were not examined.
- Prices marked "snippet" or third party come from search results, not the seller's page.

## Sources
- [f] https://www.friendlyelec.com/index.php?route=product/product&product_id=294
- [fp] https://www.friendlyelec.com/index.php?route=product/product&product_id=299
- [fw] https://wiki.friendlyelec.com/wiki/index.php/CM3588 (page fetcher)
- [t] https://turingpi.com/product/turing-rk1/
- [t2] https://docs.turingpi.com/docs/turing-rk1-specs-and-io-ports (page fetcher)
- [m] https://www.mixtile.com/store/som/core-3588e/ ; [m2] https://www.mixtile.com/core-3588e/
- [r] https://radxa.com/products/cm/cm5
- [r2] search results for neven7.eu and Newegg listings; the seller pages refused fetches
- [rd] https://docs.radxa.com/en/som/cm/cm5/download ; pinout
  https://dl.radxa.com/cm5/v2210/radxa_cm5_v2210_pinout.xlsx
- [o] http://www.orangepi.org/html/hardWare/computerAndMicrocontrollers/details/Orange-Pi-CM5.html
- [o2] search results: cnx-software.com (2024-07-03), specpicks.com/product/B0D9H9YB5Q
- [y] search results (launch prices)
- [k] https://raw.githubusercontent.com/torvalds/linux/master/arch/arm64/boot/dts/rockchip/Makefile
