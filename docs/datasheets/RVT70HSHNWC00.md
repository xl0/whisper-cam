# Riverdi RVT70HSHNWC00(-B): 7 in 1024 x 600 IPS HDMI display with capacitive touch

Not our screen any more (`8DP-CAPLCD.md`, `4DHDMI-80.md`): kept as the industrial fallback. If
used, order the **-B** (optically bonded).

Source: `RVT70HSHNWC00.pdf`, Riverdi datasheet Rev 1.1 (2021-04-16), 16 p, **for the air-bonded
part, not -B**: https://datasheet.octopart.com/RVT70HSHNWC00-Riverdi-datasheet-155733691.pdf
sha256 55aece6524491a0edcb13cb9936ea6aefbeeeceb4f91bbdbb535e40aef1d473f.
Riverdi's current revision (1.6 by search) returned 404.

## Figures

| Item | Value |
|---|---|
| Brightness | 800 cd/m2; -B: 850 (product page) |
| Outline; active | 179.96 x 119.00 x 24.85 mm (page for -B: 24.26); 154.21 x 85.92 mm |
| Weight | 255 g (page for -B: 249) |
| Video | HDMI, scaler RTD2662 (later revisions: RTD2660H, by search) |
| Touch | ILI2132A, on a USB-C receptacle |
| Supply | 7-30 V on DC1, **or 5 V on the touch USB-C** (cut off when DC1 is used) |
| Temperature | -20 to 70 C operating |

Current, mA, backlight 0 / 50 / 100 %: at 7 V 295 / 500 / 755; at 12 V 175 / 300 / 430 (2.1 /
3.6 / 5.2 W); at 5 V USB-C 355 / 620 / 925 (1.8 / 3.1 / 4.6 W). Backlight alone 2.6 W max.

## What a design using it relies on

- Powered from a 5 V rail through the touch USB-C, with the data pairs passed on to the host.
  A 2S pack goes below the 7 V the power jack needs.
- Backlight PWM on J5 (pins 3 EN, 4 PWM); DIP switch SW6 chooses internal or external.

## Easy to get wrong

- 925 mA is more than a USB 2 port gives: the carrier supplies VBUS, not the host.
- **Backlight dimming is PWM.** External range 1-10 kHz (Riverdi's 10.1 in sheet; this one says
  TBD): inside the acoustic band. Internal frequency not published.

## Supply (2026-12-24)

- $177.68 for -B (https://riverdi.com/product/rvt70hshnwc00-b). Stock from search snapshots
  only: Mouser 9-11 (SM-RVT70HSHNWC00-B), TME 17; not checked live. The SM- variant's
  difference was not checked.

## Not checked

- -B datasheet; EDID and modes; that the touch is USB HID and works with `hid-multitouch`;
  mounting drawing; readability outdoors.
