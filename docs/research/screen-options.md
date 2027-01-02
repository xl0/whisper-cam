# A lighter, thinner, less hungry screen

> **A dated record.** Study of 8 in screens driven straight from the computer module, 1 January 2027 (the project's date).
> **What became of it:** nothing decided yet. Nothing was bought, weighed or measured. Not kept up.

Tags: **[S:x]** sourced, key in "Sources". **[C]** calculated here. **[E]** estimated, no source. Prices in USD.

## 1. Conclusions

- **The computer module drives a DSI panel itself**, on pins that are free today (section 2). No scaler board, no HDMI.
- **The 406 g of the present screen is doubtful.** It is the shop's "Weight", which does not say whether the parcel's cables
  and adapters are in it [S:ws8shop]. Built up from its parts it comes to **180 to 245 g** [E] (section 7). The case model
  counts 290 g of screen, 116 g of electronics and 20 g of plugs [S:case]. **Weigh one before deciding anything.**
- **Recommended: Radxa Display 8 HD** on the module's DSI1, with our own backlight driver. It is the only 8 in panel with
  bonded touch found with all of: a published pinout, a mainline panel driver, a vendor's overlay for this very module and
  these pins, and a supply promise (September 2029). It saves some 1.5 W. It is **dimmer** (300 nit against 400), its
  glass is **127 mm wide** (2 mm over the room given), and its weight is **not published**.
- **Runner-up: Waveshare 8-DSI-TOUCH-A.** Glass of the present size (194 x 119), 400 nit, mainline driver, $55, least work.
  But it keeps a metal back and a board of its own, is listed at 466 g, and its backlight's PWM frequency is not
  published.
- **Lightest, not ready: AUO G080UAN02.2** (bare, 1200 x 1920, 460 nit, 70 g) with a cover glass and touch bonded on.
  Nobody was found who sells that bonding in ones.
- **The camera gets no thinner.** The batteries' wells end where the back of the present LCD lies [C, from S:case]. What
  goes is the board behind the middle of the screen, about 9 mm deep there [S:ws8d].

| | Today, as the model has it | Today, likely real | **Radxa 8 HD** | 8-DSI-TOUCH-A | AUO + bonded glass |
|---|---|---|---|---|---|
| Screen with electronics, g | 406 (model: 426 with plugs) | 180-245 [E] | **190-300** [E] | 466 listed; about 320 [E] | about 150 [E] |
| Against 426 g of the model, g | 0 | -180 to -245 | **-125 to -235** | +40 listed; about -105 | about -275 |
| Against the likely 180-245 g, g | | 0 | **-55 to +120** | +75 to +140 [E] | -30 to -95 |
| Glass to back of panel, mm | 4.8; 14 with board [S:ws8d] | | **5.9** [S:rx] | 7.4; 11.6 with posts [S:dsiad] | about 5.3 [C] |
| Glass, mm | 194 x 119 | | **199.2 x 127** [S:rx] | 194 x 119 | free |
| Brightness, nit | 400 | | **300** | 400 | 460 |
| Screen's power, full / half, W | 4 / 3 [E] | not measured | **about 2.4 / 1.3** [E] | not published | about 2.1 / 1.2 [C, E] |
| Price, one | 73.99 | | **73-82** [S:ali], plus parts 3 [E] | 54.99 | 55-90 panel [s:auop]; glass ? |
| Work | none | | carrier change, device tree | smaller change | as Radxa, plus bonding |

- **Run time and heat** [C, E]: with 1.5 W less from the batteries, 13 W becomes 11.5: **2.4 h becomes about 2.7 h**, and the
  batteries run about 1.4 K cooler (0.9 K/W).
- Radxa's power is the least certain of these: 182 mA from its IO board, an **assumed** 9.6 V of LEDs (three in series), 85 %
  in the converter and 0.3 W of logic [E]. Without that assumption the saving of 1.5 W is not shown.
- **Camera's weight**: the "shield" case at 2.08 kg becomes about 1.84 to 1.95 kg with the Radxa panel, if the model's 426 g
  were right. If the present screen really weighs about 210 g, the camera is already near 1.87 kg and the new panel changes
  little [C, E].

## 2. What the module puts out

Radxa CM5 pins, [pin table](../radxa-cm5-pins.csv) and Radxa's IO board [S:iosch].

| Output | Pins (N/P) | State |
|---|---|---|
| **DSI1**, 4 lanes (`MIPI_DPHY1_TX`) | XB 175/177, 181/183, clock 187/189, 193/195, 194/196 | free on our carrier; the same pins on a Pi CM5; Radxa's IO board puts its LCD1 here |
| DSI0, 4 lanes (`MIPI_DPHY0_TX`) | XB 157/159, 163/165, clock 169/171, and others | free; not the same on a Pi CM5 |
| eDP | the HDMI 0 pins (XB 170-190), AUX on XB 145/147 | on J3 today; instead of HDMI, not beside it |

The camera head uses `DPHY0_RX`, so DSI does not touch it.

- **eDP leads nowhere**: no 8 in eDP panel for sale in ones turned up. **LVDS** panels exist [S:lr] and would need a bridge chip.
- **Mainline Linux** (`master`, 7.4) [S:lin]: DSI host for the RK3588 (`dw-mipi-dsi2-rockchip`), eDP (`rockchip,rk3588-edp`),
  panel driver `jadard-jd9365da-h3` with `radxa,display-8hd-ad002` and `waveshare,8.0-dsi-touch-a`, touch `goodix` (GT911,
  GT9271), a GPIO driver for Waveshare's DSI boards (`gpio-waveshare-dsi`). The CM5 IO board's device tree there has HDMI
  and **no DSI**: the overlay is ours to write. Radxa's overlay for its vendor kernel gives the wiring [S:ovl].

## 3. Bare panels, 7 to 8.4 in

| | **Radxa Display 8 HD** | **AUO G080UAN02.2** | DCE80800 (bright) | EastRising ER-TFT080-3 | AU080L1280M (Panox) |
|---|---|---|---|---|---|
| Pixels | 800 x 1280 | 1200 x 1920 | 800 x 1280 | 800 x 1280 | 800 x 1280 |
| Brightness, nit | 300 typ | 460 typ, 380 min | 800 typ, 700 min | 360 typ | 250 in the table, 500 in the text |
| Cover glass, touch | **bonded, GT911** | none | none | touch panel as an extra, $22.35; bonding not offered | by others |
| Outline, mm | 199.2 x 127 x 5.9 | 184.1 x 114.6 x 3.95 | 184.1 x 114.6 x 2.6 | 184.1 x 114.6 x 2.65 | 184.1 x 114.6 x 2.6 |
| Weight, g | **not published** | 70.4 ±10 % | not published ("TBD") | 123, gross, without touch | not published ("TBD") |
| Backlight | not published; IO board sets 182 mA | 20.2 V; 1.39 W | 18 V, 160 mA (2.9 W) | 9 V, 140 mA (1.3 W) | 9.9 V, 140 mA (1.4 W) |
| Logic | 3.3 V, and 1.8 or 3.3 V | 3.3 V, 0.5 W max | 2.8 V, 1.8 V | 2.8 V | not read |
| Temperature, C | -20 to 60 (a reseller: -10) | -10 to 60 | -20 to 70 | -20 to 70 | -10 to 60 |
| Driver | **mainline** | none; only sleep-out and display-on [E: a short entry] | chip (JD9365DA) mainline, init for this panel not published | chip (ILI9881C) mainline; maker gives init code | chip ER88577, not checked |
| Price 1 / 10 | 73-82 / not found | 55-90 / not found | not published | 27.25 / 26.54 | not published |
| Sold by, how long | Radxa's partners, AliExpress; **to Sep 2029 at least** | resellers; no end of life notice found | maker (China); no statement | BuyDisplay; no statement | Panox; no statement |
| Source | [S:rx] [S:iosch] [S:ali] | [S:auo] [s:auop] | [S:dce] | [S:er] | [S:px] |

- **Also seen**: Focus LCDs E80RA-I-MS800-CB, 800 nit with GT911 touch and ILI9881 (search summary only; the maker's site
  refused) [s:focus]. BOE LR080EW01, LVDS, 450 nit, 188 x 122 x 2.5 mm, **110 g at most** [S:lr]: a second figure for what
  such a module weighs. Pulled tablet panels (NV080WUM and the like) cost about $37 [S:ali]: no touch bonded, pinouts
  and supply uncertain. No Pine64 part of this size was looked for in depth.
- **7 in**: no clear gain found. Raspberry Pi's Touch Display 2 is 720 x 1280, under requirement 6.4. Not searched further.

## 4. Ready modules

| Module | Nit | Listed weight, g | Depth, mm | Price | Note |
|---|---|---|---|---|---|
| 8DP-CAPLCD (present, HDMI) | 400 | 406 | about 14 | 73.99 | [S:ws8shop] [S:ws8d] |
| **8-DSI-TOUCH-A** | 400 | 466 (a reseller: 396 [s:dsir]) | 11.6 | 54.99; 53.39 for 10 | 800 x 1280, GT9271, 0-60 C, 5 V 0.8 A [S:dsia] |
| 8inch DSI LCD (C) | not published | 352 | not read | about 78 | 1280 x 800, made for the Raspberry Pi [S:dsic] |

- Waveshare's weights **cannot be compared with a bare panel's**: none says what is in it. The one with the fewer cables
  (DSI-TOUCH-A) has a metal back, which the present one lacks.
- No HDMI module found is both lighter and as good: an HDMI board only adds to a panel.
- **Taking the DSI-TOUCH-A apart** (back plate off, panel to our carrier) might give a bonded 194 x 119 panel of some 180 g
  [E]. The panel's own pinout is not published. Worth a look if one is bought.

## 5. Bright, reflective, OLED

- **800 nit**: DCE80800 or Focus LCDs, both needing touch glass (DCE) or a datasheet (Focus). The DCE's LEDs take 2.9 W,
  **about 3.6 W for the screen** at full [C, E]: as much as the present one at 400 nit.
- **1000 nit**: the 4D Systems module of [device.md](device.md) 3 remains the known one. A bare 8 in 1000 nit panel appeared
  only as a directory listing without figures to check.
- **Transflective or reflective**: at 8 in only an 800 x 480 transflective part turned up [s:trans]. Too coarse.
- **OLED**: no 8 in MIPI OLED with touch, data and price was found. With fixed labels beside the keys it would burn in.
  Not worth it.
- An anti-reflective film still does more than backlight ([device.md](device.md) 3).

## 6. What it means for the carrier

For the Radxa panel. Pins checked against the carrier's used pins [S:chk].

| What | Proposal |
|---|---|
| Plug | 40-way 0.5 mm FFC socket, the panel's own pin order [S:rx] |
| Video | DSI1, five pairs from XB 175-196 |
| Panel supply | 3.3 V through a load switch of its own. **Its current is not published**: `3V3_HOST` (0.3 A at most) may not do |
| I/O level, reset | IOVCC 1.8 V from XA 88/90; reset on XA 41 (`LCD_RESET_L`, 1.8 V) |
| Touch | I2C7 (XA 80, 82, 3.3 V, free); interrupt XA 37, reset XA 39 are 1.8 V: a two-channel level shifter. GT911 needs 3.3 V |
| Backlight PWM | **not** XA 21 as on Radxa's board: that is our `nJTAG_EN`. XA 89 (`PWM4_M0`) is free |
| Backlight on | XJ 34 (`LCD_PWREN_H`, 3.3 V; no such pin on a Pi CM5), 100 k down |
| Backlight driver | **TI TPS61165**: boost, 1.2 MHz, 38 V, PWM at `CTRL` (6.5-100 kHz) filtered inside into a **steady** LED current [S:tps]. From the bus (6-9 V). 10 uH, Schottky, 1.1 ohm sense for 182 mA |
| Freed | J4 and its hub port; J3 can stay for an outside screen |

- **Do not copy Radxa's circuit.** It feeds a 40 kHz PWM (25,000 ns period [S:ovl]) to the enable pin of its MP3302 [S:iosch]:
  the light is chopped in the microphones' band.
- TPS61165 has a switch limit of 0.96 A at least [S:tps]: enough for these panels from 6 V [C]. At low brightness it may skip
  pulses: **look with a scope and listen with the array**.
- **Line rate** [C]: 800 x 1280 at 60 Hz has about 80 kHz (now about 51, 102), in the band. A 1200 x 1920 panel has about
  117 kHz, above it.
- **Portrait panel**: the picture must be turned. Assumed: the GPU does it, at a small cost [E]; not checked.
- **Brightness** is set through `/sys/class/backlight`, not DDC/CI.
- **Case**: the glass is 5 mm longer and 8 mm wider, and 1.1 mm deeper to the back of the panel than now: the camera may
  grow by about 1 mm [C]. The back of the panel carries posts or studs [S:rx].
- **Work** [E]: one new sheet of some 15 parts; five pairs to route and the board reviewed again; `check_carrier.py` and
  [carrier.md](../boards/carrier.md); a device tree overlay on mainline (DSI, PHY, panel, backlight, touch), which is the
  uncertain part.
- **Lost**: the same screen can no longer be plugged into a PC. The app still runs on a PC in a window (`app/qt/try.sh`);
  the panel itself can only be tried on a CM5.

## 7. The weights, and how they were estimated

Glass at 2.5 g/cm3. An 8 in LCD module with backlight: 70 g (AUO, data sheet) to 110-125 g (LR080EW01, ER-TFT080-3).

| Screen | Cover glass | LCD module | Rest | Sum, g |
|---|---|---|---|---|
| 8DP-CAPLCD | 194 x 119 x 1.1: 64 [C] | 70-125 | board 108 x 72 with parts 40-50, glue and flex 5 | 180-245 |
| Radxa 8 HD | 199 x 127 x 1.1 (thickness assumed): 70 | 70-125 | back plate 35 (aluminium) to 100 (steel), 10 | 190-300 |
| 8-DSI-TOUCH-A | 64 | about 100 | steel back about 130, board 20 | about 320 |
| AUO + glass | 64 | 70 [S:auo] | glue, sensor, flex 15 | about 150 |

**The present screen with its board replaced by DSI**: not possible as bought. Which panel is inside, and its interface, are
not published. It would save about 40-55 g and 9 mm behind the middle [E]. A cover glass of 0.7 mm instead of 1.1 would save
23 g [C], and cannot be had on a bonded unit bought in ones.

## 8. To try first

1. **Weigh** an 8DP-CAPLCD, if one is at hand or bought anyway. If it is near 200 g, the screen is no place to find the
   weight, and the case for DSI is power and the board's depth only.
2. **Buy a Radxa Display 8 HD** (and perhaps a DSI-TOUCH-A), weigh both bare, measure the glass.
3. Run the Radxa panel on a CM5 IO board with Radxa's system (overlay "8HD on DSI1" [s:rxd]), then **measure** power at full and
   half, brightness, and the LED voltage.
4. Only then draw the carrier, and bring the panel up on mainline.

## Not checked

- Anything on hardware. No weight of any candidate's assembly; only the AUO's and the LR080's bare modules are published.
- Radxa panel: LED voltage, supply current, whether 182 mA is its rating (the IO board serves its 10 in panel too), optical
  bonding (the brief shows a full lamination only as something the touch chip supports), connector height, studs.
- AUO: lanes and timing against the mainline host; who bonds glass in ones.
- Prices for ten except Waveshare's and EastRising's; shipping; Taobao and 1688.
- Whether the carrier has room for the new parts and pairs.

## Sources

Read 2027-01-01. A date in brackets is the document's own.

- [S:ws8shop] https://www.waveshare.com/8dp-caplcd.htm
- [S:ws8d] https://files.waveshare.com/wiki/8DP-CAPLCD/8DP-CAPLCD.pdf ; [extract](../datasheets/8DP-CAPLCD.md)
- [S:case] `hardware/case/sandwich.py`, `PLAN.md`
- [S:rx] Radxa Display 8 HD product brief 1.1 (2023-08-22), https://dl.radxa.com/accessories/8-hd/radxa_display_8_hd_product_brief_Revision_1.1.pdf ;
  1.2 (2023-08-28) at RS; size and the -10 C: https://evelta.com/8-0-inch-800x1280-hd-lcd-display-capacitive-touch-radxa
- [S:iosch] Radxa CM5 IO board schematic V2.2 (2024-01-06), page 10, https://dl.radxa.com/cm5/v2200/radxa_cm5_io_v2200_schematic.pdf
- [S:ovl] https://github.com/radxa-pkg/radxa-overlays , `arch/arm64/boot/dts/rockchip/overlays/radxa-cm5-io-radxa-display-8hd.dtso`
- [s:rxd] https://docs.radxa.com/en/compute-module/cm5/accessories/8hd-display_use (search summary)
- [S:lin] https://github.com/torvalds/linux : `drivers/gpu/drm/panel/panel-jadard-jd9365da-h3.c`, `drivers/gpu/drm/rockchip/`,
  `drivers/input/touchscreen/goodix.c`, `drivers/gpio/Makefile`, `arch/arm64/boot/dts/rockchip/`
- [S:dsia] https://www.waveshare.com/8-dsi-touch-a.htm ; https://www.waveshare.com/wiki/8-DSI-TOUCH-A
- [S:dsiad] https://files.waveshare.com/wiki/8-DSI-TOUCH-A/8-DSI-LCD-A-Size-20251025.pdf
- [s:dsir] https://littlebirdelectronics.com.au/products/8-dsi-ips-touch-display-800x1280-optical-bonded-glass-10-point-touch-ws-30326 (search summary)
- [S:dsic] https://www.waveshare.com/product/displays/lcd-oled/8inch-dsi-lcd-c.htm
- [S:auo] AUO G080UAN02.2 specification 1.0 (2021-05-25),
  https://www.fortec-integrated.de/fileadmin/pdf/produkte/TFT-Displays/AUO/G080UAN02.2_Datasheet.pdf
- [s:auop] search summaries: https://www.robotshop.com/products/dualturb-auo-g080uan022-80-industrial-high-resolution-wuxga-tft-lcd-display-module ($90),
  https://www.invshop.com/news-detail/g080uan022-auo-8inch-tft-lcd-screen-12001920-display-861.html ($55)
- [S:dce] DCE80800 specification P0 (2025-04-22), https://p.globalsources.com/IMAGES/PDT/SPEC/619/K1235311619.pdf
- [S:er] https://www.buydisplay.com/8-inch-800x1280-ips-tft-lcd-display-mipi-interface-ili9881-controller and its datasheet
- [S:px] AU080L1280M rev. 00 (2020-10-20), https://www.panoxdisplay.com/uploadfile/datasheet/AU080L1280M.pdf ;
  https://www.panoxdisplay.com/tft-lcd/8-inch-tft-lcd-800x1280-mipi.html
- [S:lr] LR080EW01 specification rev. 0 (2016-11-03), https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/138/LR080EW01.pdf
- [s:focus] https://focuslcds.com/wp-content/uploads/Specs/E80RA-I-MS800-CB_Spec.pdf (search summary)
- [s:trans] https://www.slw-ele.com/tx20d34vm2bpa.html (search summary)
- [S:ali] AliExpress result pages, by `agent-loop/parts/shop_search.py`: one variant each, item pages not opened
- [S:tps] TI TPS61165, SLVS790E (rev. April 2019), https://www.ti.com/lit/ds/symlink/tps61165.pdf
- [S:chk] `hardware/lib-tools/check_carrier.py`, [carrier.md](../boards/carrier.md) 2
