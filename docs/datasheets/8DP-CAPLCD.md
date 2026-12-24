# Waveshare 8DP-CAPLCD: 8 in 1280 x 800 IPS HDMI display with capacitive touch

Our screen for the normal build. SKU 23741.

Sources (2026-12-24): wiki https://www.waveshare.com/wiki/8DP-CAPLCD ; shop
https://www.waveshare.com/8dp-caplcd.htm ; drawing `8DP-CAPLCD.pdf`, 1 p,
https://files.waveshare.com/wiki/8DP-CAPLCD/8DP-CAPLCD.pdf
sha256 8584c6bb6b34af1c672048d5b23f35c07af06a53bb85a35ab744ce4569f104ad.
STEP and DXF are on the wiki. There is no datasheet.

## Figures (maker's)

| Item | Value |
|---|---|
| Brightness; contrast | 400 cd/m2 maximum; 1200:1 |
| Bonding | optically bonded toughened glass, 6H |
| Glass; LCD module; active | 194 x 119; 184.16 x 114.66; 172.22 x 107.64 mm |
| Depth | glass 1.1, to back of LCD 4.8 mm; about 14 mm with board (read off the drawing) |
| Mounting | stand-offs on the board, 108 x 72 mm area behind the LCD; see the drawing |
| Weight | 406 g |
| Video; touch; power | HDMI; USB-C; separate 5 V USB-C |
| Supply | 4.75-5.25 V, 800 mA typical ("must be at least 750 mA"), 4 W |
| Temperature | 0 to 60 C operating, -10 to 70 C storage |
| Boards (seen in photo) | Realtek RTD2513A scaler; board versions V1 and V2 |
| EDID | 1280 x 800, 77.00 MHz, H blank 232, V blank 56 |

## What the design relies on

- 5 V from the carrier's buck into the power USB-C; touch USB to the host.
- Backlight from the host by DDC/CI: `ddcutil setvcp 10 <0-100>`.
- Bonded glass taped or framed into the shell; it overhangs the LCD by about 8 mm at the sides.

## Easy to get wrong

- 0 C lower limit.
- Backlight off is not a host function without a solder change (wiki FAQ: move a diode to control
  EN). External PWM: remove a resistor and solder to its pad (differs between V1 and V2).
- HDMI is full size: use a right-angle or flat-cable plug.

## Not checked

- DDC/CI through the Q6A's RA620 DP to HDMI bridge; touch as `hid-multitouch`; real brightness;
  PWM frequency; power at part brightness; any anti-reflective coating (none claimed).
