# Keys, knobs, trigger and stick

The camera is worked by physical controls, as in the cockpit of an aircraft: 15 keys round the screen whose meaning stands beside them on
the screen, two knobs, and on the grips a trigger and a thumb stick. All of them end on one board, the **key board**, with a small
controller that behaves like an ordinary USB keyboard. So the computer needs no driver, and the key board can be tried at any PC.

```mermaid
flowchart LR
  K["15 keys, silicone"] --> C["controller STM32F072"]
  E["2 knobs with push"] --> C
  G["grip board: trigger, stick, select"] -->|"6 wires"| C
  C <-->|"USB keyboard"| H["USB hub on the carrier, J7"]
  C --> L["lights behind the keys"]
```

State: a proposal. **Nothing drawn, built or measured.** The logic of the keys exists and runs on a PC (`app/ui-core/`; its tables are the
authority), with the keys drawn round the screen: `app/qt/try.sh --bezel`.

**Not settled**: this layout was made for a case with one grip in the middle, below the screen. The case now has a grip on each side. A
trigger on each, and stick and select key on the right one, is what the first model shows; what the second trigger does and how left-handed
people hold the stick is open ([REQUIREMENTS.md](../REQUIREMENTS.md) 14). The key layout itself is good enough to go on with.

Marks: **[S]** from a source, **[C]** calculated, **[E]** estimated or our choice.

## 1. Why a USB keyboard

A board of its own with a small controller costs a few dollars and works everywhere. The alternative, a keypad chip on I2C (about $1), needs
level shifters, an entry for each kernel and cannot be tried on a PC; and it reads neither knobs nor the analog controls well.

## 2. Keys and places

Where is each control? Seen by the user, in mm from the middle of the screen's picture (172.22 x 107.64 mm, in a glass of 194 x 119 mm,
taken as centred [E]):

```
        x=-106                                                    x=+106
          [L1]  |label                                    label|  [R1]     y=+40
          [L2]  |label                                    label|  [R2]     y=+20
          [L3]  |label           172 x 108 picture        label|  [R3]     y=0
          [L4]  |label                                    label|  [R4]     y=-20
          [L5]  |label                                    label|  [R5]     y=-40
                  label     label     label     label     label
          (KL)    [B1]      [B2]      [B3]      [B4]      [B5]    (KR)     y=-69
                 x=-60     x=-30      x=0      x=+30     x=+60
```

- **15 keys** of 12 x 12 mm, 20 mm apart at the sides and 30 below [E]. **2 knobs**, KL and KR (encoders E1 and E2), 16 mm, with push.
- **Trigger** with two stages: half freezes, full captures. **Stick** chooses a source; **select** is a second thumb key beside it.
- Everything round the screen is mirror-symmetric. A setting for the left hand exchanges the columns at the sides and the two knobs.

## 3. Quiet switches

Why not ordinary keys? A click is ultrasound, right beside the microphones. No published figure for the ultrasonic noise of any switch was
found; quiet series ([Panasonic EVP-BX][bx]) only promise less audible click. So the choice below is a start, and the microphones judge it:
record 2 to 100 kHz while each candidate is worked at 0.3 m. It passes if no band rises more than 3 dB over the room [E].

| Control | Choice | Why |
|---|---|---|
| Soft keys, select | **one silicone rubber mat**, carbon pill on gold finger pads, soft or no snap | no metal dome, no click; seals the keys |
| Trigger | **Hall sensor and magnet**, lever on a spring, second stronger spring for stage 2, silicone stops | no contacts; stages are thresholds in firmware |
| Stick | **TMR (magnetoresistive) stick**, analog | no contacts; do not use its push switch |
| Encoders | **detentless** (EC11E1834403) | no ticking; its push still clicks: never needed to capture |

The software helps: a capture uses sound from before the trigger moved, and the Hall sensor shows the start of its travel.

**Gloves, dirt, splashes** [E]: keys stand 2 to 4 mm proud, move 1 to 1.5 mm at 1.5 to 2.5 N, with 8 mm or more between them. The mat is one
piece, clamped by the frame; O-rings on the shafts of the knobs; a boot on the stick; the trigger's sensor sits inside a closed wall. A soft
mat gives less feel through a glove than a click, so the label on the screen must light up at once.

## 4. Circuit

**Key board** (called K below): U-shaped round the screen, 2 layers, or three strips; keys on top, parts behind.

- **Controller** STM32F072CBT6 (LQFP-48): USB without a crystal, and a loader in ROM. 100 nF at each VDD, 1 uF at VDDA, 4.7 uF; 10 k at NRST
  and BOOT0, with pads to force the loader. Firmware: QMK or TinyUSB [E], not written.
