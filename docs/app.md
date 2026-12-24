# The touch app: what it does, what it is built with, how it starts

Checked 2026-12-24. **Nothing was built or run.** Tags: [S:x] sourced ("Sources"), [C] calculated,
[E] estimated, no source.

## Conclusions

1. **Qt 6.8 or later with QML, on EGLFS (KMS, no compositor).** It has a public way to hand our own
   video frames to the scene [S:qvb], touch and scrolling are mature, it tests without a screen, and
   it runs on Android. Score 83 of 100.
2. **Alternative: a web page in a kiosk browser** (75): one UI for screen and phone; worse video path.
3. **Two processes**: a service (engine, camera, recording, audio, web server; no Qt) and the UI, one
   of its two clients; phones are the other. A UI crash then does not lose a recording.
4. **The engine lacks**, in order: audio of a chosen direction, host time on each map, a ring of the
   past (freeze, pre-trigger), a `save()` that does not stop reception, level calibration in dB SPL.
5. **Hardware to decide now: one or two physical keys** (capture, freeze). The hand on the grip
   cannot reach the screen, and gloves may not work on it [E].
6. **A live picture in "a few seconds" is not shown to be possible**: closed Qualcomm firmware runs
   first and no cold-boot time was found. Guess: 6-12 s [E]. Measure on the first board.
7. **Licence care**: use Qt under LGPLv3 only; no Qt Virtual Keyboard, Wayland Compositor [S:qvk]
   [S:qwc] (nor, from memory, HTTP Server): GPL. Sellers must let the owner replace Qt [S:lgpl].

## 1. The app

Use: hold by the grip, sweep, narrow the band, walk closer, confirm, record. So: camera picture full
screen (1280 x 720, bar below), controls at the edges, dark high-contrast theme, nothing that needs
two fingers, no information by sound alone. Glove targets 15 mm = 112 px [C, 7.4 px/mm].
Screens: **Live** (default), **Gallery**, **Settings** (self-check, calibration, about).

| Version 1 | Engine today | To add (engine unless "app" or "service") |
|---|---|---|
| Picture with map; range and threshold | `levels`, `functional`, grid, `threshold` | app: colours, lens model, camera alignment; `Result`: host monotonic time, to match camera frames |
| Band: drag on spectrum, presets, full | `spectrum`, `configure(band)` | app: presets, peak hold, auto band later |
| Focus: auto, manual; distance of a source | `Settings.focus`, `Peak.focus` | nothing |
| Source list, max count | `sources`, loudest first | service: stable ids and hold time, or the list flickers |
| "Possible reflection", "out of view" | `echo_of`, `extra`, `outside` | app: wording; never marks tones; "out" may be behind |
| Level readout | dB re full scale | dB SPL: sensitivity constant; until then "dB (rel.)" |
| Freeze | none; app can keep the last map | ring of the last 10 s of packets and reprocessing, to change band on a frozen scene |
| Picture with note (typed text) | none | service: camera JPEG + map + settings; app: annotated JPEG, own small keyboard |
| Video, 5 min max | none | service: camera MJPEG + map log with host time |
| Raw audio with a capture (option) | `record()`, forward only | pre-trigger; `save()` holds the mutex reception needs, so a long write would lose packets (read in code) |
| Gallery: view, delete, export to USB | none | app and service |
| **Listen to a source**, shifted to audible | none | `listen(direction, distance, band)` and a stream of samples: delay-and-sum, shift down; also gives that source's spectrum |
| Settings (units, brightness, time, Wi-Fi) | `configure` | app; brightness over DDC, untested |
| Battery, temperature, shutdown | none | service: UART to the MCU (`power.md` 5); protocol to write |
| Self-check, bad channels | `check`, `agreement`, `check_bins`, `Status.bad` | app: guided screen (noise source off axis), pass or fail; keep a history |
| Health line | `lost`, `skipped`, `error`, `fpga_dropped` | app; service restarts the engine after an error |
| Phone page: view, capture, download | none | service |

