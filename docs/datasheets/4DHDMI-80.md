# 4D Systems 4DHDMI-80-1280-800-CT-EAR-1000: 8 in 1000 nit HDMI display with capacitive touch

The outdoor screen option.

Source: `4DHDMI_Datasheet_R_1_7.pdf`, 232 p (the whole family; ours is 4.6 and 4.6.6),
https://resources.4dsystems.com.au/datasheets/4dhdmi/4DHDMI_Datasheet_R_1_7.pdf
sha256 2de51e23330e12c882703c79cc629724824a24a281f6e351608dba82d817adfe. Drawing dated 2024-12-19.

## Figures

| Item | Value |
|---|---|
| Brightness; contrast | 1000 cd/m2 typical (`-500` variant: 500), uniformity 80 % min; 1500:1 |
| Panel | 800 x 1280 (portrait), driver JD9365; 107.64 x 172.22 mm active |
| Touch | GT928, cover glass 1.1 mm, optically bonded; to the host on USB-C |
| Outline (landscape) | 188.2 x 124.2 mm; 198.6 with the four ears (holes 4.2 mm) |
| Depth | glass and LCD 5.98, total 16.98 mm |
| Supply | 5 V USB-C 4.8-5.2 V, 1500 mA; or 12 V barrel jack, 580 mA |
| Backlight | 42 LEDs, 18 V 210 mA (3.8 W) |
| Video | mini HDMI 1.4 |
| Brightness control | OSD (button board not included); series list says "Supports DDC" |
| Temperature | -20 to 70 C |

## What the design relies on

- 5 V from the carrier: up to 7.5 W, the 5 V buck must be sized for it.

## Easy to get wrong

- "DDC" may mean EDID only: confirm DDC/CI brightness before relying on it.
- The panel is portrait; what the board reports over HDMI is not stated.
- `NM` suffix has no mounting ears, `CLB` has a cover-lens bezel, `NT` has no touch.

## Supply (2026-12-24)

- $124.95, 10 in stock:
  https://www.digikey.com/en/products/detail/4d-systems-pty-ltd/4DHDMI-80-1280-800-CT-EAR-1000/28394392
- EUR 117.02, 4-8 weeks, at Texim Europe. Also listed by RS.

## Not checked

- Anything on hardware: DDC/CI, EDID, touch class, PWM frequency, real brightness and power, weight.