- **Supply**: from USB by an XC6206P332 (3.3 V, 200 mA), 1 uF in and out; about 70 mA with lights [E].
- **USB**: PA11, PA12 through USBLC6-2SC6 at J1.
- **Keys**: each to ground, pull-up inside, no matrix: L1 to L5, R1 to R5, B1 to B5 on PB0 to PB14.
- **Knobs**: A, B and push on PA3 to PA5 (KL) and PA6 to PA8 (KR); 10 k up, 10 nF to ground on A and B.
- **Grip**: PA0 trigger, PA1 stick X, PA2 stick Y (each 1 k and 100 nF), PB15 select.
- **Lights**: PA9 (PWM), 2N7002, a white 0603 LED with 1 k at each key. Not red or amber, which the screen keeps for alerts. They dim with
  the screen: the computer sends the level in a report of its own (second interface, `hidraw`). One light for each key, dark when the key
  has nothing to do, would suit the app better and needs an LED driver: open.
- **Programming**: pads for 3.3 V, SWDIO PA13, SWCLK PA14, ground, NRST.

**Grip board** (G): the stick, a DRV5055A3 with 100 nF at the trigger's magnet, the pads of select.

**Codes**: sides F13 to F22; below Shift+F13 to F17; knobs Ctrl+F13 to F18 (turn left, right, push, for each); trigger Ctrl+F19 and F20;
stick arrows, with hysteresis; select Enter. A key must be reported within 10 ms, because the software mutes the map from then on. One step
of a knob, some 20 a turn, is one press and release.

## 5. Connectors and wiring

| J1 on K, to the carrier's J7 (JST GH 4) | 1 VBUS | 2 D- | 3 D+ | 4 GND |
|---|---|---|---|---|

| J2 on K = J1 on G (JST GH 6) | 1 3V3 | 2 GND | 3 TRIG | 4 X | 5 Y | 6 SELECT |
|---|---|---|---|---|---|---|

- To the grip: six wires of 28 AWG, under 0.4 m, held at both ends, clear of the battery's wires [E]. 3.3 V leaves the key board through 100
  ohm.
- The USB cable is under 0.4 m and does **not cross the array board**: USB beats at 8 kHz.
- The power key and its light are not here but on the carrier ([carrier.md](carrier.md) 4, J10): they must work while the computer is off.

## 6. Parts

LCSC, 2026-12-24: number, price of one in USD, stock.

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

## 7. Cost

Estimated: parts about $15 a set; five of each board, two of them assembled, about $90; the mat $40 in materials if cast at home, or $300 to
800 for a tool (no offer); knobs, O-rings, boot $10.

## 8. Open, and what decides it

- Every claim about noise: the measurement of section 3, on the small board.
- Maker of the mat, pill and feel: samples pressed with a glove.
- Two grips: one or two grip boards, and what is on each. Size of stick and knobs against the grip: a printed mock-up.
- Whether the picture sits in the middle of its glass: the maker's drawing.

## 9. What each key does

**The rules** come from aircraft documents, used as advice; nothing here is certified or claims to comply.

| Rule | Here | Source |
|---|---|---|
| Keys at the frame, their words on the screen beside them | 5 left, 5 right, 5 below | [ac175] 2-3.d |
| A key keeps its place and meaning | B3 is the way back everywhere; the trigger always goes live; below are pages and band | [ac175] 3-2.b, 3-6.d |
| Few pages, shallow | Live, Setup, Gallery; "delete?" and the note are short dialogues that B3 leaves | [ac175] 3-6.a |
| Frequent things without the eyes or the other hand | the main loop is on the grip | [ac175] 2-3.b, 2-3.f |
| Dark cockpit: nothing is shown that needs no attention | a key with nothing to do has no label | [ac25] 2.2.1 |
| Red is a warning, amber a caution, always with words | used for nothing else; recording is cyan | [1322] b, e; [ac25] 5.8.1-2 |
| Less on the screen at a key | OVERLAY: all, markers only, picture only; alerts stay | [ac25] 5.10.3 |
| Knobs: clockwise is more, push confirms or resets | range, focus, level, volume, band; rows and lists | [ac175] 2-4; [nasa] |
| No accidents | delete takes two different keys; holding a key is only ever a second way | [ac175] 2-10, 3-2.c, 2-8.g |
| Gloves | keys 12 mm, 20 mm apart; no two at once, no double press | [ac175] 2-2.e; [nasa] |

