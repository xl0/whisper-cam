# The camera's app: what it does, how it is worked, what it is built with, how it starts

Checked 2026-12-24. **Nothing ran on the device.** The logic of the controls, the service and the Qt
screen exist and run on a PC (`../app/`). Tags: [S:x] sourced
("Sources"), [C] calculated, [E] estimated, no source.

## Conclusions

1. **Qt 6.8 or later with QML, on EGLFS (KMS, no compositor).** It has a public way to hand our own
   video frames to the scene [S:qvb], touch and scrolling are mature, it tests without a screen, and
   it runs on Android. Score 83 of 100.
2. **Alternative: a web page in a kiosk browser** (75): one UI for screen and phone; worse video path.
3. **Separate processes**: a service (engine, camera, recording, audio; no Qt) and its clients, the
   UI and the web server for phones. A crash of either does not lose a recording.
4. **The engine has what the app needs** (sound of a direction, host time on maps, a ring of the
   past, saving while receiving) except level calibration in dB SPL. Listening costs about 11 % of a
   laptop core with 128 microphones, the ring 0.6 GB for 10 s.
5. **Physical controls first, touch extra** (the user's decision): soft keys round the screen with
   labels beside them, two knobs, a trigger and a thumb stick on the grip ("Controls";
   `controls-board.md`).
6. **A live picture in "a few seconds" is not shown to be possible**: closed Qualcomm firmware runs
   first and no cold-boot time was found. Guess: 6-12 s [E]. Measure on the first board.
7. **Licence care**: use Qt under LGPLv3 only; no Qt Virtual Keyboard, Wayland Compositor [S:qvk]
   [S:qwc] (nor, from memory, HTTP Server): GPL. Sellers must let the owner replace Qt [S:lgpl].
   Video through Qt Multimedia loads FFmpeg, which Debian builds as GPL: build it as LGPL, or meet
   the GPL for it.

## 1. The app

Use: hold by the grip, sweep, narrow the band, walk closer, confirm, record. So: camera picture in
the middle, labels at the edges beside their keys, dark high-contrast theme, no information by sound
alone. Pages: **Live** (default), **Gallery**, **Setup**.

| Version 1 | From the engine | State in `../app/` |
|---|---|---|
| Picture with map; range and threshold | `levels`, `functional`, `threshold`, `host_time` | done; lens model and camera alignment are a placeholder |
| Band: knob, stick, presets, full | `spectrum`, `configure` | done; peak hold, auto band later |
| Focus: auto, manual; distance of a source | `Settings.focus`, `Peak.focus` | done |
| Source list, max count | `sources`, loudest first | done, with lasting numbers and a hold time; no max count |
| "Possible reflection", "out of view" | `echo_of`, `extra`, `outside` | done; "out" may be behind |
| Level readout | dB re full scale | "dB (rel.)" until a sensitivity constant exists |
| Freeze, other band or focus on a frozen scene | `freeze`, `history` | done |
| Picture with note | none | done: raw picture + map + note, and a picture with all of it drawn in (by the screen) |
| Video, 5 min max | none | done: camera MJPEG + map and source log + listened sound; played in the gallery |
| Raw audio with a capture (option), 1 s before the press | `record(seconds, before)`, `save` | done |
| Gallery: view, play, delete, export to USB | none | done; a clip also leaves as an ordinary video (AVI, drawn in) |
| Listen to a source, shifted to audible; its spectrum | `listen`, `audio`, `heard` | done; never heard on a sound card |
| Settings | `configure` | done; brightness does nothing yet (DDC, untested) |
| Battery, temperature, shutdown | none | done with the MCU simulated (`power.md` 5, `../firmware/power/`): files are finished before the power goes |
| Self-check, bad channels | `check`, `agreement`, `Status.bad` | bad count shown; no guided screen or history |
| Health line | `lost`, `skipped`, `error` | done; engine restarted after an error |
| Phone page: view, capture, download | none | done, on a PC with a headless Chrome; no real phone, and the hotspot script never ran |

The engine reads a calibration CSV at start; air-jet self-calibration and absolute level come later.

**Waits:** scenes (leak, discharge, valve), leak rate, steady/transient averaging, focus region, voice
and photo tags, reports, search, PRPD, thermal, H.264 MP4 export (for phones and browsers: the AVI
of now plays on a PC), Bluetooth audio, GPS, languages.

## Controls

The person walks round a noisy, badly lit plant in gloves, holds the camera by its grip in one hand
and looks at the screen. Hands: [`controls-board.md`](controls-board.md). Logic: `../app/ui-core/`,
whose tables of keys and pages are the authoritative list.

![live screen, made-up content](../app/mockup.svg)

(Made from the interface's own code by `app/mockup.sh BUILD_DIR`.)

### What comes from cockpits

| Rule | Here | Source |
|---|---|---|
| Soft keys at the bezel, their words on the screen beside them | 5 left, 5 right, 5 below | [ac175] 2-3.d |
| A key keeps its place and meaning | B3 is the one way back everywhere; the trigger always goes live; bottom = pages and band | [ac175] 3-2.b, 3-6.d |
| Few pages, shallow | Live, Setup, Gallery; "delete?" and the note are short dialogues that B3 leaves | [ac175] 3-6.a |
| Frequent things without the eyes or the other hand | the main loop is on the grip | [ac175] 2-3.b, 2-3.f |
| Dark cockpit: nothing shown that needs no attention | a key with nothing to do has no label; no health line while all is well | [ac25] 2.2.1 |
| Red = warning, act now; amber = caution, soon; always with text | alerts below; red and amber used for nothing else | [1322] b, e; [ac25] 5.8.1-2 |
| Declutter | OVERLAY: all, markers only, picture only; alerts stay | [ac25] 5.10.3 |
| Knobs: clockwise is more, push confirms or resets | range, focus, level, volume, band; rows and lists | [ac175] 2-4; [nasa] |
| No accidents | delete takes two different keys; holding a key is only ever a second way | [ac175] 2-10, 3-2.c, 2-8.g |
| Gloves | keys 12 mm, 20 mm apart, 2-4 mm proud; no chords, no double press | [ac175] 2-2.e; [nasa] |
| Always in sight | mode, band, focus, range, recording (when on), battery | |

These are aircraft documents used as advice; nothing here is certified or claims to comply.
MIL-STD-1472 was not read.

**Does not carry over**: sound alerts (noise, ear protection: everything is on the screen); two
pilots; guarded and latching switches (keys are momentary, the label shows the state); flashing;
a cockpit's fixed seat and free hands (one hand is the mount); line keys pointing into data fields;
a keypad for data entry; red for "recording", as video cameras have it (red means warning; REC is
cyan).

### Keys

"L" is the free hand's column when the right hand holds the grip. KL, KR: knobs at the lower
corners. Stick: up, down, left, right; SELECT: the second thumb key.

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

- **Knob lent**: after FOCUS, MIN LEVEL or VOLUME the right knob sets that; the key lights. Push,
  the key again, or 8 s of rest give it back to the range.
- **Source**: the loudest is selected until the user picks one; it keeps its number while heard, and
  1.5 s after. Listening, the spectrum and NARROW follow the selection.
- **NARROW / WIDEN**: widths 2, 5, 10, 20, 40 kHz, full. Narrowing centres on what is strongest in
  the selected source's spectrum: no knob needed to get onto a leak.
- **Freeze** keeps the moment the trigger was pressed (from the engine's history): the frozen scene
  can be looked at in another band or focus. Listening stays live.
- **One-stage trigger**, if two stages do not work out: press = freeze, hold = capture. Same code.
- **Scene bands are placeholders**: leak 20-30, discharge 30-50, machine 5-20 kHz.

**Alerts**, most urgent first, over the picture's lower edge:

| Level | Texts |
|---|---|
| Warning (red) | no service; engine stopped; no sound (and why: no link, a slow link, no data from the array); battery 5 %; storage full; phone access failed, or not switched off |
| Caution (amber) | battery 15 %; storage low; no camera; sound data lost; N microphones off; settings not saved; phrase file not used (and why); nothing to freeze or capture yet |
| Advisory (cyan) | saved N; possible reflection; source out of view |

### The picture, 1280 x 800

Labels stand level with their keys (side keys 20 mm = 149 px apart, bottom keys 30 mm = 223 px;
screen 7.43 px/mm, assumed centred between them).

```
x: 0        150                                                  1130      1280
   +---------+----------------------------------------------------+---------+  y 0
   |         | LIVE  BAND 20-30 kHz  FOCUS AUTO  RANGE 10 dB  BATT|         |    44
   |[L1]     |                                                    |     [R1]|   103
   |         |                                                    |         |
   |[L2]     |       camera picture 980 x 551, map, markers       |     [R2]|   251
   |         |       source list in its corner                    |         |
   |[L3]     |                                                    |     [R3]|   400
   |         |                                                    |         |
   |[L4]     |                  [ CAUTION TEXT ]                  |     [R4]|   549
   |         +----------------------------------------------------+         |   595
   |         | spectrum 0-100 kHz with the band                   |         | 600-692
   |[L5]     | what the grip does (two lines)                     |     [R5]|   697
   +------+--+----------------------------------------------------+--+------+
   |KL:   |     [B1]      [B2]       [B3]       [B4]      [B5]       |   KR:| 750-800
   |value |  x=  194       417        640        863      1086       | value|
   +------+----------------------------------------------------------+------+
```

As built (`../app/qt/`), differing from the drawing above:

- The status bar uses the whole width (the corners are free), battery at its right end; text is
  24 px (cap height about 2.4 mm), labels up to two lines.
- A held key's label fills at once; what is switched on keeps a frame.
- Sources are listed and marked by their lasting numbers, the number beside the ring so that the
  hot spot stays visible; a square marks one outside the picture.
- A warning is a filled red bar, a caution an amber frame: told apart without colour too.
- What the service no longer vouches for is taken away (picture, map, markers), not left standing.

In Setup the middle is a list; in Gallery the chosen capture (a picture as it is exported, drawn in;
turning RANGE shows the map itself, its push goes back), a clip's position bar and three list lines
below; in the note, the text and the wheel.

### Tasks, in key presses

| Task | Presses | How |
|---|---|---|
| Find a leak | 1 + 1 to 3, on the grip after SCENE | SCENE once (kept over power-off); stick to the leak if it is not the loudest; stick down until only it is left |
| Listen to it | 1 | SELECT; again to stop |
| Freeze | 1 | trigger half |
| Capture | 1 | trigger full |
| Capture with a note of one phrase | 4 | trigger full, NOTE, SELECT, trigger |
| ... of two phrases, "leak at flange" | 6 | trigger full, NOTE, SELECT, stick down, SELECT, trigger |
| Review | 2 + 1 per step | GALLERY, stick, LIVE |
| Change the range | 0 presses | turn KR |
| Delete | 3 from Live | GALLERY, DELETE, YES |
| Back to the live picture from anywhere | 1 | B3 or trigger |
| Show it on a phone | 3 | SETUP, stick held down to PHONE ACCESS, stick right; scan the two codes |

### Left-handed, touch, text

- The grip is central and the stick under either thumb. SETUP, "hand on the grip: left" exchanges
  the side columns and the two knobs, so that FREEZE and CAPTURE stay under the free hand. The stick
  and the bottom row stay.
- **Touch is an extra**, and each use has keys: tap a marker (stick left, right); drag on the
  spectrum (band knob, NARROW, WIDEN, SCENE); tap a label (its key); tap a line of a list, which in
  a note adds that phrase or letter. A USB keyboard can type notes too.
- **Text**: a list of phrases, and a wheel of letters and digits, turned by knob or stick. Free
  text this way is slow (about 2-6 steps a letter [E]): meant for a tag number. The phrases are the
  owner's: a text file on the camera, nine built in without one (`../app/README.md` "Files").

### Keys click in ultrasound

The key board uses silicone keys, a Hall trigger and knobs without detents to make as little noise
as possible; how much is left is unmeasured (`controls-board.md` 3). The software does not rely on
it:

- The interface sends the service the time of every key going down and up.
- A map whose sound overlaps 20 ms before to 30 ms after is not shown, listed or recorded: the one
  before stays. With automatic focus a map is made of five, so the hold is about a quarter second.
  Never more than 0.5 s in a row, so that a turning knob cannot stop the picture.
- Listening is muted over the same moment; a clip's log marks each press; raw audio keeps it.
- Freeze and capture use what ended 30 ms before the trigger's half stage.
- Not covered: noise that starts before the key code (trigger travel, a hand rubbing the case).
  Measure, then widen the margins.

## 2. Toolkits

Weights set before scoring. Score 0-5 per criterion; total = sum(weight x score) / 5. Scores are my
judgement [E].

| Criterion | Weight | Qt QML | Web kiosk | Flutter | LVGL | ImGui | egui | GTK 4 | Slint |
|---|---|---|---|---|---|---|---|---|---|
| Video + map at low load | 20 | 4 | 2 | 3 | 3 | 4 | 3 | 4 | 3 |
| Touch, gestures, keyboard | 15 | 5 | 4 | 5 | 3 | 1 | 2 | 3 | 3 |
| Licence beside MIT, for sellers | 10 | 3 | 5 | 5 | 5 | 5 | 5 | 4 | 1 |
| Start-up time | 5 | 4 | 2 | 3 | 5 | 5 | 5 | 3 | 4 |
| Runs on KMS or kiosk | 5 | 5 | 4 | 3 | 5 | 4 | 4 | 3 | 5 |
| Effort for 1-2 developers | 15 | 4 | 5 | 2 | 3 | 2 | 2 | 3 | 3 |
| Agent can test without a screen | 10 | 4 | 5 | 4 | 3 | 3 | 4 | 3 | 4 |
| Project health | 10 | 5 | 4 | 3 | 5 | 5 | 4 | 4 | 4 |
| Android later | 7 | 4 | 4 | 5 | 2 | 3 | 3 | 1 | 3 |
| Size | 3 | 2 | 1 | 3 | 5 | 5 | 5 | 3 | 4 |
| **Total** | 100 | **83** | **75** | **72** | **72** | **67** | **66** | **65** | **64** |

Qt stays first in 99 % of 20,000 runs with each weight varied by +-50 % [C]; my scores are not tested.

- **Qt**: LGPLv3; GPL-only add-ons as above. Sellers ship or offer Qt's source and let the user run a
  modified Qt [S:lgpl]: no locked root filesystem. Frames: `QAbstractVideoBuffer`, since 6.8 [S:qvb];
  trixie has 6.8.2 [S:deb], Ubuntu 24.04 only 6.4.2. Zero-copy dma-buf import has no documented public
  path found (GL external texture or private API). Qt's own tuned i.MX6 demo: 1.56 s from power to
  first frame (2016, not our case) [S:qboot]. Runtime about 50-80 MB [E].
- **Web kiosk**: the browser cannot take our V4L2 buffers, and the service needs the camera: it would
  decode MJPEG itself, more copies, less control [E]. Cog, the WPE kiosk, is reported at its end, with
  WPEPlatform replacing it [S:wpe].
- **Flutter** (BSD) needs third-party embedders on bare Linux (flutter-pi; Sony's, last push 2025-07)
  [S:gh], a native texture plugin and Dart beside C++; keyboard only in-app [S:fkb].
- **LVGL** (MIT) is light, with a keyboard; video on the GPU is ours to write. **ImGui, egui**: good for
  test tools; touch scrolling and product feel are ours to make. **GTK 4**: good dma-buf offload on
  Wayland [S:gtk], but needs compositor and keyboard; no Android.
- **Slint**: royalty-free licence excludes embedded systems [S:slint]: GPLv3 for the whole app, or a
  paid licence for each seller. Ruled out for that, not for its technique.

### What would change the choice

| If, in the trial on a Q6A | Then |
|---|---|
| Qt video + map takes over 15 % of a core beyond JPEG decode, or drops below 25 fps with beamforming | import dma-buf by GL; then try a bare GLES/LVGL view |
| Someone must sell a **closed** device or app | commercial Qt, or LVGL/Flutter |
| The phone page must do all the screen does, or nobody wants to write QML | web kiosk |
| Power-on to UI over 3 s of which Qt is most | LVGL |

## 3. Structure

```
array (GbE), camera (USB), MCU (UART) --> wcamd: engine, V4L2, recorder, sound out, files
key board (USB HID) --> wcam-ui: Qt view over ui-core
wcamd <-- Unix socket: keys' commands / state, maps, spectra, camera JPEG --> wcam-ui, wcamctl
wcamd <-- the same socket --> wcam-web <-- HTTP on the camera's Wi-Fi --> phone browser
```

- **One owner** for camera, engine and files. UI and web send the same commands. On Android the service
  becomes a native library in the app and the camera code is rewritten; the protocol stays.
- **ui-core** (C++17, no Qt): pages, keys, state, limits, labels. In: key events and service
  messages. Out: a description of the screen and messages. The Qt view draws it; `wcamctl` draws
  it as SVG, so everything but Qt is tested without a screen.
- **Protocol**: lines of words with binary payloads: `../app/README.md`.
- **Frames**: the camera gives 1080p30 only as MJPEG or H.264 (`device.md` 4). The service passes the
  MJPEG on as received, and the UI decodes it (about a quarter of a core [E]) and converts in a
  shader. Sharing decoded YUV in a memfd, or dma-buf, only if measured to matter.
- **Maps**: float grids over the socket, newest wins; the shader colours them and applies the lens
  model. The map lags the picture: 40 ms window, focus sweep up to 200 ms; match by host time.
- **GPU sharing**: beamforming may hold 40-60 % of the GPU. Long compute submissions could make the
  UI miss frames; how Turnip and this GPU preempt is not known. Test first; split the work if needed.
- **Recordings** are made by the service: camera JPEGs as they come (about 4.5 MB/s, 1.3 GB for 5 min
  [E]) plus a log of maps and the listened sound. The annotated still is drawn by the UI, which has the
  fonts, and stored by the service: one drawing for gallery, export and the phone. A clip's
  video is drawn the same way, on export, by a process of its own that the service runs.

**Phone page.** `wcam-web` serves it on the camera's own hotspot (Wi-Fi driver out of tree today
[S:host]), off until switched on at SETUP, which shows QR codes to join and to open it: a web page,
no app, and no joining of other networks. Live picture with map and sources, capture, the captures
and their files. How, and what protects it: `../app/README.md`.

| Way | Camera CPU | Bandwidth, delay [E] | Verdict |
|---|---|---|---|
| MJPEG passed through at 10 fps at most, the map coloured on the camera, the page asking for each view | little [E] | 12 Mbit/s a phone, 0.2-0.5 s | **version 1** |
| WebRTC, H.264 from the chip's encoder, maps on a data channel | decode, convert, control | 2-6 Mbit/s, under 0.3 s | later, if needed |
| H.264 from the USB camera itself | about none | low; second stream not checked | check on the camera |

**Is the H.264 encoder mainline? In code yes, untested by us.** In Linux 7.4 the `iris` driver matches
`qcom,sc7280-venus` and registers an encoder with H.264 and HEVC [S:iris]; `venus` leaves this chip to
it when both are built [S:venus]; arm64 defconfig builds both; the Q6A enables the node [S:dts]. The
test reports found for iris on this chip are of decoding [S:irisml]: **encode is a board test.**
Signed firmware needed. For WebRTC: libdatachannel (MPL-2.0) [S:gh].

## 4. Boot, pulled battery, updates

Chain: ROM -> Qualcomm XBL and UEFI in SPI flash (closed, not ours to tune) -> kernel -> root ->
`wcamd` -> UI [S:q6boot].

| Step | Guess [E] | What to do |
|---|---|---|
| Firmware | 3-7 s | measure; turn off UEFI waits and device probing if the settings exist |
| Kernel | 1-2 s | one UKI, built-in drivers for disk, display, USB; small or no initramfs; `quiet` |
| Userspace | 0.5-1 s | systemd starts only what is needed; Wi-Fi and web after the picture |
| Camera and UI | 1-2 s | **show the camera before the engine is ready**; cache Vulkan pipelines and QML |

If too slow: (a) accept, with an early splash (does UEFI light this screen? not checked); (b) suspend:
near instant, unverified, costs battery; (c) U-Boot: porting, can be slower [S:uboot]. Start with (a).

**Battery pulled** (the MCU's low-pack halt does not cover it): read-only root (erofs or squashfs),
`/etc` and `/var` changes in RAM; a separate ext4 or f2fs data partition. Settings: write new file,
sync, rename. Recordings: append-only, synced every second, so a cut file plays to the cut; no index
written only at the end. Storage: eMMC or NVMe, not microSD (I expect it to fail more [E]); UFS on the
Q6A needs a resistor change and then boots from nothing else [S:q6st].

**Updates** that cannot brick: two root slots, each with its UKI; write the idle one; boot counting
falls back after failed tries, "good" only once there is a map and a picture [S:bootc]. Never update the
SPI firmware in the field. Image from USB stick or web upload. Proposed: `systemd-sysupdate` (little to
carry; less field use [E]); else RAUC (with systemd-boot: not checked). The Nerves port for this board
has A/B slots on GRUB, rollback by hand [S:nerves]. A signature may guard against broken files, but the
owner must be able to install their own image (LGPL, open hardware).

## Trial: packages to approve

On a PC, in a `debian:trixie` image under podman (pull included), versions pinned, names not tried:
`g++ cmake ninja-build libturbojpeg0-dev libcivetweb-dev libvulkan-dev glslang-tools`
`mesa-vulkan-drivers qt6-base-dev qt6-declarative-dev qt6-declarative-dev-tools qt6-multimedia-dev`,
and `qml6-module-` + `qtquick qtquick-controls qtquick-templates qtquick-layouts qtquick-window`
`qtqml-workerscript qtmultimedia qttest`.

Order: (1) `wcamd` from a recording and a fake camera (done, `../app/`); (2) QML view over
`ui-core`, headless (done, `../app/qt/`); (3) on a Q6A with screen and camera: fps, CPU, GPU with beamforming, touch,
power-on to picture, H.264 encode, pull the power 100 times.

## Not checked

- Scores and loads are judgement or estimate; only Qt was run, on a PC with software rendering
  (about 40 ms of CPU a 1280 x 800 frame, which says nothing of a GPU). EGLFS on Turnip; GPU
  preemption; Qt's cost per video frame; touch, gloves and DDC brightness on this screen.
- Cold-boot time, suspend, iris encode, camera's two streams, hotspot throughput.
- LVGL, egui, ImGui, Flutter abilities largely from memory; Slint's keyboard and video import from
  search summaries. Qt's commercial price. The LGPL reading is not a lawyer's.

## Sources

- ac175: FAA AC 20-175, Controls for Flight Deck Systems: https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_20-175.pdf
- ac25: FAA AC 25-11B, Electronic Flight Displays: https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_25-11B.pdf
- 1322: 14 CFR 25.1322, Flightcrew alerting: https://www.law.cornell.edu/cfr/text/14/25.1322
- nasa: NASA-STD-3001 Technical Brief OCHMO-TB-052, Crew Controls: https://www.nasa.gov/wp-content/uploads/2026/10/ochmo-tb-052-crew-controls.pdf
- qvb: https://doc.qt.io/qt-6/qabstractvideobuffer.html
- qvk, qwc: https://doc.qt.io/qt-6/qtvirtualkeyboard-index.html , https://doc.qt.io/qt-6/qtwaylandcompositor-index.html
- lgpl: https://www.qt.io/licensing/open-source-lgpl-obligations; deb: https://sources.debian.org/api/src/qt6-declarative/
- qboot: https://qt.io/blog/2016/04/20/fast-booting-qt-devices-part-1-automotive-instrument-cluster (search summary); slint: https://raw.githubusercontent.com/slint-ui/slint/HEAD/FAQ.md
- gtk: https://blog.gtk.org/2023/11/15/introducing-graphics-offload/ (search summary); wpe: https://github.com/Igalia/cog (the end-of-life thread itself was not read)
- fkb: https://github.com/ardera/flutter-pi/issues/153 (2021, search summary); gh: GitHub API, 2026-12-24: https://api.github.com/repos/sony/flutter-embedded-linux and likewise
- iris: https://raw.githubusercontent.com/torvalds/linux/master/drivers/media/platform/qcom/iris/iris_probe.c
- venus: https://raw.githubusercontent.com/torvalds/linux/master/drivers/media/platform/qcom/venus/core.c
- dts: https://raw.githubusercontent.com/torvalds/linux/master/arch/arm64/boot/dts/qcom/qcs6490-radxa-dragon-q6a.dts
- irisml: https://ratatoskr.run/linux-media/2026/04/3536489/t (search summary); host: `host-options.md` 3
- q6boot: https://github.com/monoflow-ayvu/nerves_system_dragon_q6a , https://docs.radxa.com/en/dragon/q6a/hardware-use/boot (search summaries); uboot: https://www.linaro.org/blog/initial-u-boot-release-for-qualcomm-platforms/ (search summary)
- q6st: https://docs.radxa.com/en/dragon/q6a/getting-started/install-system/usb-system/usb-ufs (search summary); bootc: https://systemd.io/AUTOMATIC_BOOT_ASSESSMENT/; nerves: https://github.com/bbangert/nerves_system_dragon_q6a
