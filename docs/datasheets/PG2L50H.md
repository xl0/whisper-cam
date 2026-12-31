# PG2L50H: Pango Logos2 FPGA, 28 nm, 35.8k LUT6, 4 x 6.6 Gbit/s lanes, PCIe Gen2 x4; FBG484 23 x 23 mm, 1.0 mm

Source: `PG2L50H.pdf` = DS04001 "Logos2 Family FPGAs Device Datasheet" V2.1, 13.07.2023 (52 pages,
English), sha256 `ca64f6ae2e2cdbdd1c6976c89e5f99da98d2e15e5e92ac0d2841c92a253e234a`, fetched
2026-12-23 from https://www.pangomicro.com/en/uploads/13964872_1729131653.pdf.
Also read: UG040005 Configuration User Guide V1.3 (96 pages, English), sha256
`326794cd880ea789cc3bb2fd5d8369e59a7bea508b1d7b10ba16e064cccb6c27`,
https://www.pangomicro.com/en/uploads/69345021_1729131793.pdf.

`PG2L50H-6IFBG484` (the CRY8124's marking): Logos2, ~50k, H = with transceivers, speed -6,
industrial -40..100 C Tj (Figure 1-1).

## Resources (Tables 1-1, 1-2; CLM, DRM, APM in 1.3)
| Item | Amount |
|---|---|
| Logic | 35,800 LUT6 (53,700 "LUT4"), 71,600 FF, 593.75 Kb distributed RAM |
| Block RAM | 85 x 36 Kb (3,060 Kb); each splits into 2 x 18 Kb |
| DSP (APM) | 120: 25 x 18 signed with pre-adder, 48-bit accumulate; 460 MHz fully registered at -6 (Table 5-4) |
| PLL | 5 GPLL + 5 PPLL |
| ADC | 12-bit 1 MS/s with temperature and rail monitor |
| Transceivers | 4 lanes (one HSSTLP), 0.6-6.6 Gbit/s at -6, 5 Gbit/s at -5 (Table 7-4) |
| PCIe | 1 hard core, Gen2 x4; core clock 250 MHz, user 125 MHz (Table 8-1) |

| Package | User I/O | Lanes |
|---|---|---|
| FBG484, 23 x 23 mm, 1.0 mm | 250 | 4 |
| MBG324, 15 x 15 mm, 0.8 mm | 210 | **0: no PCIe** |

## Interfaces
- All I/O is high-range, VCCIO 1.2-3.3 V per bank: LVCMOS 12/15/18/25/33, LVTTL, PCI33, SSTL,
  HSTL, LVDS, BLVDS, Mini-LVDS, PPDS, RSDS, TMDS (Tables 3-1 to 3-3).
- LVDS at -6: 625 Mbit/s SDR, 1250 DDR with 4:1-8:1 SERDES; **-5 is "TBD"** (Table 5-1).
- Soft memory interface at -6: DDR3 1066, DDR3L / DDR2 / LPDDR2 667 Mbit/s (Table 5-2).
- Transceiver reference clock 60-330 MHz, AC coupled with 100 nF; data lines 100 ohm, 100 nF
  (Tables 7-3, 7-5).

## Configuration
- SRAM based, loaded at every power-up: JTAG, master SPI (1/2/4/8 bit), slave serial, slave
  parallel (1.3.7). CFG_CLK at most 40 MHz; its frequency tolerance is +-50 % (Table 4-11).
- Power-on reset at most 66 ms, program latency 6 ms (Table 4-10), before loading starts.
- Winbond W25Q8 to W25Q256 and Micron N25Q32-512 are tested (UG040005 Table 2-7). The CRY8124's
  W25Q256JV (32 MB) is far more than needed.
- **Bitstream size of the PG2L50H: not published**; UG040005 Table 3-3 lists only PG2L100H,
  3.61 MB.
- Compression, AES-256-GCM, RSA-2048 signing, multi-image fallback, watchdog (1.3.7).

## Limits and supplies
| Rail | Recommended | Abs. max | Quiescent, PG2L50H (Table 2-5, 85 C) |
|---|---|---|---|
| VCC (core) | 0.95-1.05 V | 1.1 V | 275 mA |
| VCC_DRM | 0.95-1.05 V | 1.1 V | 6.5 mA |
| VCCA (aux) | 1.71-1.89 V | 2.0 V | 55 mA |
| VCCIO | 1.14-3.465 V | 3.6 V | 6.6 mA |
| HSSTAVCC | 0.97-1.03 V | 1.21 V | - |
| HSSTAVCCPLL | 1.17-1.23 V | 1.32 V | - |

(Tables 2-1, 2-2, 7-1, 7-2.) Also VCCB (key backup, 1.0-1.89 V) and VCCADC.
- Order: VCC, VCC_DRM, VCCA, VCCIO up, reverse down (recommended). VCCIO - VCCA above 2 V for
  under 100 ms (2.6.1). Ramps 0.2-50 ms (Table 2-6).
- Start-up current, per rail: quiescent + 150 mA (VCC), + 70 (VCC_DRM), + 50 per bank (VCCIO),
  + 40 (VCCA) (Table 2-7).

## Tools, licence, documentation
- Pango Design Suite (PDS), Windows and CentOS 7.3; download page showed 2024.2-SP2:
  https://www.pangomicro.com/en/resources/software/pds/ (read through a page fetcher).
- Licence: account and application. A third party reports a node-locked (MAC) licence valid three
  years, approved in hours after a few days for the account, and a licence-free "Lite" trial for
  PGL50H and smaller: https://metebalci.com/blog/chinese-fpga-vendors-boards-and-tools/ (second
  hand; neither cost nor PG2L50H coverage is stated by any source read).
