<!-- SPDX-License-Identifier: MIT -->
# The camera's app

The logic of the controls, the service that owns engine, camera and files, the screen (Qt 6 QML, a
thin layer over `ui-core`) and a client that stands in for it. What the controls do:
[`../docs/app.md`](../docs/app.md) "Controls". MIT licence.

![live screen, made-up content](mockup.svg)

## Build and run

Needs what `../host/` needs (without its viewer), plus libturbojpeg, libpng, SDL2; for the end-to-end
test Python with numpy and matplotlib.

```
cmake -S app -B /tmp/wcam-app -G Ninja && cmake --build /tmp/wcam-app
python3 host/sim.py /tmp/two.wcr --mics 128 --source noise,-18,8,1.5,-30,22000,28000 \
    --source noise,15,-10,1.5,-36,38000,44000
/tmp/wcam-app/wcamd --file /tmp/two.wcr --mics 128 --data /tmp/wcam-data --sim &
/tmp/wcam-app/wcamctl until:"marker 2" TR TD TD wait:1 T1 L2 show shot:/tmp/screen.svg
```

`wcamctl - ` reads the steps from standard input; the interface's state lives as long as it runs.
`wcamctl --help` lists steps, `wcamd --help` options. Without a recording `wcamd` receives the
array's stream (`--port 5005 --fpga IP`). `-DWCAM_SERVICE=OFF` builds the interface alone.

## The screen: `wcam-ui`

Try it on a PC, in a window with the device's keys drawn round the screen (needs the Qt tree once:
`../agent-loop/qt/setup.sh`; X11; what "Build and run" needs for `wcamd`):

```
app/qt/try.sh --bezel          # [--sound]: let it play what is listened to
```

It builds both, makes a recording with two leaks, starts `wcamd` with the simulated camera, and
opens the window; settings and captures stay in `.local/qt/build/try/`. Click the caps (the wheel
turns the knobs), touch the screen with the mouse, or use the keyboard (`wcam-ui --help`; keys by
their places on a US layout):

| Control | Keys |
|---|---|
| soft keys, left / right, top to bottom | `1`..`5` / `6`..`0`; also F1..F5 / F6..F10 |
| soft keys under the screen | `Z X C V B` (`C` also Esc) |
| left knob: turn, push | `A` `D`, `S` |
| right knob: turn, push | `J` `L`, `K` |
| trigger: half (hold: capture), full | Space, `F` |
| thumb stick, its select key | arrows, Enter |
| in a note | letters and digits are typed, Backspace deletes, F1..F10 are the soft keys |
| quit | Ctrl+Q |

The key board's own codes (F13.., `ui::key_code`) work too. On the device: `wcam-ui` without
`--bezel`, full screen 1280 x 800 (`QT_QPA_PLATFORM=eglfs`; `QT_QPA_EGLFS_HIDECURSOR=1`).

- **No logic of its own**: keys, fingers and messages go to `ui::Ui`, the QML draws `ui::Screen`.
  What both views need is in `ui-core`: the map's colours (`map_image`), geometry (`soft_rect`,
  `row_rect`, `project`), which camera frame goes with the map.
- **Frames**: JPEG to YUV on a thread of its own (turbojpeg), into a `QVideoSink`; one waits at
  most, the newest wins. 4:2:0, 4:2:2 and grey.
- **Picture and map by host time**: the map lags, so `Ui` holds the picture back by as many frames
  (at most 0.3 s). A frozen frame is shown as it comes.
- **Lens and alignment**: `project()` / `unproject()` in `ui.h` alone: a placeholder pinhole on the
  array's axis, 105 degrees across.
- **Without the service**: red NO SERVICE, no picture, map or battery level, keys that need it
  dark; it reconnects every 0.5 s. Settings come back from the service, the page stays.
- **Report picture** (`report.cpp`): `ui-core` asks for one when a capture is saved, its note
  changes, or the gallery finds none; the screen draws it on a thread and sends it to the service to
  keep. It is the camera's picture at its own width (at least 1280), stretched to the screen's
  shape, with map (`map_image`), rings, numbers and levels, and lines of time, settings and note
  under it. The service has no font, so without a screen running there is none until the gallery
  shows that capture.
