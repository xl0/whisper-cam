# Controls: bezel keys, encoders and grip, as a USB keyboard
The camera is worked by physical controls, touch is extra (user's decision). **Nothing built or
measured**. What each key does: [`app.md`](app.md) "Controls", whose logic uses these keys, places and
codes. **[S]** sourced, **[C]** calculated, **[E]** estimated or our choice. The power button stays on the carrier (`carrier-board.md` J7).
## 1. Verdict
**Its own board with a small microcontroller, a standard USB HID keyboard: take it.** No driver,
testable on any PC, the host stays replaceable. A keypad controller on I2C (TCA8418 type, about $1)
is cheaper but needs host I2C through level translators, a device-tree entry and keymap, cannot be
tried on a PC, and reads neither encoders well nor the analog grip controls: rejected.

## 2. Keys and places
Screen 8DP-CAPLCD: glass 194 x 119 mm, active 172.22 x 107.64 [S] `8DP-CAPLCD.md`, taken as centred
[E, check the drawing]. Seen by the user, mm from the screen's centre:

```
        x=-106                                                    x=+106
          [L1]  |label                                    label|  [R1]     y=+40
          [L2]  |label                                    label|  [R2]     y=+20
          [L3]  |label           172 x 108 active         label|  [R3]     y=0
          [L4]  |label                                    label|  [R4]     y=-20
          [L5]  |label                                    label|  [R5]     y=-40
                  label     label     label     label     label
          (E1)    [B1]      [B2]      [B3]      [B4]      [B5]    (E2)     y=-69
                 x=-60     x=-30      x=0      x=+30     x=+60
                                      |  |  grip below the middle
                                      |  |  front: TRIGGER (index finger)
                                      |__|  rear top: STICK and SELECT (thumb)
```

- **15 soft keys**, faces 12 x 12, pitch 20 (sides) and 30 (bottom) [E]; labels drawn on screen
  beside each. **2 encoders** with push at the lower corners, 16 mm knobs. Front about 228 x 140:
  inside the 230 x 182 case.
- **Either hand**: everything is mirror symmetric and the grip is central. One hand holds (trigger,
  stick, select), the other works the bezel. A software "left hand" setting swaps the side columns.
- **Trigger**, two stages: half = freeze, full = capture. **Stick** chooses a source; **select**, a
  second thumb key beside it.

## 3. Noise: the reason for the choices
**No published figure for the ultrasonic noise of any switch was found** (searched 2026-12-24). Quiet
series only claim less audible click ([Panasonic EVP-BX][bx]: rubber dome, no dB, nothing above
20 kHz). So the list is a starting point and **our array is the meter**: record 2-100 kHz while
working each candidate at 0.3 m; pass: no band rises more than 3 dB over the room [E].

| Control | Choice | Why |
|---|---|---|
| Soft keys, select | **one silicone rubber mat**, carbon pill on gold finger pads, soft or no snap | no metal dome, no click; seals the keys |
| Trigger | **Hall sensor and magnet**, lever on a spring, second stronger spring for stage 2, silicone stops | no contacts; stages are thresholds in firmware |
| Stick | **TMR (magnetoresistive) stick**, analog | no contacts; do not use its push switch |
| Encoders | **detentless** (EC11E1834403) | no ticking; its push still clicks: never needed to capture |

**Also in software**: capture takes audio that ended before the trigger moved (the engine keeps a
history; the Hall sensor shows the start of travel), so whatever the hand does is not in it.

**Gloves, dirt, splash** [E]: keys 2-4 mm proud, 1-1.5 mm travel, 1.5-2.5 N, 8 mm or more between
faces; the mat is one piece clamped by the bezel; O-ring on encoder shafts; a boot on the stick; the
trigger's sensor sits inside a closed grip wall (no hole). No IP rating claimed. A soft mat gives
less feel through a glove than a click: the screen label must light on press.

## 4. Circuit
**K (key board)**: a U-shaped 2-layer board round the screen (or three strips, cheaper to panel),
keys on top, parts behind.
- **STM32F072CBT6** (LQFP-48): USB without crystal, DFU loader in ROM [E: firmware QMK or TinyUSB].
  100 nF at each VDD, 1 uF at VDDA, 4.7 uF; 10 k on NRST and BOOT0, pads to force DFU.
- **Power**: USB VBUS - XC6206P332 (3.3 V, 200 mA), 1 uF in and out. About 70 mA with LEDs [E].
- **USB**: PA11, PA12 through USBLC6-2SC6 at J1.
- **Keys**, each pad to ground, internal pull-up, no matrix: L1-L5, R1-R5, B1-B5 on PB0-PB14.
- **Encoders**: A, B, push on PA3-PA5 (E1), PA6-PA8 (E2); 10 k up, 10 nF to ground on A and B.
- **Grip inputs**: PA0 trigger, PA1 stick X, PA2 stick Y (each 1 k + 100 nF), PB15 select.
- **Backlight**: PA9 (PWM) - 2N7002 - a white 0603 LED with 1 k from VBUS at each key, a light ring
  in the mat or bezel [E]. Not red or amber: the screen keeps those for alerts. One light per key,
  dark when the key does nothing, would suit the app better: open, needs an LED driver. Dimmed with the screen: the host sends the level in a
  vendor-defined HID report (second interface, `hidraw`, one udev rule); stored as the start value.
- SWD: 3V3, SWDIO PA13, SWCLK PA14, GND, NRST pads.

**G (grip board)**: the stick, DRV5055A3 (100 nF) at the trigger magnet, the select pads; no ICs else.

**Keycodes**: side keys F13-F22; bottom Shift+F13-F17; encoders Ctrl+F13-F18 (turn
left, right, push); trigger stages Ctrl+F19, F20; stick arrows (with hysteresis), select Enter.
**Firmware**: key down within 10 ms of the press (the software holds the map and mutes from then);
an encoder step, some 20 to a turn, is one press and release.
## 5. Connectors and wiring
| J1 on K, to the Q6A's USB-A (JST GH 4) | 1 VBUS | 2 D- | 3 D+ | 4 GND |
|---|---|---|---|---|

| J2 on K = J1 on G (JST GH 6) | 1 3V3 | 2 GND | 3 TRIG | 4 X | 5 Y | 6 SELECT |
|---|---|---|---|---|---|---|

- Through the grip: six 28 AWG wires, under 0.4 m, strain relief at both ends, ferrite-free; keep
  clear of the dock's pack wires [E]. 3V3 leaves K through 100 ohm.
- USB cable: USB-A plug to GH, under 0.4 m, **not across the array board** (`device.md` 5). The Q6A
  must have a port left after camera and touch [E, check].
- **Carrier**: nothing needed. Its **J11** (5 V, 0.2 A, unfitted) is reserved in case the Q6A's
  port budget fails; then K takes 5 V from it and keeps USB data and ground.

The carrier's microcontroller is not involved. (`power.md`'s pin table leaves PA11/PA12, or PA9/PA10
remapped, and PC15 unused, so it is not quite out of pins.)
## 6. Parts (LCSC, 2026-12-24)