The engine reads a calibration CSV at start; air-jet self-calibration and absolute level come later.

**Waits:** scenes (leak, discharge, valve), leak rate, steady/transient averaging, focus region, voice
and photo tags, reports, search, PRPD, thermal, burned-in MP4 export (needed soon for reports:
re-render offline, encode), Bluetooth audio, GPS, languages.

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
array (GbE), camera (USB), MCU (UART) --> wcamd: engine, V4L2, JPEG decode, recorder, audio out
wcamd <-- Unix socket: state, maps; YUV frames in memfd --> wcam-ui (Qt: video, map, controls)
wcamd <-- hotspot: HTTP, camera JPEG as received, maps on a WebSocket --> phone browser
```

- **One owner** for camera, engine and files. UI and web send the same commands. On Android the service
  becomes a native library in the app and the camera code is rewritten; the protocol stays.
- **Frames**: the camera gives 1080p30 only as MJPEG or H.264 (`device.md` 4), so zero-copy from V4L2
  is not possible for the decoded picture. SC7280's JPEG block has no mainline decoder that I know of.
  Decode once on the CPU (about a quarter of a core [E]) into shared YUV planes; the UI uploads them
  and converts in a shader: 4:2:2 is 124 MB/s [C]. Add dma-buf only if measured to matter.
- **Maps**: float grids over the socket, newest wins; the shader colours them and applies the lens
  model. The map lags the picture: 40 ms window, focus sweep up to 200 ms; match by host time.
- **GPU sharing**: beamforming may hold 40-60 % of the GPU. Long compute submissions could make the
  UI miss frames; how Turnip and this GPU preempt is not known. Test first; split the work if needed.
- **Recordings** are made by the service: camera JPEGs as they come (about 4.5 MB/s, 1.3 GB for 5 min
  [E]) plus a log of maps and settings. The UI supplies the annotated still. Gallery replays both.

**Phone page.** The service serves it on the camera's own hotspot (Wi-Fi driver out of tree today
[S:host]).

| Way | Camera CPU | Bandwidth, delay [E] | Verdict |
|---|---|---|---|
| MJPEG passed through at 10 fps, maps on a WebSocket, drawn by the page | about none | 12 Mbit/s a phone, 0.2-0.5 s | **version 1** |
| WebRTC, H.264 from the chip's encoder, maps on a data channel | decode, convert, control | 2-6 Mbit/s, under 0.3 s | later, if needed |
| H.264 from the USB camera itself | about none | low; second stream not checked | check on the camera |

**Is the H.264 encoder mainline? In code yes, untested by us.** In Linux 7.4 the `iris` driver matches
`qcom,sc7280-venus` and registers an encoder with H.264 and HEVC [S:iris]; `venus` leaves this chip to
it when both are built [S:venus]; arm64 defconfig builds both; the Q6A enables the node [S:dts]. The
test reports found for iris on this chip are of decoding [S:irisml]: **encode is a board test.**
Signed firmware needed. Libraries: civetweb (MIT); libdatachannel (MPL-2.0) for WebRTC [S:gh].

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

Order: (1) `wcamd` from a recording and a fake camera; (2) QML live screen, headless (screenshots,
synthetic touches); (3) on a Q6A with screen and camera: fps, CPU, GPU with beamforming, touch,
power-on to picture, H.264 encode, pull the power 100 times.

## Not checked

- No toolkit was run: scores and loads are judgement or estimate. EGLFS on Turnip; GPU preemption; Qt's
  cost per video frame; headless rendering; touch, gloves and DDC brightness on this screen.
- Cold-boot time, suspend, iris encode, camera's two streams, hotspot throughput.
- LVGL, egui, ImGui, Flutter abilities largely from memory; Slint's keyboard and video import from
  search summaries. Qt's commercial price. The LGPL reading is not a lawyer's.

## Sources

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
