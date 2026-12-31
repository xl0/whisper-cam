# Code

Research stage: no boards yet. Gateware and host software run in simulation.
Start with `docs/design.md`: spec, block diagram, boards, risks.

- `docs/CRY8124.md`: published specs of the reference camera, its siblings and peers.
  `docs/cry8124-array-from-render.csv`: its 208 microphone holes, measured by us off a render
  in the manual (mm, about 3 %).
- `docs/datasheets/`: an extract (`<PART>.md`) per part: source URL, sha256 of the PDF, pinout,
  limits, what the design relies on, what is easy to get wrong, what was not checked.
- `docs/teardown/`: report on the CRY8124 teardown video.
- `docs/teardown/img/`, `docs/fcc/img/`: the pictures, other people's work. Ignored by git, so new
  ones need `git add -f`.
- `docs/microphones.md`: comparison of ultrasonic MEMS microphones, the effect of the hole through
  the board, and what to measure on samples.
- `agent-loop/`: scripts that check the work; its `README.md` says how to run each.
- `docs/array.md`: array layout, partial builds, tolerances, beamforming method, all simulated.
  `docs/array-208.csv`: the proposed positions, with the build each belongs to, and which
  microphones share data and clock.
- `host/`: the host software (C++17, Vulkan compute): engine library behind `src/engine/engine.h`, no
  window system in it; viewer and headless clients; `sim.py` makes scenes as recordings in the
  gateware's packet format; `test.py` checks maps against `agent-loop/array/sim.py`.
- `gateware/`: Verilog for the ECP5: PDM capture, two FIR stages to 240 kS/s, UDP over gigabit
  Ethernet. Same core for the array and the small board (`--board tile`; its USB3320 can be read, a USB device is not
  written). `scripts/check_board.py` compares the pins with the boards as drawn. `sim/run.py` compares
  every sample with a model of the filters; `scripts/build.py` places and routes. Packet format and
  registers: its README. A 3.3 V bank cannot read 1.8 V data, and the tools do not say so. Below a
  gigabit link nothing is streamed: only the LED and the host's own network card can tell.
- `docs/device.md`: the parts around the array, power budget, cost of one unit.
- `app/`: the camera's app. `ui-core/`: keys, pages and state, keys in, a description of the screen
  out, no Qt. `service/`: `wcamd` owns engine, camera and files, talks over a Unix socket (protocol:
  `app/README.md`). `qt/`: `wcam-ui`, a thin QML view over `ui-core`; `qt/try.sh --bezel` shows it on
  a PC with the device's keys drawn round it, `qt/test` tests it headless. The screen, not the
  service, draws a capture's report picture (it has the fonts) and hands it over to be stored; the
  service runs `wcam-ui` without a screen to turn an exported clip into a video, for the same reason.
  `cli/`: drives the service by key names and draws the screen as SVG.
  `web/`: `wcam-web`, the phone page, a client of the service with its own small HTTP server. It runs
  `ui-core` as the screen does and sends the result; the page's script only draws, it knows no colours
  of levels and no geometry. `web/hotspot.sh` has never run on a real Wi-Fi.
- `agent-loop/qt/`: Debian tree with Qt 6 under `.local/qt/`, to build and run the view without root.
- `docs/app.md`: functions of the app, its controls, toolkit comparison, processes, boot.
- `docs/power.md`: the power design to schematic level, on paper.
- `firmware/power/`: the power microcontroller. `power.c` is all behaviour, no registers; `test.c` runs
  it in a model of the circuit, `live.c` in real time on a pty against `wcamd --mcu`. The register
  layer `stm32g031.c` has never run. Pitfalls: its millisecond clock wraps after 49.7 days, so old
  times are dragged along; asleep it cannot see a battery changed; the converter clock must run before
  their first EN, and EN fall before it stops.
- `docs/array-board.md`, `docs/carrier-board.md`, `docs/controls-board.md`: what to draw for each board:
  circuits, values, connectors with pin tables, layout rules, test points. Rails stay in `power.md`.
  `docs/array-208-placement.csv`: parts among the microphones, found and checked by
  `agent-loop/array/place.py`; a proposal that the layout may change.
- `docs/first-order.md`: shopping list, each item with the question it settles; what to do first.
- `hardware/tile/`: KiCad 11 project of the 32-microphone test board, routed and
  reviewed, not ordered; `ORDER.md` is its checklist. Microphones and capacitors stand as in `docs/array-208-placement.csv`; the microphones' 3.3 V is
  a copper area under the patch, ground on both inner layers. In KiCad the front is the side with the
  parts, so the array's coordinates (seen from the sound side) are mirrored: x = 150 - x, y = 100 - y. Its library `wcam` is made
  by `hardware/lib-tools/wcam_lib.py`, the microphone's 3D model by `mic_model.py` (KiCad ships none);
  `fab.py` turns KiCad's export into the fab's files (part middles, order numbers); the footprints' origin is the sound port, so a microphone is
  placed at its coordinate in the array.