![The live screen with its labels; the content is made up](../../app/mockup.svg)

| Control | Live | Setup | Gallery | Note |
|---|---|---|---|---|
| L1 | FREEZE | | PLAY / PAUSE (a clip) | SPELL / PHRASES |
| L2 | CAPTURE | | | DELETE CHAR (repeats) |
| L3 | NOTE (on the last capture) | | NOTE | DONE |
| L4 | REC | | | SPACE |
| L5 | LISTEN | | | |
| R1 | SCENE: full, leak, discharge, machine | | EXPORT / STOP EXPORT (a clip on its way) | |
| R2 | FOCUS (takes KR) | | | |
| R3 | MIN LEVEL (takes KR) | | ("delete?": YES, DELETE) | |
| R4 | VOLUME (takes KR) | | DELETE | |
| R5 | OVERLAY | | | |
| B1 | GALLERY | | | |
| B2 | NARROW | | | |
| B3 | LIVE, only while frozen | LIVE | LIVE ("delete?": KEEP) | CANCEL |
| B4 | WIDEN | | | |
| B5 | SETUP | | | |
| KL turn / push | band centre / width instead; hold: full band | row / next value | older, newer / note | letter or phrase / add |
| KR turn / push | range, or what a key lent it / reset | value / default | map range / reset | - / done |
| trigger half | freeze, again: live | go live | go live | done, go live |
| trigger full (or half held 0.6 s) | capture | | | |
| stick left, right | source to the left, right | value | a clip: 1 s back, on (repeats) | delete, space |
| stick up, down | band wider, narrower | row | older, newer | letter or phrase |
| SELECT | listen on, off | next value | note; a clip: play, pause | add |

- **A knob is lent**: after FOCUS, MIN LEVEL or VOLUME the right knob sets that, and the key's label lights. Its push, the key again, or 8 s
  of rest give it back to the range.
- **Source**: the loudest is chosen until the person picks one. It keeps its number while it is heard, and 1.5 s after.
- **NARROW, WIDEN**: widths of 2, 5, 10, 20, 40 kHz and full. Narrowing centres on what is strongest in the chosen source.
- **Freeze** keeps the moment at which the trigger was pressed. The held scene can be looked at in another band or focus. Listening stays
  live.
- **A trigger with one stage**, if two do not work out: press freezes, hold captures. The code is the same.
- **Bands of the scenes are placeholders**: leak 20 to 30, discharge 30 to 50, machine 5 to 20 kHz.

**Tasks, in presses**: find a leak 1 to 4; listen 1; freeze 1; capture 1; capture with a note of one phrase 4; review 2, and 1 for each
step; delete 3; back to the live picture 1; show it on a phone 3.

**Alerts**, most urgent first, over the lower edge of the picture:

| Level | Texts |
|---|---|
| Warning (red) | no service; engine stopped; no sound (and why: no link, a slow link, no data from the array); battery 5 %; storage full; phone access failed, or not switched off |
| Caution (amber) | battery 15 %; storage low; no camera; sound data lost; N microphones off; settings not saved; phrase file not used (and why); nothing to freeze or capture yet |
| Advisory (cyan) | saved N; possible reflection; source out of view |

**The picture**, 1280 x 800 pixels: labels stand level with their keys, 149 pixels apart at the sides and 223 below (7.43 pixels a mm). The
video takes 980 x 551 in the middle, the spectrum lies below it. Text is 24 pixels high. A warning is a filled red bar, a caution an amber
frame, so they differ without colour. What the service no longer vouches for is taken away and not left standing.

**Notes** are made from a list of phrases, or letter by letter on a wheel, which is slow and meant for a tag number. The phrases are a text
file on the camera ([app/README.md](../../app/README.md), "Files"). Touch and a USB keyboard work too; neither is needed.

**Keys against the map.** The software does not count on quiet keys: a map whose sound overlaps 20 ms before to 30 ms after a key is not
shown, listed or recorded, and the one before stays, never for more than 0.5 s in a row. Listening is muted for the same moment. Raw sound
keeps it. Not covered is noise that starts before the key is reported, such as a hand rubbing the case.

[bx]: https://na.industrial.panasonic.com/products/switches-encoders-interface-devices/switches/lineup/light-touch-tactile-switches/series/79217
[ac175]: https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_20-175.pdf
[ac25]: https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_25-11B.pdf
[1322]: https://www.law.cornell.edu/cfr/text/14/25.1322
[nasa]: https://www.nasa.gov/wp-content/uploads/2026/10/ochmo-tb-052-crew-controls.pdf
