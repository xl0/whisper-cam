# whisper-cam

An open-hardware, handheld acoustic camera: a microphone array and a video camera, with the
direction of each sound drawn over the picture. Meant for finding gas and air leaks,
electrical discharge and noisy machinery, from about 2 to 100 kHz.

**State: research. No hardware has been built yet; the first board is drawn. The FPGA design and the host software run in simulation;
nothing has been tested on a real microphone.**

The reference is a commercial instrument, the CRYSOUND CRY8124: 208 microphones on a disc about
13 cm across. This project is independent and not affiliated with CRYSOUND.

![The app on a PC: two leaks marked on a pipe drawing, the device's keys round the screen](app/screen.png)

*The camera's app on a PC. The microphones, the two leaks and the pipes are simulated; finding and
marking the leaks is the real software.*

![The test board in 3D: 32 microphones on a disc of 66 mm, with a tab for the connector](hardware/tile/tile.jpg)

*The first board, not ordered yet: 32 microphones to test what they really hear through a hole in the
board. The array of 208 will be twice as wide, 132 mm.*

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