- **Exported clip** (`video.cpp`, no screen: `wcam-ui --export-clip CLIP DIR`): see "Export".
- **Font**: DejaVu Sans (Bitstream Vera licence with DejaVu's public-domain changes; free to ship).
- **Licences**: Qt Quick, Multimedia, Network under LGPLv3, linked dynamically. Multimedia needs its
  FFmpeg backend for video, and Debian's FFmpeg is built as **GPL**: before shipping an image,
  build FFmpeg as LGPL or meet the GPL for it.

## Test

| What | How |
|---|---|
| Controls: pages reachable and left, no live key without a label, trigger, long press, repeat, two keys, alerts | `/tmp/wcam-app/ui_test` |
| End to end: two leaks, keys to select, narrow, freeze, capture, note, review, clip, export, delete, killed service; files and picture checked. The protocol itself: phrase files, report pictures, playing, cut and old clips (sound goes to a file), the export's progress, stop and failures (with a stand-in exporter) | `python3 app/test_e2e.py /tmp/wcam-app` (about 1 min, Vulkan; `--keep DIR` to look at the files and screenshots) |
| Both | `ctest --test-dir /tmp/wcam-app` |
| Screen, headless, against a fake service: real key and mouse events; every word on screen where `ui-core` says, whole and apart; map and colours at the right pixels; lost, hung and restarted service; no camera, no map; latency, CPU. Beside it: the report picture's pixels, playing a clip, the phrase file, the real exporter (full drive, no drive, killed) with its video read by ffprobe, ffmpeg and GStreamer (needed on the PC, with numpy) | `app/qt/test` (builds in the Qt tree; about 40 s); screenshots in `.local/qt/build/ui-test/` |
| Screen against a real `wcamd` on two leaks | `app/qt/test /tmp/wcam-app` |
| ... memory over minutes of streaming, key presses and reconnects | `app/qt/test --soak 300` |

## Structure

```
ui-core/   ui.h ui.cpp   keys, pages, state -> Screen and messages; no window library, no clock
           proto.h       the protocol and the settings' defaults, shared with the service
           test.cpp
qt/        view.cpp      socket, events, clock, decoding thread, map and spectrum items
           report.cpp    the report picture
           video.cpp     the exported clip: AVI written here
           *.qml         Panel (the screen), Bezel, Scene;  main.cpp;  test.cpp, test, try.sh
service/   wcamd.cpp     the loop: clients, engine, maps, source ids, sound, captures, clips, health
           camera.*      V4L2 MJPEG, or a drawn scene
           player.*      a clip read back, by position
           store.*       settings, phrases, captures, clips; safe against power loss
cli/       wcamctl.cpp   keys by name, the socket; render.cpp draws Screen as SVG
```

**A view** links `ui_core`: `Ui::key()` for each key event (`key_from_code` of the evdev code and
modifiers; time from CLOCK_MONOTONIC), `Ui::tick()` some 50 times a second, `Ui::message()` for each
message and `Ui::disconnected()` when the link goes, send what `Ui::take()` returns, draw
`Ui::screen()` with `Ui::model()`'s frame and spectrum and `map_image()`. Touch: `stroke`, `type`.
A view with fonts also calls `Ui::take_still()`, draws it and hands it back with `still_done()`.
CMake: `-DWCAM_QT=ON` builds the screen (Qt 6.8), `-DWCAM_CLI=OFF` drops `wcamctl` (libpng).

## Protocol

Unix stream socket, by default `$XDG_RUNTIME_DIR/wcamd.sock`, mode 0660. A message is a line of
words; if the last is `+N`, N bytes of payload follow. In a word, bytes up to space, `%` and `+` are
`%XX`; `%00` alone is the empty word. Times are CLOCK_MONOTONIC seconds. Floats are little-endian
float32.

Client to service:

| Message | |
|---|---|
| `sub maps frames spectrum` | ask for the heavy streams, any of them |
| `set KEY VALUE` | a setting (`proto.h`); the others are told |
| `select ID` | the source to follow with beam and spectrum; 0: none |
| `audio 0/1` | sound of it (straight ahead without one) |
| `click T` | a key went down or up: hold maps, mute |
| `freeze T` / `unfreeze` | T: when the key went down; 0 or left out: now (also below) |
| `capture T`, `rec 0/1` | a picture; a clip (5 min at most) |
| `items`, `show ID` | the list; picture and map of one (a clip: opened, standing at its start) |
| `play ID POS 0/1` | a clip at `POS` seconds, standing or running; `ID` empty: stop. One at a time |
| `annotate ID NOTE +N` | keep this JPEG as `report.jpg`; refused if the capture's note is no longer `NOTE` |
| `note ID TEXT`, `delete ID`, `export ID` | |
| `export_stop` | the clip export that runs |
| `get ID NAME` | a whole file: `meta`, `picture.jpg`, `report.jpg`, `map.bin`, `raw.wcr`, `video.mjpeg`, `maps.bin`, `audio.pcm`, `log` |
| `sim batt N`, `sim camera 0/1`, `quit` | only with `--sim` |

Service to client:

| Message | |
|---|---|
| `hello 1`, then every `set`, `state`, `sources`, `phrases` | on connecting |
| `state k=v ...` | 10 a second: `frozen rec(s, -1) audio disk(MB) camera nomap lost bad error batt(%, if known) phrases(why the file is not used) export(ID:PERCENT of a clip on its way) link`; from the power microcontroller also `batt_min usb pack_temp(C) power_warn(low,hot,weak) halt(why) halt_left(s)` |
| `phrases PHRASE...` | when the file changes; none: the built-in list |
| `sources ID,UX,UY,DB,FOCUS,OUTSIDE,ECHO_OF ...` | with each map; direction cosines, +x right, +y up |
| `map NUMBER HOST_TIME FROZEN NX NY SPAN_X SPAN_Y THRESHOLD +N` | level map, then sharpened, NX*NY floats each |
| `spectrum all/beam BIN0_HZ BIN_HZ +N` | dB |
| `frame T +N` | camera JPEG; while frozen, the frozen one only |
| `saved ID`, `msg LEVEL TEXT` | |
| `items`, `item ID KIND WHEN NOTE`..., `itemsend` | |
| `previewsources ID SELECTED SOURCE...` | with a playing clip: the sources of that moment, as in `sources` |
| `preview ID +N`, `previewmap ID NX NY SPAN_X SPAN_Y THRESHOLD +N`, `file ID NAME +N` | |
| `previewstill ID +N` | with `show` of a picture: its report picture; empty: none yet |
| `changed ID` | a picture's note changed: its report picture is gone |
| `playing ID POS LENGTH 0/1` | 10 a second while running, and after `play`; `preview` and `previewmap` of that moment come with it |

**Phone page**: no web server yet. It is meant to be one more client of this socket
(`sub frames maps`, `capture`, `items`, `get`), passing the JPEGs through and the maps on a
WebSocket. The socket has no authentication: the web server must do that.

## Files

`DATA/settings` (`key value` lines), `DATA/next`, `DATA/phrases.txt`, `DATA/captures/NNNN/`:

- picture: `meta`, `picture.jpg`, `map.bin` (as a `map` payload), optionally `raw.wcr` (1 s before
  the press; `../host/README.md` "Formats"). The directory appears whole or not at all. Then
  `report.jpg`, once a screen has drawn it.
- clip: `meta`, `video.mjpeg` (JPEGs back to back), `maps.bin`, `log` (`frame T OFFSET SIZE`,
  `map T OFFSET SIZE THRESHOLD`, `sources T SELECTED SOURCE...` with each map, `audio T OFFSET SIZE`,
  `set T KEY VALUE` for band, focus, range and floor changed meanwhile, `key T`; T from the start),
  and `audio.pcm`
  (16 bit, 48 kHz, mono) of what was listened to while it recorded, whatever the volume; no
  listening, no file. Appended, synced every second: a cut clip is good to the last second.

**No sound, why** (`wcamd --link /sys/class/net/IF`, the array's network port): while no map comes,
`link` in `state` says what the port knows, and the screen's NO SOUND says it: `missing` (no such
folder), `off` (port down: `carrier` cannot be read), `down` (no link: cable, board), `slow:MBIT`
(100 or less: the array sends nothing below a gigabit), `silent` (link fine, no packets for 1 s).
Empty: packets come, or nothing can be said. Without `--link`, or with `--file`, never set. Linux
only reads of `carrier` and `speed`: any folder of plain files will do for a test.

**Battery and halt** (`wcamd --mcu /dev/ttyS6`): status lines of the power microcontroller
(`../firmware/power/README.md`) at 115200 8N1; nothing is sent to it. Lines with a wrong sum are
dropped; 3 s without one and the screen says `BATT --` again. On `state=halt` the clip being
recorded is closed, a running export stopped, settings and raw audio written (waited for 20 s at
most), `sync`, then `--on-halt CMD` is run by `sh`, once; no new clip or export is started. Without
`--on-halt` it is only logged: nothing is ever powered off by default. On the device:
`--on-halt 'systemctl poweroff'`, with the right to do that for the service's user. The port must
not be the boot console.

**Export** (`wcamd --export DIR`): `DIR/NAME/` gets the capture's files as they are, `NAME` the time
it was made and its number, as `2026-12-24_061606_0001`; the screen says `EXPORTED NAME`. The same
capture exported again replaces its folder. Another camera's, or one that a wrong clock gave the same
name, stays (they differ in `uid` in `meta`) and the new one is `NAME_2`, `NAME_3`... A clip also
`clip.avi`, an ordinary video for reports: MJPEG 1280 x 800 (a line more with a note) at 10 frames a
second, as often as maps come, each with map, rings, numbers, levels and the time; 16 bit PCM sound
if the clip has any. 5 minutes: about 400 MB of video, beside up to 2.5 GB of raw files; 100 s and
75 s of CPU on a loaded laptop (not measured on the device). FFmpeg, GStreamer and mpv read it;
Windows and VLC should (not tried); phones and browsers mostly do not.
- A picture is copied by `wcamd`. A clip takes minutes: `wcamd` runs `--exporter CMD --export-clip
  CLIP DIR` (default `wcam-ui`; on a PC with Qt in its tree, `qt/export-in-tree.sh`) at low priority,
  one at a time. The status bar shows the percentage, EXPORT turns into STOP EXPORT on that clip.
- It works in `DIR/NAME.UID.tmp` and renames when all is on the drive: stopped, failed (drive full or
  pulled: a warning says which) or cut short by the service's end, nothing looks whole, and an
  export from before stays. A killed or stopped service leaves the `.tmp`; the next export of that
  clip clears it.

**Phrases**: `phrases.txt` in the data directory (`wcamd --data`), UTF-8, one a line; empty lines
and lines starting with `#` are skipped. At most 32 phrases of 40 characters, the file 4096 bytes.
Read again when it changes. No file: the built-in list. A file that breaks a rule or cannot be read:
the built-in list and an amber caution saying why.

Settings are written 0.5 s after the last change: new file, sync, rename. An engine that stops with
an error is started again every 2 s.

## Not done

- The screen on the device: EGLFS, its GPU, the touch panel. Its brightness setting (nothing acts on
  it).
- Clips recorded before sources were logged have no rings, on playback and exported.
- Key backlight level (`../docs/controls-board.md` 4). The array's temperature, which the
  microcontroller reports (`array=`), is not used.
- Web server. Levels in dB SPL. Camera lens model and alignment (a pinhole, `HFOV_DEG`, in `ui.h`).
- Never run: a real camera, the array, a sound card, a key board, an ARM CPU. Load on the device unknown.
- Scene bands are fixed in `ui.cpp`.