- `hardware/array/`: the 208-microphone board, routed, not ordered; runs alone at a PC (USB-C for supply and programming, network jack) or at the carrier
  (variant `camera` without those parts); netlist check `lib-tools/check_array_net.py`; `ORDER.md` is its checklist, `lib-tools/fab.py`
  makes the lists for each build. `lib-tools/labels.py` places the names on the silkscreen, all together: run it again
  after moving parts; `assembly.pdf` has every part's name in its outline. `buffer.kicad_sch` is used 13 times. The schematic has no global labels (`PLAN.md`, "Schematics");
  `lib-tools/same_netlist.py A.net B.net` shows that a redraw joins the same pins; `check_return.py` counts the signals that cross a gap
  in the plane below them. `array_sch.py`, `array_pcb.py` and
  `array_lib.py` drew its beginning; the KiCad files have gone on since and are the truth. `check_array.py`
  compares the schematic with `docs/array-208*.csv` and the FPGA pins with `gateware/scripts/pins.py`: run it
  after every change. The FPGA lies at (0, -84), turned 45 degrees. Its balls come from the routing:
  `docs/array-208-balls.csv` goes through `wiring.py` into the tables and `pins.py`; changing a ball means
  schematic, sync and tracks too. The RGMII bundle on the parts' side is laid by hand: keep it.
- `hardware/carrier/`: schematic of the carrier board (computer module's socket, power, Wi-Fi, USB, HDMI; 11 sheets, `buck.kicad_sch` used three
  times), routed, reviewed, its finds mended. The KiCad files are the truth; `lib-tools/carrier_lib.py`, `carrier_models.py` made its library.
  After every change, in its folder: `kc export netlist -o OUT && python3 ../lib-tools/check_carrier.py OUT/carrier.net` (pins, voltages,
  thresholds, order numbers against `docs/carrier-board.md`, `docs/power.md`), and `check_carrier_place.py` on the board
  (module's pads, heights, distances to pins, screws). `place_carrier.py`, `setup_carrier_board.py` made the first placement: running them
  again undoes what was moved by hand.
- `hardware/case/`: the whole camera as a FreeCAD model. `freecadcmd case.py` builds it from numbers at its head, says
  what collides, the weight, the balance and what it lies on. `freecad live.py` is a window that follows each new state
  and takes over changes of its own script: leave it open, never restart it for an update. Its button pulls the camera
  apart; `echo 100 > out/apart` presses it from outside. `cp SCRIPT out/do.py` runs a script in it.
  `inventor.py` sets any FreeCAD's mouse and keys as in Autodesk Inventor. `apart.py` draws the exploded picture with names.
  **In the model +X is the user's left** (FreeCAD is right-handed; Y points to the user). The carrier board is the real one:
  `boards.py` takes KiCad's STEP into `carrier.brep`, run it after the board changed. The rest are blocks of true size; screw bosses, seams and cables are missing.
- `hardware/case/body.py`: the newer case, a milled body in two halves with side grips (first model, 1.85 kg); `case.py` is the old one with the pistol grip. Shared
  helpers in `shapes.py`; `section.py` cuts it open; `apart.py`, `live.py`, `../render/meshes.py` take `MODEL=body`, `studio.py --model body`.
- `hardware/lib-tools/colours.py`: KiCad's colours as in `docs/img/*-copper.png` (theme `whisper`, faint areas, a colour per data line); for closed projects.
- `hardware/tile/`: the small board: 32 microphones round a camera hole (`docs/array-32.csv`), own FPGA, two USB-C ports ("Program", "Data" with sound data), network
  jack, the array's flat cable plug. Routed (94 x 169 mm), reviewed, ready to order (`ORDER.md`). Check: `lib-tools/check_tile.py`.
  `tile.power.toml`: supplies and loads, read by router, power check and review.
- `hardware/render/`: pictures in Blender (5.3.1 in `.local/blender/`): `meshes.py` (case to meshes), `studio.py` (matte, light from all sides; shots front, back, apart,
  array, carrier; its head tells the input files).
- `docs/array-link.md`: the flat cable that joins array and carrier (on both boards), and the bench board, not
  drawn.
- `docs/test-plan.md`, `docs/tile-requirements.md`: tests and calibration; the 32-microphone tile,
  complete enough to draw its schematic from.
- `docs/host-options.md`: processor modules by mainline kernel and open GPU driver; 6a: module or bare chip on our own
  board, with `docs/radxa-cm5-pins.csv` (every pin of the Radxa CM5 beside the Raspberry Pi CM5's).
- `docs/soniccam-review.md`: SonicCam-64 rechecked from its source and the datasheets.
- `docs/architecture-options.md`: data rates, compute, FPGA, host and link options, three candidates.
- `docs/fcc/`: what the FCC photos show of the CRY8120 series and the 64-microphone CRY8024.
- `docs/prior-art.md`: open builds, algorithms, patents to read, and what we should reuse.
- `.local/` (not in git): datasheet PDFs in `datasheets/`, the video and all its frames in
  `teardown/`. PDFs stay out because their redistribution terms vary; the extracts say
  where to fetch them.
- `pyproject.toml`: Python environment (`uv sync --group research`). The `research` group
  has yt-dlp, which needs `--js-runtimes node` here.
