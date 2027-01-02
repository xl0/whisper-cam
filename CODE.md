# Code

Design stage: no boards built. Gateware and host software run in simulation.

## Documents, for people (plain English; keep them so)

- `README.md`: what it is, where to find what.
- `docs/ARCHITECTURE.md`: how it works and why; start here. Glossary at its end: one name for one thing.
- `docs/REQUIREMENTS.md`: what it must do, each item decided / proposed / open; open questions; decisions with dates.
- `docs/boards/`: `array`, `small-board` (= `hardware/tile`), `carrier`, `array-link` (flat cable), `controls`, `power`: circuits, values, pins,
  layout rules. Code and checks cite their section numbers: keep them. **Read by checks**: the pin table in `array-link.md`
  (`check_array.py`, `check_tile.py`), the table of balls in `small-board.md` (`check_tile.py`).
- `docs/TEST_PLAN.md`: bring-up, measuring, calibration.
- `docs/research/`: dated records, not kept up; each head says what became of it. `array-simulation.md` stands until the
  notebooks of `docs/acoustics/` replace it.
- `docs/simulations/`: simulations of circuits, with their figures. `case_heat_3d/` cuts any committed `sandwich.py` into bricks of all parts (`cells.py`) and solves the heat on another machine (`CCX_HOST`).
- `docs/figures/`: SVG, each drawn by a script in `src/`: `python3 docs/figures/src/all.py [NAME] [--png DIR]` draws, checks overlaps and connections; with
  `--board tile=NETLIST` circuits are compared with the board. How to draw one: head of `src/fig.py`. Look at the PNG after a change.
  `places.py` and `flat-cable.py` read the KiCad boards and `array-link.md`: run them after those change. The circuits of the simulations: `docs/simulations/circuits.py`.
- `docs/datasheets/`: an extract (`<PART>.md`) for each part: source URL, sha256 of the PDF, limits, what is easy to get wrong.
- After moving or renaming anything: `python3 agent-loop/docs/check_links.py`.

## Data files in `docs/`, read by code by path

- `array-208.csv`: positions, build each belongs to, line, clock, SELECT. `array-208-wiring.csv` is made by `gateware/scripts/wiring.py`
  from it and `array-208-balls.csv` (balls as routed). `array-208-placement.csv`: parts among the microphones.
- `array-32.csv`: the small board, with type and sound hole of each microphone (2 x 2 groups, `agent-loop/array/mix.py`).
  `radxa-cm5-pins.csv`, `radxa-cm5-footprint.csv`: the module's pins and pads.
- `cry8124-array-from-render.csv`: the reference's 208 holes, measured off a render (mm, about 3 %).
- `docs/research/teardown/img/`, `docs/research/fcc/img/`: other people's pictures. Ignored by git, so new ones need `git add -f`.

## Code

