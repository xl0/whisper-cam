<!-- SPDX-License-Identifier: MIT -->
# The camera's app, without its graphics

The logic of the controls, the service that owns engine, camera and files, and a client that stands
in for the screen. The Qt 6 view is to be a thin layer over `ui-core`. What the controls do:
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

## Test

| What | How |
|---|---|
| Controls: pages reachable and left, no live key without a label, trigger, long press, repeat, two keys, alerts | `/tmp/wcam-app/ui_test` |
| End to end: two leaks, keys to select, narrow, freeze, capture, note, review, clip, export, delete, killed service; files and picture checked | `python3 app/test_e2e.py /tmp/wcam-app` (about 30 s, Vulkan; `--keep DIR` to look at the files and screenshots) |
| Both | `ctest --test-dir /tmp/wcam-app` |

## Structure

```
ui-core/   ui.h ui.cpp   keys, pages, state -> Screen and messages; no window library, no clock
           proto.h       the protocol and the settings' defaults, shared with the service
           test.cpp
service/   wcamd.cpp     the loop: clients, engine, maps, source ids, sound, captures, clips, health
           camera.*      V4L2 MJPEG, or a drawn scene
           store.*       settings, captures, clips; safe against power loss
cli/       wcamctl.cpp   keys by name, the socket; render.cpp draws Screen as SVG
```

**The Qt view** links `ui_core` and does what `wcamctl` does: `Ui::key()` for each key event
(`key_from_code` of the evdev code and modifiers; time from CLOCK_MONOTONIC), `Ui::tick()` some 50
times a second, `Ui::message()` for each message, send what `Ui::take()` returns, draw
`Ui::screen()` with `Ui::model()`'s frame, map and spectrum. Geometry (`soft_rect`, `PICTURE`,
`project`) is in `ui.h`; `render.cpp` is the reference for how it looks. Touch: `touch`,
`drag_band`, `type`.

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
| `items`, `show ID` | the list; picture and map of one |
| `note ID TEXT`, `delete ID`, `export ID` | |
| `get ID NAME` | a whole file: `meta`, `picture.jpg`, `map.bin`, `raw.wcr`, `video.mjpeg`, `maps.bin`, `log` |
| `sim batt N`, `sim camera 0/1`, `quit` | only with `--sim` |

Service to client:

| Message | |
|---|---|
| `hello 1`, then every `set`, `state`, `sources` | on connecting |
| `state k=v ...` | 10 a second: `frozen rec(s, -1) audio disk(MB) camera nomap lost bad error batt(%, if known)` |
| `sources ID,UX,UY,DB,FOCUS,OUTSIDE,ECHO_OF ...` | with each map; direction cosines, +x right, +y up |
| `map NUMBER HOST_TIME FROZEN NX NY SPAN_X SPAN_Y THRESHOLD +N` | level map, then sharpened, NX*NY floats each |
| `spectrum all/beam BIN0_HZ BIN_HZ +N` | dB |
| `frame T +N` | camera JPEG; while frozen, the frozen one only |
| `saved ID`, `msg LEVEL TEXT` | |
| `items`, `item ID KIND WHEN NOTE`..., `itemsend` | |
| `preview ID +N`, `previewmap ID NX NY SPAN_X SPAN_Y THRESHOLD +N`, `file ID NAME +N` | |

**Phone page**: no web server yet. It is meant to be one more client of this socket
(`sub frames maps`, `capture`, `items`, `get`), passing the JPEGs through and the maps on a
WebSocket. The socket has no authentication: the web server must do that.

## Files

`DATA/settings` (`key value` lines), `DATA/next`, `DATA/captures/NNNN/`:

- picture: `meta`, `picture.jpg`, `map.bin` (as a `map` payload), optionally `raw.wcr` (1 s before
  the press; `../host/README.md` "Formats"). The directory appears whole or not at all.
- clip: `meta`, `video.mjpeg` (JPEGs back to back), `maps.bin`, `log` (`frame T OFFSET SIZE`,
  `map T OFFSET SIZE`, `key T`; T from the start). Appended, synced every second: a cut clip is good
  to the last second.

Settings are written 0.5 s after the last change: new file, sync, rename. An engine that stops with
an error is started again every 2 s.

## Not done

- The Qt view; an annotated still (picture with map and note burnt in); playing a clip in the gallery.
- Battery and temperature: the UART link to the microcontroller, and `halt` from it (`../docs/power.md`
  5). Key backlight level (`../docs/controls-board.md` 4).
- Web server. Levels in dB SPL. Camera lens model and alignment (a pinhole, `HFOV_DEG`, in `ui.h`).
- Never run: a real camera, the array, a sound card, a key board, an ARM CPU. CPU load not measured.
- Phrases and scene bands are fixed in `ui.cpp`.
- Screen brightness is a setting that nothing acts on.
