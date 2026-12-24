# Plan

An open-hardware, handheld acoustic camera: a microphone array and a video camera, with
the sound's direction drawn over the picture. The reference is the CRYSOUND CRY8124.

## Intent

- Mirror the CRY8124's capabilities, but give way where a part is hard to get or costly.
- Others must be able to build it: orderable parts, boards JLCPCB can make and assemble.
- Handheld from the first version: screen, battery and beamforming on the device.
- Learn from the teardown (The Signal Path, TSP #350) before choosing an architecture.

## TODO

- [x] Published specs of the CRY8124 and its peers: `docs/CRY8124.md`
- [x] Teardown report from the video: `docs/teardown/`
- [x] Prior art, algorithms, patents to read, name check: `docs/prior-art.md`
- [x] FCC exhibits of the CRY8120 series and the CRY8024: `docs/fcc/`
- [x] Microphone survey: `docs/microphones.md`. First choice SPH0655LM4H-1 (PDM)
- [ ] Test board with 16-32 microphones (proposed): measure the unit-to-unit spread of the 36 kHz
      resonance, response through the PCB port, and anything above 80 kHz, before buying 200
- [ ] Array simulator and geometry study: `agent-loop/array/`, `docs/array.md`
- [x] Capture and compute options: `docs/architecture-options.md`. Proposed: one ECP5-25F on the
      array board, gigabit Ethernet, beamforming on an RK3588 module's GPU
- [ ] Decide: a 64-microphone handheld first (advised), then 208 on the same carrier and host?
- [ ] Check by synthesis that decimating 208 channels fits the ECP5-25F (estimated: half the chip)
- [x] Datasheets of the parts identified there: `docs/datasheets/`. Charger: BQ25798
- [ ] Our target spec, with a reason for each number
- [ ] Architecture: microphones and array geometry, capture (FPGA), compute, camera, power
- [ ] Check the math and conclusions of SonicCam-64: `docs/soniccam-review.md`. We learn from it
      but do not copy its hardware
- [ ] Choose a licence
