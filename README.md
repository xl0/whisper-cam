# whisper-cam

An open-hardware, handheld acoustic camera: a microphone array and a video camera, with the
direction of each sound drawn over the picture. Meant for finding gas and air leaks,
electrical discharge and noisy machinery, from about 2 to 100 kHz.

**State: design. No hardware has been built yet; the microphone array, a small 32-microphone board and the carrier board are drawn and routed. The FPGA design and the
host software run in simulation; nothing has been tested on a real microphone.**

The reference is a commercial instrument, the CRYSOUND CRY8124: 208 microphones on a disc about
13 cm across. This project is independent and not affiliated with CRYSOUND.

| | |
|---|---|
| ![The camera from the front: microphone disc with the camera in its middle, grip and trigger](docs/img/render-front.jpg) | ![From the back: screen, keys round it, knobs, stick](docs/img/render-back.jpg) |

![The camera taken apart: screen, keys, carrier board, aluminium frame, batteries, microphone array, front plate](docs/img/render-apart.jpg)

*Computer pictures of the first shape. The two boards in it are the real designs:*

| Small board, 32 microphones round a camera hole: runs alone at a PC or phone | Its copper |
|---|---|
| ![](docs/img/render-tile.jpg) | ![](docs/img/tile-copper.png) |

| Microphone array, 208 microphones | Its copper: every data line in its own colour | Carrier board with the computer module |
|---|---|---|
| ![](docs/img/render-array.jpg) | ![](docs/img/array-copper.png) | ![](docs/img/render-carrier.jpg) |

![The app on a PC: two leaks marked on a pipe drawing, the device's keys round the screen](app/screen.png)

*The camera's app on a PC. The microphones, the two leaks and the pipes are simulated; finding and
marking the leaks is the real software.*

## Documents

| Document | Contents |
|---|---|
| [`docs/design.md`](docs/design.md) | **Start here**: target spec, block diagram, boards, risks |
| [`PLAN.md`](PLAN.md) | Intent, decisions, to-do list |
| [`host/`](host/README.md) | The camera's software: runs today on a simulated array, with a viewer |
| [`gateware/`](gateware/README.md) | The FPGA design that captures the microphones, tested in simulation ([fit report](docs/fpga-fit.md)) |
| [`firmware/power/`](firmware/power/README.md) | Power button, battery, safe shutdown: the small controller's firmware, tested against a simulated circuit |
| [`docs/CRY8124.md`](docs/CRY8124.md) | Published specifications of the reference, its siblings and its competitors |
| [`docs/teardown/`](docs/teardown/README.md) | What is inside it, from [The Signal Path's teardown](https://youtu.be/kRz14Y0_JNc) |
| [`docs/fcc/`](docs/fcc/README.md) | What its FCC filings show, and those of its 64-microphone sibling |
| [`docs/prior-art.md`](docs/prior-art.md) | Open builds, algorithms, patents to read |
| [`docs/soniccam-review.md`](docs/soniccam-review.md) | A technical review of SonicCam-64, an open 64-microphone camera |
| [`docs/architecture-options.md`](docs/architecture-options.md) | Data rates, compute, FPGA and host options, cost, first experiment |
| [`docs/array.md`](docs/array.md) | Simulated: how many microphones, where, what they can tell apart, and the compute |
| [`docs/device.md`](docs/device.md) | Screen, camera, battery, case and front, with cost and power of one unit |
| [`docs/power.md`](docs/power.md) | Rails, protection, start-up and shutdown, with component values. Reviewed on paper, never built |
| [`docs/array-board.md`](docs/array-board.md) | What to draw: microphones, FPGA and Ethernet, with a placement that fits. Reviewed on paper, never built |
| [`docs/carrier-board.md`](docs/carrier-board.md) | What to draw: power, control, connectors. Reviewed on paper, never built |
| [`docs/controls-board.md`](docs/controls-board.md) | Keys round the screen, knobs, trigger and stick: a proposal |
| [`docs/app.md`](docs/app.md) | The camera's app: controls in the style of a cockpit, toolkit, start-up |
| [`app/`](app/README.md) | The app itself: runs today on a PC with a simulated camera, the device's keys drawn round the screen, and a page for phones |
| [`hardware/tile/`](hardware/tile) | The 32-microphone test board, a KiCad 11 project: drawn, routed and reviewed, not ordered yet ([how to](hardware/tile/ORDER.md)) |
| [`docs/test-plan.md`](docs/test-plan.md) | How to test and calibrate, and [what the first test board needs](docs/tile-requirements.md) |
| [`docs/first-order.md`](docs/first-order.md) | What to buy to settle the open questions before the main boards, and what to try first |
| [`docs/host-options.md`](docs/host-options.md) | Which processor board, judged by mainline Linux support |
| [`docs/microphones.md`](docs/microphones.md) | Choosing an ultrasonic MEMS microphone |
| [`docs/datasheets/`](docs/datasheets) | An extract per part: limits, what the design relies on, what is easy to get wrong |

Datasheet PDFs are not included. Pictures from the teardown video and from the filings belong to
their owners and are not covered by our licences. The documents link to the sources. Much of the text was researched and
written by AI agents: check a figure against its source before relying on it.

## Licence

- Hardware, gateware and documents: [CERN-OHL-S-2.0](LICENSE). Changes you distribute must stay open.
- Software, including `firmware/` and the scripts in `agent-loop/`: [MIT](LICENSE-MIT).
