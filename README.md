# whisper-cam

An open-hardware, hand-held acoustic camera. A disc of microphones listens to ultrasound, a video camera looks through its middle, and the
screen shows where each sound comes from. It is meant for finding leaks of gas and air, electrical discharge and noisy machinery, from 2 to
100 kHz.

**State: design. No hardware has been built, and nothing has been measured.** The microphone array, a small board with 32 microphones and
the carrier board are drawn and routed. The FPGA design and the software run in simulation, on a PC.

| | |
|---|---|
| ![The camera from the front: a disc of microphones with the video camera in its middle, grip and trigger](docs/img/render-front.jpg) | ![From the back: screen, keys round it, knobs, stick](docs/img/render-back.jpg) |

![The camera taken apart: screen, keys, carrier board, aluminium frame, batteries, microphone array, front plate](docs/img/render-apart.jpg)

*Computer pictures of the first shape of the case, with one grip. It is being replaced by a flat milled body with a grip on each side. The
boards are the real designs:*

| Small board: 32 microphones round a hole for a camera; runs alone at a PC | Its copper |
|---|---|
| ![The small board, a disc of microphones and a tab with electronics and plugs](docs/img/render-tile.jpg) | ![Its copper, seen through the board](docs/img/tile-copper.png) |

| Array: 208 microphones (before network jack and USB-C were added) | Its copper: every data line in its own colour | Carrier with the computer module |
|---|---|---|
| ![The array board](docs/img/render-array.jpg) | ![Copper of the array board](docs/img/array-copper.png) | ![The carrier board](docs/img/render-carrier.jpg) |

![The app on a PC: two leaks marked on a drawing of pipes, the camera's keys round the screen](app/screen.png)

*The camera's app on a PC. Microphones, leaks and pipes are simulated; finding and marking the leaks is the real software.*

![Sound and light come in on the left; array, carrier, screen, keys, batteries and what joins them](docs/figures/overview.svg)

*The parts and what joins them. Power, signals and the way through the case are drawn in [ARCHITECTURE.md](docs/ARCHITECTURE.md); each board
has such figures at the head of its page.*

## Where to find what

| I want to know | Read |
|---|---|
| **how it works and why it is built so** | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): start here |
| what it must do, what is decided and what is open | [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) |
| what a board does, with pins and values | [small board](docs/boards/small-board.md), [array](docs/boards/array.md), [carrier](docs/boards/carrier.md), [flat cable](docs/boards/array-link.md), [power](docs/boards/power.md), [keys and what they do](docs/boards/controls.md) |
| how to order and switch on a board | [small board](hardware/tile/ORDER.md), [array](hardware/array/ORDER.md) |
| how it will be tested and calibrated | [docs/TEST_PLAN.md](docs/TEST_PLAN.md) |
| how beamforming works, step by step | [docs/acoustics/](docs/acoustics/README.md): planned |
| which circuits were simulated | [docs/simulations/](docs/simulations/README.md) |
| which part does what, and its limits | [docs/datasheets/](docs/datasheets/README.md) |
| what was compared before deciding, and what is known of the commercial camera | [docs/research/](docs/research/README.md): dated records |
| the software: build it, try it on a PC | [host/](host/README.md) (engine and viewer), [app/](app/README.md) (screen, service, phone page) |
| the FPGA design, its packets and pins | [gateware/](gateware/README.md), [does it fit](gateware/FIT.md) |
| the firmware of the power controller | [firmware/power/](firmware/power/README.md) |
| the boards and the case themselves | [hardware/](hardware/): KiCad 11 and FreeCAD |
| the tools that check the work | [agent-loop/](agent-loop/README.md) |
| what is done and what is next | [PLAN.md](PLAN.md) |

It is measured against a commercial instrument, the CRYSOUND CRY8124. This project is independent and not affiliated with CRYSOUND.

Much of the text was researched and written by AI agents: check a figure against its source before relying on it. Data sheets are not
included; the documents link to them.

## Licence

- Hardware, gateware and documents: [CERN-OHL-S-2.0](LICENSE). Changes that you distribute must stay open.
- Software, including `firmware/`, the scripts in `agent-loop/` and the drawing tools in `docs/figures/src/`: [MIT](LICENSE-MIT).
- Pictures from the teardown video and from public filings (in `docs/research/`) belong to their owners and are not covered.
