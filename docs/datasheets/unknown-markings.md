# Open markings from the CRY8124 teardown

Sources are PDFs in `.local/datasheets/`; board crops read from the teardown video (25-frame average).
Supply figures 2026-12-24, price at 1 / 100.

| Marking on board | Match | Certainty | Evidence |
|---|---|---|---|
| `KY5150 TI52M`, SOIC-8, x4 | TI LP2951-50D, 5 V 100 mA LDO, input to 30 V | marking confirmed | [1] |
| `82053 D31B4P` (U1) | Powlicon PL82053, 40 V 3.5 A sync buck, ESOP-8 | marking confirmed | [2] |
| MPS `3820` (U2, U4), read before as `3420` | MPS MPM3820, 6 V 2 A buck module with inductor | good | [3] |
| `4302` (U30, U35), read before as `1302` | TI TPS54302, 4.5-28 V 3 A sync buck, SOT23-6 | good | [4] |
| `L233KB.. GD ARM` (U33) | GigaDevice GD32L233KBQ6, QFN32, 128 KB | good | [5] |

1. `LP2951.pdf`, TI SLVS582L (rev. June 2026), package addendum: LP2951-50D marking KY5150.
   https://www.ti.com/lit/ds/symlink/lp2951.pdf. `TI52M` and `A70F/G` taken as TI date/lot codes (our guess).
   What the four rails feed is not traced. LP2951-50DR C109380: 17780, about $0.32 / $0.26 (JLCPCB).
2. `PL82053.pdf`, DS-PL82053 Rev. 1.0, section 6: top marking 82053. Recommended VIN 4.6-33 V (40 V abs max),
   450 kHz fixed, FB 0.8 V. https://atta.szlcsc.com/upload/public/pdf/source/20240906/A01B65BBFCF440F5E16979D0837C5C03.pdf
   `D31B4P` taken as date/lot. C41381879: 195, $0.43 / $0.25. China-only: use TPS54302 / TPS54620 instead.
3. `MPM3820.pdf`, MPS Rev. 1.21, ordering information: top marking `MPYW / 3820`, QFN-20 3x5 mm, 2.7-6 V,
   fed from a pre-regulated rail. Board: two identical QFNs, first line reads like `MPYY`, no external
   inductor, which fits. The digit reading is ours at the limit of the video.
   https://datasheet.lcsc.com/datasheet/pdf/002ee818cc49e011a2c97fcb6c45716d.pdf
   MPM3820GQV-Z C6675413: 70 (JLCPCB), $2.31 / $1.89.
4. `TPS54302.pdf`, TI SLVSDG6C (rev. March 2026), package addendum: TPS54302DDC marking 4302. 400 kHz fixed,
   FB 0.596 V. https://www.ti.com/lit/ds/symlink/tps54302.pdf. Each has its own 10 µH inductor, which fits.
   First digit is soft in the video; pinout not traced. TPS54302DDCR C311983: 31185, about $0.25 / $0.20
   (JLCPCB). TI: Active. Reusable.
5. `GD32L233.pdf`, GigaDevice Rev. 2.0, Table 6-1: GD32L233KBQ6 is QFN32 with 128 KB (K8Q6 is 64 KB). Board
   shows 8 pins a side; `KB` read from the video. C5178415: 577, $1.92 / $1.41 at 1 / 10.
   https://datasheet.lcsc.com/datasheet/pdf/45ba813f918ffc8c88634e1457547a5c.pdf

sha256:
- LP2951.pdf e814631a5d3cf49d39793c52568bffd7d3dfd8c3880600c9a1e187c043a5ac28
- PL82053.pdf 1c17c7b49497a50935237114db979e951a5ea55f908e4f88f1ff17fd253aff77
- MPM3820.pdf 3ba10d1b529bdf41c19aa2ec3c539b062bc127ed06ae7ed1b68756640098c4d3
- TPS54302.pdf d81679ba6ba0a366e372ff8184c4e4b6c20383bdad41c90d636b75d097ae51b8
- GD32L233.pdf 677a62769dbe645b37ef43d3e22d07bb2d927a6116f9bc82914c2b716738e66d