- `agent-loop/`: scripts that check the work; its `README.md` says how to run each.
- `host/`: the host software (C++17, Vulkan compute): engine library behind `src/engine/engine.h`, no
  window system in it; viewer and headless clients; packets by network or from the small board at USB
  (`usb.cpp`; `fakeusb.cpp` pretends one); `sim.py` makes scenes as recordings in the
  gateware's packet format; `test.py` checks maps against `agent-loop/array/sim.py`. The camera's own noise
  is left out by frequency (`Settings::exclude`), learned while the camera is swung (`Beamformer::learn`).
  The viewer places everything by the direction of each pixel (`lens.h`: pinhole, or OpenCV's fisheye); wide lenses turn on `Settings::whole`.
- `gateware/`: Verilog for the ECP5: PDM capture, two FIR stages to 240 kS/s, UDP over gigabit
  Ethernet. Same core for the array and the small board (`--board tile`; with a USB device behind its USB3320, made by
  LUNA from `usb/device.py` into `rtl/usb_device.v`, never by hand; `sim/usb_host.h` is the PC in its tests).
  `scripts/check_board.py` compares the pins with the boards as drawn. `sim/run.py` compares every sample with a model of the filters; `scripts/build.py` places and routes. Packet format and
  registers: its README. A 3.3 V bank cannot read 1.8 V data, and the tools do not say so. Below a
  gigabit link nothing is streamed: only the LED and the host's own network card can tell.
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
- `firmware/power/`: the power microcontroller. `power.c` is all behaviour, no registers; `test.c` runs
  it in a model of the circuit, `live.c` in real time on a pty against `wcamd --mcu`. The register
  layer `stm32g031.c` has never run. Pitfalls: its millisecond clock wraps after 49.7 days, so old
  times are dragged along; asleep it cannot see a battery changed; the converter clock must run before
  their first EN, and EN fall before it stops.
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
- `hardware/carrier/`: schematic of the carrier board (computer module's socket, power, Wi-Fi, USB, HDMI, camera head; 12 sheets, `buck.kicad_sch` used three
  times), routed, reviewed, its finds mended. The KiCad files are the truth; `lib-tools/carrier_lib.py`, `carrier_models.py` made its library.
  After every change, in its folder: `kc export netlist -o OUT && python3 ../lib-tools/check_carrier.py OUT/carrier.net` (pins, voltages,
  thresholds, order numbers against `docs/boards/carrier.md`, `docs/boards/power.md`), and `check_carrier_place.py` on the board
  (module's pads, heights, distances to pins, screws). `place_carrier.py`, `setup_carrier_board.py` made the first placement: running them
  again undoes what was moved by hand.
- `hardware/case/`: the whole camera as a FreeCAD model. `freecadcmd case.py` builds it from numbers at its head, says
  what collides, the weight, the balance and what it lies on. `freecad live.py` is a window that follows each new state
  and takes over changes of its own script: leave it open, never restart it for an update. Its button pulls the camera
  apart; `echo 100 > out/apart` presses it from outside. `cp SCRIPT out/do.py` runs a script in it.
  `inventor.py` sets any FreeCAD's mouse and keys as in Autodesk Inventor. `apart.py` draws the exploded picture with names.
  **In the model +X is the user's left** (FreeCAD is right-handed; Y points to the user). The carrier board is the real one:
  `boards.py` takes KiCad's STEP into `carrier.brep`, run it after the board changed. The rest are blocks of true size; screw bosses, seams and cables are missing.
- `hardware/case/sandwich.py`: **the case as decided**: three layers (front piece, aluminium core, back piece), one layout, four rugged shapes `STYLE=bevel|armour|exo|shield` (`shield-deep`: 2.5 mm deeper),
  shapes and fit only; the front is one surface in planes, only the four corner guards stand before the microphones. Guards are cut from one block
  (`hull`, `horn`) one cut after the other (`less`): with many coinciding planes a single cut with a list of tools goes wrong without a word.
  Writes `out/sandwich-STYLE.FCStd` and a STEP file of the made pieces (not in git), prints collisions, the battery's way out, weight, balance, room for fingers;
  `MILL=1` checks whether the core can be cut from behind alone. `MODEL=out/sandwich-bevel freecadcmd section.py` cuts it open (`MODEL=shapes`: all side by side), `meshes.py` and
  `studio.py --model` take the same name. Here the code itself counts X to the user's left.
  Depths are measured from the core's front `F0`, which is flat; camera head, stand-offs and the chip's raised spot are on its back, the batteries in wells of plastic (`WELL_*`, `CUT_*`).
  **`shield` goes on, the others only keep running on the same core.** Doors hook into the core (`DOOR=1` with `section.py` shows it). In `shield` metal carries: the front sheet, screwed to the
  `front frame` and that to the core, and the hollow doors, props between lower corner and core, lifted without play by a wedge at the latch (principle only, no mechanism drawn).
  Floor 4 and rim 3.5 mm come from `docs/simulations/core_strength/`, which cuts other cores by `FLOOR=`, `RIM=`, `RIBS=1` and takes the core alone by `CORE=file.brep`.
- `hardware/case/body.py`: the case before it, a milled body in two halves with side grips (first model, 1.85 kg); `case.py` is the old one with the pistol grip. Shared
  helpers in `shapes.py`; `section.py` cuts it open; `apart.py`, `live.py`, `../render/meshes.py` take `MODEL=body`, `studio.py --model body`.
- `hardware/lib-tools/colours.py`: KiCad's colours as in `docs/img/*-copper.png` (theme `whisper`, faint areas, a colour per data line); for closed projects.
- `hardware/tile/`: the small board: 32 microphones round a camera hole (`docs/array-32.csv`), own FPGA, two USB-C ports ("Program", "Data" with sound data), network
  jack, the array's flat cable plug. Routed (94 x 155.5 mm), reviewed, ready to order (`ORDER.md`). Check: `lib-tools/check_tile.py`.
  `tile.power.toml`: supplies and loads, read by router, power check and review.
  In KiCad the front is the side with the parts, so coordinates seen from the sound side are mirrored: x = 150 - x, y = 100 - y (array too).
  Library `wcam` comes from `lib-tools/wcam_lib.py`, the microphone's 3D model from `mic_model.py`; `fab.py` turns KiCad's export into the fab's
  files. The microphone footprint's origin is the sound port, so it is placed at its coordinate.
- `hardware/render/`: pictures in Blender (5.3.1 in `.local/blender/`): `meshes.py` (case to meshes), `studio.py` (matte, light from all sides; shots front, back, apart,
  array, carrier; `--stand` puts it on a ground, `--signal` changes the signal colour, `--hands` and `--sling` add hands or a hook; its head tells the input files), `sheet.py` (several shapes on one sheet).
- `hardware/viewer/`: page with every version of the case in 3D (apart, cut, two side by side, changing a battery); its README says how to rebuild and test.
  `build.py` runs the scripts of `hardware/case/` as they were in the revision of each version; `data/` is generated, not in git.
- `.local/` (not in git): datasheet PDFs in `datasheets/`, the video and all its frames in
  `teardown/`. PDFs stay out because their redistribution terms vary; the extracts say
  where to fetch them.
- `pyproject.toml`: Python environment (`uv sync --group research`). The `research` group
  has yt-dlp, which needs `--js-runtimes node` here.