- Datasheet and configuration guide are in English. The vendor lists user guides for HSSTLP
  (UG040008), I/O (UG040006), hardware design (UG040012) and a package file PK04005 for this
  part in FBG484: https://www.pangomicro.com/en/product/logos_family/195.html. Their download
  links are script-only and **were not obtained**.

## Buying
- **Stock:** JLCPCB lists 100 at $17.71 (C44407746, seen 2026-12-24 for
  `../research/architecture-options.md`; not checked again here). LCSC refused scripted search.
- Pango's distributors are Chinese and Hong Kong firms:
  https://www.pangomicro.com/en/partner/distributor/
- A core board "盘古50Pro" with this part in FBG484 is sold by 小眼睛半导体 on Taobao, no price
  shown: http://pangomicro.com/open/4293.html

## Nearest Artix-7: XC7A50T (our comparison; no source calls them equivalent)
| | PG2L50H FBG484 | XC7A50T FGG484 |
|---|---|---|
| LUT6 | 35,800 | 32,600 (8,150 slices x 4) |
| Block RAM, 36 Kb | 85 | 75 |
| DSP 25 x 18 | 120 | 120 |
| Lanes / PCIe | 4 / Gen2 x4 | 4 GTP / Gen2 x4 |
| I/O | 250 | 250 |

XC7A50T figures: AMD DS180, "Artix-7 FPGA Feature Summary" and package tables. Pin compatibility
was **not** checked.

## What the design would rely on
- 26 TDM data lines, or 104 PDM data lines plus clocks, fit 250 I/O in FBG484.
- About 80 MB/s out over PCIe: one Gen2 lane carries about 500 MB/s before protocol overhead
  (inferred from 5 GT/s 8b/10b).
- PCIe to an RK3588: the FPGA is the endpoint; the core and Pango's IP do it (IP not examined).

## Easy to get wrong
- MBG324 has no transceivers.
- Six rails, two of them only for the transceivers.
- A PCIe host enumerates soon after power-up: power-on reset alone takes up to 66 ms (Table 4-10),
  then the bitstream loads. Plan quad SPI or a PCIe rescan.
- The datasheet is not Xilinx DS181: -5 entries say "TBD", input capacitance is "TBD".

## Not checked
- Pinout, bank map, which banks have what (PK04005); transceiver and PCIe user guides; DMA IP
  licence and Linux driver; errata; the RK3588 link in practice.
- Power under load: PDS has an estimator.
- DR variant (0.9 V core, note in 1.1); which rail powers the LVDS outputs at which VCCIO.
