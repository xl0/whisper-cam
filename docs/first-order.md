# First order: everything that settles an open question before the main boards
Checked 2026-12-24. **Nothing is ordered.** USD unless marked, without shipping and tax. Tags: **[P]**
price or stock read on the shop's page, **[s]** search summary only (page not opened), **[L]** LCSC
product data, **[C]** calculated here, **[E]** estimate. **Final** = also goes into the camera.
**Before clicking:**
- **The tile is not drawn** ([`tile-requirements.md`](tile-requirements.md)): it cannot go in the same
  round until it is. Its board and part prices are estimates.
- **SPH0641LU4H-1 is gone from LCSC** ("part not found" for C2879853). DigiKey has it [P]; JLCPCB
  must take it by consignment or global sourcing: **not checked, ask first**.
- **The DeWalt terminal block is unproven** (only a buyer's review says 8 pins, [s]). **Q6A 8 GB:
  in stock nowhere we looked.**

## 1. Tile (7 boards: 5 at 1.0 mm, 2 at 1.6 mm): $752
| Item | Qty, why | Sum | Shop, stock | Settles |
|---|---|---|---|---|
| SPH0655LM4H-1, C22376158. **Final** | 120: 112 + 8 spare | $58 | [LCSC][l55] 1843 [L] | tile 1-7 |
| SPH0641LU4H-1 | 120, the same | $261 | [DigiKey][lu] 52805 [P] | tile 8 |
| 100 nF C0G 1206, C170182. **Final** | 250: 224 + spare | $28 | LCSC 75575 [L] | |
| LMK1C1104PWR, C1855734. **Final** | 15: 14 + 1 | $18 | LCSC 9246 [L] | |
| LDO TPS7A9001DSKR, C840111 (our pick) | 8: 7 + 1 | $13 | LCSC 16036 [L] | 3.3 / 1.8 V |
| Resistors, 2 x 15 SMT headers, test points | for 7 | $15 [E] | LCSC, not picked | |
| PCB 100 x 100, 4 layers, assembly, X-ray | 5 + 2, two orders | $250 [E] | [JLCPCB](https://jlcpcb.com) | yield |
| Colorlight i5 v7.0 **with** extension board | 1 | $30 [s] | [AliExpress][i5], not checked | gateware |
| Ethernet adapter PCB [colorlight-eth][eth] | 5, fab minimum | $8 [E] | JLCPCB, Gerbers in repo | stream |
| RJ45 with magnetics, TRP 2250013-4 | 2: one board | $20 [s] | [Newark][mj] 818; Mouser 1239 | |
| 2 x 15 right-angle headers, male and female | 2 each | $3 [E] | with the jacks | |
| Ribbons 2 x 15, 10 cm; USB-C cable | 2 + 1 | $8 [E] | any | |
| Front samples (below) | 1 set | $40 [E] | made to order | risk 7 |

- **No JTAG adapter**: the extension board has one (CMSIS-DAP: openFPGALoader `colorlight-i5`).
- Alternatives: i9 v7.2 if the 25F is too small; SPH0655 in all places loses question 8 only.
  LDO, adapter: no alternative checked. The adapter was drawn for the i9, same extension board.
- **Front samples**, drawn with the tile: mesh 32 rayl (Acoustex 032) and 90-160 rayl (ask
  [SAATI](https://www.saati.com); no shop found); gaskets 0.3 and 0.5 mm; plates 0.5 mm steel with
  2.5 mm holes, 1 mm with 2 mm, 2 mm countersunk; one ePTFE vent ([`device.md`](device.md) 7).

## 2. Host: $273
| Item | Qty, why | Sum | Shop, stock | Settles |
|---|---|---|---|---|
| Radxa Dragon Q6A **8 GB**. **Final** | 1 | $160 [s] | [Allnet][an] sold out | risks 4, 10 |
| NVMe SSD M.2 **2230**, 256 GB. **Final** | 1 | $40 [E] | any, not checked | boot, saving |
| 12 V 3 A adapter, for `J21` | 1 | $12 [E] | any | power-on |
| USB-C PD charger that offers **12 V** | 1 | $15 [E] | Radxa PD 30W or any | PD input |
| Heatsink: [Radxa Armor Case 7056A][hs] | 1 | $20 [E] | price, stock not given | 30 min test |
| `J21` mate: 1 x 3 housings **2.54 mm**, crimps | 3 + wire | $5 [E] | any | `J21` |
| USB-serial adapter, **3.3 V** | 1 | $8 [E] | any | boot time, UART6 |
| 2 Ethernet cables; jumpers F-F | | $13 [E] | any | rate, JTAG |

- Q6A elsewhere: [TinyTronics][tt] EUR 121 with tax, 2-4 weeks [P]; [Arace][ar] $95, sold out [P].
  Alternative: 6 or 12 GB, if it comes first. Storage: microSD; UFS boot needs resistor rework.
- **`J21` is 2.54 mm**: 3 holes scaled off Radxa's [placement drawing][pl] [C]. Buy also a 3-way JST
  XH (2.5 mm) lead in case. Meter pin 1 before plugging. **Never USB-C and `J21` power together.**

## 3. Screen, camera, cables: $191
| Item | Qty | Sum | Shop, stock | Settles |
|---|---|---|---|---|
| Waveshare 8DP-CAPLCD. **Final** | 1 | $74 [P] | [Waveshare][ws], stock not shown | DDC, PWM, noise |
| Arducam B0201, 1 m USB cable. **Final** | 1 | $72 [P] | [RobotShop][rs] special order | lens, latency |
| HDMI flat ribbon, 90 degree plugs, both ways | 1 kit | $20 [E] | FPV cable sellers | case depth |
| USB-C right-angle cables: touch, power | 2 | $15 [E] | any | case depth |
| 5 V 2 A USB supply for the screen | 1 | $10 [E] | any | |

- Screen elsewhere: RobotShop $69.99, 1 left [s]; Pi Hut GBP 77 [s]. In the box: 1 m HDMI flat
  cable, USB-A to C cable, HDMI adapters [P]. Outdoor screen ([`device.md`](device.md) 3): not now.
- Camera elsewhere: [Welectron][we] EUR 63.90 with tax, "soon in stock" [P]. Plug directions: check
  Waveshare's STEP file first, or buy both.

## 4. Battery and dock: $162
| Item | Qty, why | Sum | Shop, stock | Settles |
|---|---|---|---|---|
| DeWalt 2 Ah: DCB203 (US) or DCB183 (EU). **Final** | 1 | $60 [E] | [Burns][bt], [PTW][ptw] | contacts |
| DeWalt charger DCB107 / DCB115 (if none) | 1 | $35 [s] | Walmart $20-35 | |
| Terminal block for DCB112/115 chargers | 2 packs, 2 sellers | $25 [s] | [eBay][tb] $12.69 for 2 | dock choice |
| 5 A fuse and holder, 1 k resistors, fine probes | 1 set | $12 [E] | LCSC C151093 | safe probing |
| Printed copy of the pack rails | 1 | $10 [E] | own printer or service | fit, latch |
| Open-tap bench: BQ7791500 (C2876946) on adapters | 3 chips | $20 [E] | LCSC 229 (`power.md`) | open tap |

- Pack: Burns $169 for **two** DCB203, in stock [P]; PTW DCB183 GBP 29.95 with tax [s]. Far cheaper
  offers may be copies. Second choice if the contacts fail: Makita LXT.
- Block also on Amazon, AliExpress (refused: not checked); or take it out of a genuine charger.
  Open-tap parts: also TSSOP-24 adapters and the values of [`power.md`](power.md) 4.

## 5. Power: $306
| Item | Qty, why | Sum | Shop, stock | Settles |
|---|---|---|---|---|
| TI TPS62933EVM | 2: 12 V and 5 V | $135 [P] | [DigiKey][e62] 9 | loop, ripple |
| TPS62933FDRLR, C5219272. **Final** | 5: 2 + spares | $6 [L] | LCSC 3702 | |
| TI TPS25947EVM | 1 | $140 [P] | [DigiKey][e25] 64 | eFuse |
| Polymers 100 uF C45406488, 330 uF C133476. **Final** | 5 + 5 | $3 [L] | LCSC 11575, 965 | loop |
| 8.2 uH C167222, 22 uF 35 V, TVS, resistors | | $6 [E] | LCSC (`power.md` 8) | |
| Load-step parts: MOSFET, power resistors | | $10 [E] | any | |
| Adafruit HUSB238 breakout 5807 | 1 | $6 [P] | [Adafruit][pd], in stock | PD chargers |

- **Same loop?** The EVM carries the plain TPS62933 (500 kHz, 6.8 uH, 2 x 22 uF) [P]. The datasheet
  gives one internally compensated design for the family; F differs in forced PWM. **Swap the chip**
  (same SOT583), set `RT`, divider, inductor to `power.md` 3, fill `C3`. `TP10` injects for a Bode plot.
- EVM elsewhere: DigiKey UK GBP 43.64, Mouser $67.27 (old) [s]. eFuse EVM: DigiKey NL EUR 128.65 [P];
  its variant was not checked: may need TPS259470A C3662799. Second capacitor source: C840172.
- TI note SLUAAG4 gives about 120 uF as a ceiling in its example [s]: **read it first**; 330 uF
  is well above.

## 6. Controls (measured with the tile's microphones): $73
| Item | Qty, why | Sum | Shop, stock | Settles |
|---|---|---|---|---|
| EC11E1834403 detentless, C361165. **Final** | 3: 2 + 1 | $6 [L] | LCSC 1306 | noise, feel |
| TMR sticks C52677830, C49564904. **Final** (one) | 1 + 1 | $7 [L] | LCSC 130, 58 | noise, size |
| DRV5055A3 C266128, magnets, springs. **Final** | 3 | $10 [E] | LCSC 9196 | trigger |
| Alps SKRHABE010 C139794 (clicks: the yardstick) | 5 | $4 [L] | LCSC 5562 | noise |
| Silicone keypad Adafruit 1611 | 1 | $5 [P] | Adafruit: out of stock | mat |
| Casting silicone trial kit, carbon pills | 1 | $35 [E] | not checked | mat, glove |
| M2 soft grommets (flight controller). **Final** | 20 | $6 [E] | FPV shops | grommet size |

## 7. Test equipment if not owned; also multimeter, calipers, a photodiode (BPW34)
| Item | Cheap | Good |
|---|---|---|
| Air jet (needle, regulator, gauge, compressor), spark, foam box, thermometer, jig | $120 [E] | same |
| 2 x Murata MA40S4S, 40 kHz (not for new designs) | $12 [s] | same |
| Reference microphone | none: relative only | used PCB 378C01 $750-999 [s], supply $20 |
| Digitiser for it | - | [Cosmos ADC][cos] EUR 299 with tax, "discontinued" [P] |
| SensComp 604142, 20-100 kHz | - | **10 minimum**, $366 [P] ([SensComp][sc]) |
| Scope | Rigol DS1102Z-E $314 [s] | Rigol DHO914S $769 [s]: Bode, generator |
| Bench supplies, **two** (`power.md` 6) | 2 x Korad KA3005P $320 [s] | Siglent SPD3303X-E $459 [s] |
| **Total** | **about $770** | **about $2,800-3,100** |

**Sums:** tile $752, host $273, screen and camera $191, battery $162, power $306, controls $73.
**Total without group 7: $1,757.**

## When it arrives
1. Pack and block: which of the 8 contacts exist and touch; latch. **DeWalt or Makita.**
2. Q6A (a second computer is assumed), mainline kernel from NVMe: `J21`, is the 40-pin header shrouded, free USB ports.
3. Cold boot: phone films button and screen, console logged: **power-on to picture**; over 3 s with Qt the cause reopens LVGL.
4. Screen, camera, 799 Mbit/s for an hour, `host/bench.py`, 30 min: **QCS6490 enough, power, heat.**
5. Screen: DDC, touch, brightness, **backlight PWM frequency**, back-feed into the Q6A.
6. Calipers on the camera: **lens hole and holder before the array outline**; latency.
7. i5 and Ethernet: gateware on silicon; JTAG from the Q6A, GPIO57 at boot, UART6.
8. EVMs: Bode or load steps with 100 and 330 uF, eFuse delay, PD chargers: **carrier layout.**
9. Tile: stuck lines, channel identity, sample-point scan: **PDM timing, assembly yield.**
10. Tile acoustics, bare then front stacks: **part, hole, thickness, front** (test plan 1-3, 5, 6, 8).
11. Tile beside screen, converters, Ethernet, charger, each switched: **noise sources.**
12. Controls worked at 0.3 m from the tile: **switches, stick, encoder, mat** (pass: under 3 dB).

## Could be left out
- TPS25947EVM ($140; capacitors straight on the buck EVM instead). Open-tap bench ($20), right-angle
  cables ($35), casting kit ($35): until dock, case, mat are drawn. Charger ($35) if owned.
- **Keep** the LU4H and the 1.6 mm boards: without them the part and the thickness stay open.

[l55]: https://www.lcsc.com/product-detail/C22376158.html
[lu]: https://www.digikey.com/en/products/detail/syntiant/SPH0641LU4H-1/5332438
[i5]: https://www.aliexpress.com/item/1005007788475037.html
[eth]: https://github.com/DaveBerkeley/colorlight-eth
[mj]: https://www.newark.com/trp-connector-bel/2250013-4/rj45-conn-r-a-jack-8p8c-1port/dp/81AH8640
[an]: https://shop.allnetchina.cn/products/radxa-dragon-q6a
[tt]: https://www.tinytronics.nl/en/development-boards/single-board-computers/radxa-dragon-q6a-qcs6490-8gb
[ar]: https://arace.tech/products/radxa-dragon-q6a
[hs]: https://radxa.com/products/accessories/armor-case-7056a/
[pl]: https://dl.radxa.com/dragon/q6a/hw/radxa_dragon_q6a_components_placement_map_v1.21.pdf
[ws]: https://www.waveshare.com/8dp-caplcd.htm
[rs]: https://www.robotshop.com/products/arducam-1080p-low-light-wide-angle-usb-camera-module-w-microphone
[we]: https://www.welectron.com/Arducam-B0201-1080P-Low-Light-Wide-Angle-USB-Camera-Module-with-Microphone-for-Computer_1
[bt]: https://www.burnstools.com/dcb203-2-20v-2-0ah-li-ion-battery-2-pack
[ptw]: https://www.powertoolworld.co.uk/dewalt-dcb183-18v-xr-slide-2-0ah-li-ion-battery
[tb]: https://www.ebay.com/itm/235770539143
[e62]: https://www.digikey.com/en/products/detail/texas-instruments/TPS62933EVM/15853812
[e25]: https://www.digikey.com/en/products/detail/texas-instruments/TPS25947EVM/14004335
[pd]: https://www.adafruit.com/product/5807
[cos]: https://www.audiophonics.fr/en/devices-hifi-audio-adc/e1da-cosmos-grade-a-balanced-adc-es9822pro-32bit-384khz-p-15762.html
[sc]: https://www.senscomp.com/product/pid-604142-series-600-instrument-grade-ultrasonic-transducer/
