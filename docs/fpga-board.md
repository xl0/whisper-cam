# FPGA board: requirements

**A proposal, not decided.** The alternative: FPGA on each microphone board, as the array and `hardware/tile/` are drawn now.

One board for every microphone board: it takes up to 208 PDM microphones over four flat cables and streams to a PC, or, in the camera, to
the carrier. The microphone boards carry microphones, clock buffers and their own 1.8 V regulator, no more. Marks: **[C]** calculated, **[E]** estimated.

Drawn from `hardware/tile/` (which held FPGA and microphones on one board) and the array. **Where nothing is said here, `array-board.md` 3 to 7
and `tile-requirements.md` hold.** Project: `hardware/fpga/`.

## Why so
- One FPGA board for the 32-microphone board, the array of 208 and what comes between; it stands in for a bench board.
- Microphone boards become cheap to change; converters, FPGA and network chip move away from the microphones.
- Four cables of 40 ways: 104 data lines need them. Two would leave hardly a ground wire (104 lines of 1.8 V switching together, return through
  4 to 6 wires: about a volt of bounce [E]); seven are tedious to plug. The same plug and cable as array to carrier (`array-link.md`).

## Blocks

| Block | What |
|---|---|
| FPGA, flash, 24 MHz, LED, network chip | as in `hardware/tile/`, sheets taken over |
| Microphone cables | 4 x 40-way FFC, 0.5 mm (AFC01-S40FCA-00, C262674): 26 data, 2 clocks, 3 x `2V2`, 9 grounds each; all 104 data balls and 8 clock balls of the array, in the 1.8 V banks |
| Network | HR911130C jack, **or** the pairs to the carrier's flat cable: a 0 ohm place per wire for each way, at the fork, so that the way not used leaves no stub. Jack fitted by default |
| Link to the carrier | the 40-way plug of `array-link.md`, same pins, `5V` and `2V2` from the carrier, JTAG through the '125 as on the array; not fitted on a bench board |
| Supply | USB-C, or laboratory terminal, or the carrier's cable; never two against each other |
| USB | CH347F: JTAG and UART, as in `hardware/tile/` |

## Order on a microphone cable
- A ground on both sides of each clock, a ground after every 4 or 5 data lines, the supplies in the middle, the whole order the same read from
  either end (clocks and supplies meet their like): a cable of the wrong type or turned round then harms nothing, and only the data order changes.
- Pin 1 marked; the same order on every microphone board. Data lines not used by a small board: pulled down on the FPGA (its own weak pulls).
- Cable up to 150 mm; clock and data there and back about 2 ns [C], the same for a whole cable: taken up by the FPGA's sample point.
- `2V2` for 52 microphones and their buffers: under 0.12 A [E]; the regulator sits on the microphone board, 205 mV of dropout to keep.

## Form
- In the camera it lies where the array's tab was: about 145 x 55 mm at most, parts on one side, no higher than the array's (network jack and USB-C at
  one short edge, left out in the camera or reached there). Microphone plugs along the upper long edge, mouths outward.
- 4 layers, 1.0 mm, the array's stack; screws M2.5.

## What follows from it
- `hardware/tile/`: 32 microphones, 2 clock buffers, 1.8 V regulator from `2V2`, one microphone plug (16 data lines); no FPGA.
- `hardware/array/`: microphones, buffers, regulators and their routing stay; the tab with FPGA and network chip gives way to four plugs. Later.
- Bench board (`array-link.md` 5): not needed any more.