| Part (qty) | LCSC, $, stock | Alternative |
|---|---|---|
| STM32F072CBT6 | C81720, 3.35, 3243 | STM32F072C8T6 C80488, 2.75, 3167 |
| XC6206P332MR-G | C5446, 0.12, 950000 | C347376, 0.02 |
| USBLC6-2SC6 | C7519, 0.16, 35800 | C2827654, 0.04 |
| EC11E1834403 detentless, push (2) | C361165, 1.89, 1306 | EC11E153440D C370992, 1.80, 221 |
| DRV5055A3QDBZR | C266128, 0.66, 9200 | AH49ENTR-G1 C314698, 0.91, **178** |
| TMR stick YTMR-YG13-011 | C52677830, 3.12, **130** | YTMR-YG20-001 C49564904, 4.05, **58** |
| LED, white, 0603 (15) | not chosen | any |
| 2N7002 | C8545, 0.02 | C12779 |
| J1 SM04B-GHS-TB | C189895, 0.30, 110000 | A1257WR-S-4P C225127 |
| J2, G: SM06B-GHS-TB (2) | C133065, 0.26, 39000 | JST PH, if the GH is too small |
| Silicone mat | **not a catalogue part** | cast in a printed mould; or order tooling; or Alps SKRHABE010 C139794 pad, **clicks** |
## 7. Cost [E]
Parts about $15 a set; boards K and G, 5 of each with 2 assembled, about $90; mat: cast at home
$40 in materials, or custom tooling $300-800 (not quoted); knobs, O-rings, boot $10.
## 8. Open, and what decides it
- Every acoustic claim above: the measurement in 3, on the tile or the first array.
- Mat maker, pill and snap: samples pressed with a glove.
- Stick and encoder sizes against the grip and bezel: their drawings, a printed mock-up.
- Screen centring in its glass; side width against the case: the maker's STEP file.

[bx]: https://na.industrial.panasonic.com/products/switches-encoders-interface-devices/switches/lineup/light-touch-tactile-switches/series/79217
