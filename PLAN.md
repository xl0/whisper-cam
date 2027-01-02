# Plan

An open-hardware, handheld acoustic camera: a microphone array and a video camera, with
the sound's direction drawn over the picture. The reference is the CRYSOUND CRY8124.

## Intent

- Mirror the CRY8124's capabilities, but give way where a part is hard to get or costly.
- Others must be able to build it: orderable parts, boards JLCPCB can make and assemble.
- Handheld from the first version: screen, battery and beamforming on the device.
- Learn from the teardown (The Signal Path, TSP #350) before choosing an architecture.

## Decided

- Hardware and gateware under CERN-OHL-S-2.0, software under MIT.
- A live map of about 10 kHz at a time is enough; wider if a good method exists.
- One array board for all versions, 208 positions; 128 microphones fitted on the first full build.
- A mainline kernel matters. If the host needs a vendor's patches, we carry them to a new kernel.
  The camera may be USB.
- The RK3588 is settled for the carrier without waiting for a borrowed board: with Arm's closed driver on Rockchip's kernel the
  load should fit; an open driver that is fast enough is preferred, and may become a work of its own.
- Ethernet from the array keeps the computer replaceable, so nothing waits for it.
- Battery inside the body, not a tool pack: at the grip's foot that one made the camera almost stand, and fall.
  Two camcorder batteries NP-F550, which ordinary shops sell nearly everywhere.
- Case (decided 2026-12-31): **three layers**, about 232 x 151 x 43 mm: front piece (plastic, holds the microphone board), core (aluminium, one pocket
  from behind), back piece (plastic, controls). Camera head (Pi Camera 3 Wide or the like) on the core's front, cable through a slot to the carrier's
  back. Two NP-F550 lie at the bottom behind the core, doors at the sides, USB-C and tripod thread between. No handles, a hand strap on each side.
  Owner, 2027-01-01: the front is **one surface**, the microphone field must not stick forward. Six shapes, 244 x 160 x 43 mm, 1.5 to 1.8 kg
  (`hardware/case/sandwich.py`). Then: **facet and rugged combined, more towards rugged**, a tool for the field, no smooth look.
  Four such shapes (bevel, armour, exo, shield), 256 x 172 x 50 mm over the guards, 1.7 to 2.0 kg; the owner chooses.
- USB number: pid.codes' test number until a small board works; before boards are given away the owner asks pid.codes for one (free).
- Heat: chip - 1 mm pad - raised spot on the front half's floor (between array and carrier) - body. No fan, no vents; nothing more is spent on it.
- The computer is a module in a socket on our carrier board: first a bought Radxa CM5 (RK3588S2), then one of
  our own round a bare RK3588. What decides is availability at reasonable cost, not the work. Dragon Q6A for development and as fallback.
- The project is also a trial of how far hardware design by AI agents gets. The tools it lacks are built by another agent;
  **ours is the camera**. A tool with a fault: report it with a way to test it there, go on with what there is, try the mended
  one when it is ready; wait for a mend only in rare cases. One collected list a session, of what is true for the tools in general. Its figures are checked before
  they count. The owner hears results and decisions, not what agents tell each other.
- Worked by physical controls in the first place, as in an aircraft: soft keys round the screen with
  their labels beside them on the display, knobs, trigger and thumb control on the grip. Touch is an
  extra.
- Touch app and screen: Qt 6 with QML, beside a service that owns the engine.
- The device runs plain Linux with one full-screen touch app, not Android. Reversible: the engine
  (capture and beamforming) is a library with a small interface and does not know about the
  screen, so a move to Android would replace only the app around it.
- Phones get a web page served by the camera, not an app of their own, over the camera's own Wi-Fi
  only: no joining of other networks.
- The key layout of the bezel is good enough to go on with, not final: no work that would fix it.
- Tools live in self-contained environments inside the repository (`.local/`, `.venv/`).
- Parts lists and costs: international prices (LCSC, Mouser, makers' shops), without import tax and shipping.
- Nothing is ordered until the design is complete.
- Boards are drawn with the agent framework in KiCad 11 (development version), **live in the owner's open KiCad**, so that
  every change can be watched; not on copies, not by writing files. Where that hurts, the framework gets mended.
- Schematics: **no global labels**. Supplies are power symbols and the only global nets; every other net is local to its
  sheet and leaves it by a hierarchical label and a sheet pin, wired on the sheet above. What a signal passes through is
  wired in the order it passes it, the wire carrying the net's name; labels alone only where a wire would cross a block.
  Connectors sit with the function they serve.
- Every part on a board has a 3D model that is really there: KiCad's, or made by us from the datasheet
  when it has none or its licence is unclear.

## TODO

- [ ] **Waits for the owner** (2026-12-31): review of REQUIREMENTS (its section 14), ARCHITECTURE, simulations; the order of the small board (later); style of the case
- [ ] Then: acoustics notebooks (`docs/acoustics/`), one at a time, the owner steers; Jupyter is installed (`uv run --group docs`)

- [x] Documents for people: `docs/REQUIREMENTS.md`, `docs/ARCHITECTURE.md`, `docs/boards/`, `docs/TEST_PLAN.md`; old notes in `docs/research/`
- [ ] The owner's answers to `docs/REQUIREMENTS.md` 14, "Open questions"
- [ ] Eight notebooks on the acoustics: `docs/acoustics/README.md`; they replace `docs/research/array-simulation.md`
- [x] Target spec, block diagram, boards, risks and order of work: `docs/REQUIREMENTS.md`, `docs/ARCHITECTURE.md`
- [x] Echoes: simulated; reflections of noise are placed right and marked. Tones near a wall can still
      give ghosts 10-16 dB down
- [x] Loud sources outside the view: found, listed as such, marked at the edge of the picture
- [ ] First order, one round, when the design is complete: `docs/research/first-order.md`, about $1,460, of
      which $125 could be left out. The tile must be drawn first. Was not to be had on 2026-12-24: the
      Dragon Q6A 8 GB. The array board is ordered only after the tile is measured
- [x] Power design to schematic level: rails, protection, start-up, cell guard: `docs/boards/power.md`
- [x] `docs/boards/power.md` reviewed three times by a separate reader; the schematic can be drawn from it
- [x] Firmware of the power microcontroller and its link to the app: `firmware/power/`. Behaviour
      tested in a model of the circuit; the register layer has never run
- [ ] With the first carrier board: that register layer, sleep current, pull-ups on the rail signals
- [x] Converter stability with 100 and 330 uF: computed, feed-forward and three more ceramics added
- [ ] First carrier board, before the Q6A is plugged in: load steps, eFuse delay, converter noise
- [x] Beamformer as Vulkan compute, fed by a simulated array over UDP: `host/`. First version
- [x] Focus: automatic, 0.33 to 3 m and beyond in five steps, one per map, best per direction
- [x] No sources listed in silence; levels of weak sources beside strong ones within about 1 dB
- [ ] Limits to look at with real recordings: a source 25 dB below its neighbour is not listed at
      4.5 degrees; 10-20 ms of CPU per map on a laptop, more on ARM
- [x] One table from position to line, clock buffer and FPGA ball: `docs/array-208.csv` and
      `docs/array-208-wiring.csv`, made by `gateware/scripts/wiring.py`, used by gateware and host.
      The layout may exchange lines: change the script's assignments, then run its test
- [x] Test and calibration plan, and what the 32-microphone tile must carry:
      `docs/TEST_PLAN.md`, `docs/boards/small-board.md`
- [x] Screen, camera, battery, enclosure, front: `docs/research/device.md`
- [x] Power for the 18 V tool battery: `docs/research/device.md` 2. The camera assumes that the pack protects
      nothing
- [x] New power design for two NP-F550 and USB-C 9 V: `docs/boards/power.md`; simulated and reviewed
- [x] `docs/boards/carrier.md`: with the module's socket; reviewed on paper
- [ ] Draw the carrier (`hardware/carrier/`): schematic drawn, checked by script and by a second reader; placed, routed but for one line; then its two small boards (USB-C port, battery contacts)
- [x] `firmware/power/` to the new design, with the service's side of `--mcu`; nothing limits the
      host's load to its `pmax` yet
- [ ] Computer on the carrier (`docs/research/host-options.md` 6a). before drawing: our processing timed on an RK3588
      with the open driver and, as fallback, Arm's closed one on Rockchip's kernel (nobody has the board yet), and `J1` of the Radxa CM5 or a USB hub decided
- [x] One flat cable (FFC) from array to carrier in place of jack and ribbon, `docs/boards/array-link.md`: array routed, carrier placed
- [x] Array: connector's mouth away from the microphones, slow signals out of inner layer 2
- [x] Array: second reader for the changed tab: nothing to mend
- [x] Array: what looking at the copper found is mended (PHY capacitors at their pins, ground vias, supply vias doubled).
      Left, harmless: seven supply changes of layer on one via, three ground rings (MK94, MK131, MK147) and white patches
      on the front without a via of their own
- [x] Carrier: routed, rule check clean. Known and accepted: VBUS 97 mV, 2V2 39 mV (limits 100, 40), SD lines unmatched (SDR50 at most),
      U202 and U204 with few vias, battery sense lines long
- [x] Carrier: looked over tile by tile and reviewed by two readers, finds mended. Before ordering: R262 (C2681604) has no stock on 2026-12-31, choose a like one; numbers once more on the last state, order list,
      beep test of `XJ1` on a real module; case model anew with `boards.py`
- [ ] Our own computer module round a bare RK3588, for the carrier's socket. Order of routing, learned on the carrier: fan-out of all
      fine-pitch pins first (`kc fanout`), then fast pairs, supplies, slow lines, ground vias last. Try the 1088-ball chip on a copy
- [x] Published specs of the CRY8124 and its peers: `docs/research/CRY8124.md`
- [x] Teardown report from the video: `docs/research/teardown/`
- [x] Prior art, algorithms, patents to read, name check: `docs/research/prior-art.md`
- [x] FCC exhibits of the CRY8120 series and the CRY8024: `docs/research/fcc/`
- [x] Microphone survey: `docs/research/microphones.md`. First choice SPH0655LM4H-1 (PDM)
- [ ] **Decided 2026-12-30: the FPGA stays on each microphone board**, and each runs alone at a PC: USB-C for supply and programming, network jack.
      - [ ] 32-microphone board, first (`docs/boards/small-board.md`): **two USB-C ports**, "Program" (CH347F, supply) and "Data" (USB3320, supply, for PC or
            phone), a power switch between them, no hub; **and the array's flat cable plug**, so that it runs at the carrier too;
            camera hole 20 mm, 32 microphones on an 80 mm circle, two types and two sound holes 2 x 2. Done and reviewed;
            **ready to order, waits for the owner's word**, about $480 for two
      - [x] Array: USB-C, jack and transformer beside the flat cable, reviewed, 145 x 184.5 mm; gateware knows it. Order it only after the small board has run
      - [x] Gateware: a top for the small board, pins checked against both boards' files, timing holds, host knows the 32 positions
      - [x] Sound data over USB, in simulation: LUNA's device, network chip off while USB streams, `wcam live --usb`
      - [ ] The same on the board (`gateware/README.md`, "First steps with USB"); a vendor and product number of our own; later an app for Android
- [x] Host: the camera's own noise left out by frequency, learned while the camera is swung; lenses (pinhole, fisheye), normal and wide view
- [ ] The same in the operator interface `app/`; press its keys in the viewer by hand once (only tried without a display)
- [ ] **Microphone board: the places fill the square board, not a disc** (`agent-loop/array/outline.py`; the owner's question). 208 microphones, beam at 40 kHz,
      worst ghost the same -18 dB: disc of 132 mm 3.9 degrees; 142 mm square 3.3; square with the corners kept for electronics, microphones 10 mm off
      them, 3.4. Not looked at: the 25 mm a converter wants, screw places, pairs and clock groups (`subsets.py`), fingers nearer to the outer microphones
- [ ] Microphone board as a rectangle: trial placement holds at **150 x 150 mm, corners cut by 6 mm**, all parts on it (`.local/trial/array`, not routed).
      Redraw after the small board has run (hole and microphone type may change too). First prove the FPGA's corner (lines a quarter denser than today)
      and the lane for the network pairs at the lower edge. To mend: regulator U26 7.6 mm from a port; the jack stands in the flat cable's zone.
      **Camera's build without T1** (4.4 mm high, in the way of the battery wells): 100 nF in series in each of the eight lines in its place keep up "no direct
      current into the chip"; the carrier's T1001 remains the one transformer. Check with the PHY's data sheet and try it between two boards. T1 only with
      the jack. Nothing higher than 2.2 mm behind the board then.
      The FPGA lies before a battery well, where the core is cut out: no heat pad there. 1 W into the board's copper: calculate (limit 100 °C, grade I),
      or put it in an upper corner, before the core.
      The screw at (-50.6, -44), seen from the front, would pierce the flat cable: to x -39 or less, or leave it out.
      Carrier: `J8` from x = -42 to about -55 (seen from the front, from the camera's axis), to line up.
- [x] Case, thin layout in all four rugged shapes: 36.5 mm deep, 43 over the guards; camera behind the core, its front flat and milled from behind alone;
      batteries in wells; shield's front one folded sheet of 1.0 mm (`docs/simulations/sound_port`: resonance 28 instead of 29 kHz, 5 dB at most elsewhere up
      to 60 kHz). The side facets got flat (11 degrees); 2.5 mm more depth changes little to the eye.
- [ ] 3D page, with the next iteration: a button that ghosts front piece and back piece together (the owner's wish); "Compare two" keeps the view from behind
      when the core is shown
- **Heavy computing does not run on the laptop** (the owner, twice): renders, strength, searches, long tests go to the big machine; its name and folder are in
  `.local/compute.md`. This goes into the brief of every helper.
- [x] Case, frame: the core's floor goes round the battery openings, lower corners solid, doors hook into the metal; shield's sheet carries, 18 screws into a frame
      of aluminium. 37.7 mm deep, shield 38.2
- **The case rests** (the owner, 2027-01-02) with `shield` as built: 257 x 172 x 45 mm over the guards, 2.08 kg (1.85 to 1.92 if the screen weighs what its parts
  say). Who takes it up again must know: the doors carry in a fall on a lower corner (259 of 250 MPa, just at the limit), only without play and with rubber
  that gives way by 6 mm; latch and wedge are a principle; antennas, contacts into the wells and the back piece's screws are missing. Bevel, armour
  and exo share the core and are not proven for a fall
- [ ] Screen (`docs/research/screen-options.md`): the 406 g counted for the present one are the shop's figure and probably too high (180 to 245 g by its parts):
      **weigh one first**, all weights of the camera hang on it. Radxa Display 8 HD by DSI, straight from the module: about 1.5 W less, 300 instead of 400 nit,
      glass 199 x 127. **In the plan, not to be drawn yet** (the owner): a DSI plug and a backlight driver, dimmed by
      current and above 100 kHz, beside HDMI on the carrier, before it is ordered. HDMI stays for tests at a PC.
- [ ] **Case, first thing when it is taken up again: close the floor behind the batteries** with 2.5 mm of aluminium in place of the wells' front walls. No
      depth, some 30 g; a fall on a lower corner 149 MPa instead of 259 (250 is the limit), metal behind all screws of the microphone board and the FPGA
      (`docs/simulations/core_strength/README.md`). Studs pressed in from the front, no holes through; the well seals on the metal all round
- [ ] Case, weight: core 594 g, bevel 1.96 kg, shield 2.08, exo 2.22. **2 kg is too much for the owner.** To explore: the core skeletonised or ribbed (holes
      where nothing is fixed and no heat flows, thinner floor there), frame behind the sheet thinner; then back piece, guards, a lighter screen. Each try goes
      through `core_strength` (bow under 0.2 mm) and `case_heat_3d` (each watt 0.9 K)
- [ ] Case, hand strap: posts 93 mm apart; try with a glove
- [ ] Microphone board, when redrawn: four of its twelve screws have no core behind them any more
- **The 3D page keeps every iteration** (the owner's wish): each state that was shown stays as a version of its own, also if only the inside changed; new ones are
  added in front, `#shield` and the like open the newest, older ones keep an address of their own (`hardware/viewer/README.md`). The page is public.
- [ ] Weight: 1.89 kg (bevel) to 2.15 (exo), shield 1.95. Save in the back piece, guards and screen, not in the core (515 g, `docs/simulations/core_strength`).
      More rubber at the upper corners: a fall from 1 m brings the core just to yielding.
      The versions before counted the steel tripod block at 51 g, as if of aluminium: they would weigh some 100 g more than they say.
- [ ] Case, next: the battery door carries a fall alone: hook it into the well's rim, ribs, a screw from the guard through the well into the core; contacts
      through the well's end wall; antennas behind the plastic back; hear a sample of the front sheet on the small board
- [x] Heat, checked in 3D on the real shape (`docs/simulations/case_heat_3d`): batteries 14 K above the air at 5 W, 19 at 12 W, so air up to 46 °C. Each watt
      anywhere gives them 0.9 K; wells, air gaps, cut-outs and doors make less than 1 K, so choose those for strength
- [ ] Heat, later, before the core is milled: simulation of the air's flow inside and outside (OpenFOAM, `chtMultiRegionFoam`, on the big machine; a download
      of 1 to 2 GB, ask the owner first). Worth it only when the heat of screen and computer has been measured
- [ ] **The great unknown is what the computer takes** (5 W typical and 12 at most are guesses): only measuring settles it. First thing on a real module: our
      software at 25 maps a second, 128 and 208 microphones, full band; watts at its supply. Run time, heat (0.9 K a watt) and weight of batteries follow.
      Until then: the best within the given limits, no more fine work on heat
- [ ] Heat, measured: first core with heating resistors (5 and 12 W at the chip's place), thermometers at the batteries' places, one hour
- **All metal on the outside is anodised**, also shield's front and the core's edge: more than half of the heat leaves by radiation, and bare bright aluminium
  gives off half as much altogether (5 instead of 10 W/m2K). The colour hardly matters.
  Decided by the owner for wear and looks too. It insulates: mask the places where boards, sheet and core join electrically (ground, shield), and threads
- [ ] Batteries' heat (`docs/simulations/case_heat`): a temperature sensor at each battery on its contact board (not drawn yet); the program dims the
      screen and slows the computer from some 50 °C and stops at the cells' limit. Wells of plastic, closed, 0.3 mm of play to the metal
- [ ] Case: the owner chooses a style. Then: room for a 4 mm cutter behind the strap posts (2 to 3.3 mm now), door latch, places of the antennas, heat
      (batteries against the core: 60 °C at most), two battery contact boards, a real NP-F550 measured, a sample of the plate with its blind holes heard
- Idea, prepared for by USB data on the small board: a microphone board in front of a smartphone, its camera through the hole, its screen and GPU for the
  rest (holder and calibration per phone; hole 18-20 mm)
- [ ] Test board with 32 microphones (proposed): spread of the resonance between units, anything above
      80 kHz, and the hole through the board: 0.6 and 0.8 mm holes, 1.0 and 1.6 mm boards, with and
      without a front plate. The model says board and plate can move the resonance from 36 to 20 kHz
      - [x] Schematic, `hardware/tile/`; to be looked over
      - [x] Board routed: clocks 50 ohm (median 50.4) on an assumed stack, supply drop under 1 mV
      - [x] First review, its findings mended
      - [x] Four reviews, their findings mended
      - [ ] To order: `hardware/tile/ORDER.md`. The printed jig with a frame flush round the disc
- [x] Array simulator and geometry study: `agent-loop/array/`, `docs/research/array-simulation.md`
- [x] Capture and compute options: `docs/research/architecture-options.md`. Proposed: one ECP5-25F on the
      array board, gigabit Ethernet, beamforming on the host's GPU
- [x] One array board with 208 positions, 132 mm across: `docs/array-208.csv`, which also says which
      positions to fit for 64, 96 and 128. First build: 128
- [x] Wider band: 2-100 kHz live should take 40-60 % of the QCS6490's GPU, if it is as efficient as
      the laptop GPU measured
- [x] Survey hosts for mainline support: `docs/research/host-options.md`. Proposed: Qualcomm QCS6490 (Radxa
      Dragon Q6A), RK3588 as runner-up. Both run on mainline; the RK3588's open GPU driver is slow
- [ ] When a Dragon Q6A is at hand, measure: a real matrix product on the open driver, power over 30 minutes,
      screen, USB camera and Ethernet at once
- [x] Capture gateware, simulated: 208 channels take 23 % of the ECP5-25F's logic and half its memory
      and multipliers. Also builds for a Colorlight i5 with the 32-microphone tile: `gateware/`,
      `gateware/FIT.md`
- [x] Datasheets of the parts identified there: `docs/datasheets/`. Charger: BQ25798
- [x] App: toolkit, structure, start-up: `docs/research/app.md`
- [x] Controls and key board: `docs/boards/controls.md`
- [ ] Measure the ultrasound of the key board's switches before choosing them
- [x] App: `app/`: controls, service, screen in Qt 6, report pictures and clips with the map drawn in,
      sound, the owner's note phrases, why no sound comes. On a PC only, with software rendering
- [ ] App's screen on the Q6A: GPU load beside the beamforming, touch, the key board, start-up time,
      time to export a 5 minute clip, a real USB stick
- [ ] Before giving out a device image: Qt's video part loads FFmpeg, which Debian builds as GPL
- [x] Phone page: view, capture, download, over a Wi-Fi switched on at SETUP, which shows QR codes to
      join and to open it: `app/web/`. In a headless Chrome only
- [ ] Phone page on real phones (iPhone and Android) over real Wi-Fi; the hotspot script; on the device,
      `wcam-web` shut in by systemd and a firewall between the hotspot, SSH and the other networks
- [x] Distance of a source, with how well it is known; the app shows `~1.5 m`, `>4 m` or nothing. A
      wall beside the source, or two sources 1-3 degrees apart, can still make it wrong: `host/README.md`
- [ ] A false source every 100 maps or so in a 1 kHz wide band with sound from all around: show a
      source only once it was found in several maps? Then short bursts show later
- [ ] App, later: H.264 export, as phones do not play the present video; scene bands from real leaks
- [ ] Key layout, second round, after more use of `app/qt/try.sh --bezel`. Then the key board's firmware
- [x] Engine, what the app needs: sound of a chosen direction, host time on maps, a ring of the last
      seconds for freeze and pre-trigger, saving without stopping reception. In simulation only
- [x] What to draw for the array board and the carrier: `docs/boards/array.md`, `docs/boards/carrier.md`
- [x] Both read twice by a separate reader against the datasheets, findings worked in: may be drawn.
      A placement of the parts among the microphones fits (`docs/array-208-placement.csv`); traces
      not tried
- [x] Array board: schematic, placement, routing on 4 layers, two reviews by a fresh reader, order files for
      208, 128, 96 and 64 microphones: `hardware/array/`, `ORDER.md`
- [ ] Array board: before ordering, the fab's stack, stock, preview, and what the test board teaches. On the
      first one: is the PHY's receive delay on (straps without resistors), noise of the 1.1 V supply
- [ ] Carrier and controls boards: draw
- [x] Gateware: reads the PHY's link and errors, holds the stream below gigabit. Against a model only
- [ ] With a Colorlight i5 in hand: at which addresses its PHYs answer, blink rates, a 100 Mbit/s link
- [ ] With a Dragon Q6A in hand: `J21`'s mate, is the 40-pin header shrouded, UART6, GPIO57 at boot,
      JTAG over GPIO
- [x] Check the math and conclusions of SonicCam-64: `docs/research/soniccam-review.md`. Lessons for us:
      verify which channel is which with an off-axis source; an adjustable PDM sample point;
      a decimator with a proper FIR; the port through the board shifts the resonance
