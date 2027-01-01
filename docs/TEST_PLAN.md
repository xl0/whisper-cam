# Test plan: from the first board to the finished camera

How do we find out whether the design holds? This plan says in which order the hardware is switched on, what is measured, with what, and
which result would confirm or refute an assumption. Nothing here has been done yet. What the camera must reach is in
[REQUIREMENTS.md](REQUIREMENTS.md); what is assumed and why is in [ARCHITECTURE.md](ARCHITECTURE.md) 12.

Marks: **[S]** from a source, **[C]** calculated, **[E]** estimated.

1. [Order of work](#1-order-of-work)
2. [What is needed](#2-what-is-needed)
3. [The room](#3-the-room)
4. [Which channel is which](#4-which-channel-is-which)
5. [Questions the small board answers](#5-questions-the-small-board-answers)
6. [Does the camera hear itself](#6-does-the-camera-hear-itself)
7. [Array calibration](#7-array-calibration)
8. [Carrier, computer, app](#8-carrier-computer-app)
9. [System tests](#9-system-tests)

Three things make the tests cheap:

- **Most questions need no calibrated microphone.** Types of microphone and sound holes are compared on one board, which hears one source in
  one room; what all groups share drops out of their differences (section 5). This takes about USD 130 of equipment [E].
- **To point at a source, the microphones need only match each other.** A response that all share does not move a source. It only leaves
  levels in dB SPL unknown. Those need a reference microphone, about USD 1,500 to 1,900 with its supply and converter [E].
- **The finished array can calibrate itself** with a hissing needle at a dozen places.

## 1. Order of work

| Step | What | Where it is written |
|---|---|---|
| 1 | Small board: first power, FPGA, light, clocks, data | [ORDER.md of the small board](../hardware/tile/ORDER.md), "First power" |
| 2 | Its gateware: network, then the instant of reading, then which channel is which | sections 4 and 5; [gateware/README.md](../gateware/README.md) |
| 3 | The questions of section 5, bare first, then with plates and mesh | section 5 |
| 4 | Screen, chargers, network, keys beside the small board, each switched on and off | section 6 |
| 5 | Beside it, without microphones: our software on a computer with an RK3588 | section 8 |
| 6 | Array: first power in the build for the PC, then steps 2 and 4 again | [ORDER.md of the array](../hardware/array/ORDER.md) |
| 7 | Carrier: supplies without module, then the module, then array and screen | [boards/power.md](boards/power.md) 6; section 8 |
| 8 | Calibration of the finished array; system tests | sections 7 and 9 |

**The array is not ordered before step 3 is done.**

## 2. What is needed

Not counted: a computer, a multimeter, the boards. An oscilloscope of 100 MHz is needed only to look at the timing of the bits; the search
for the right instant in the gateware works without.

| Item | Used for | Minimal | Better | Mark |
|---|---|---|---|---|
| Air jet: blunt needle 0.2-0.5 mm, regulator, gauge, small tank or compressor | broadband source to beyond 100 kHz; self-calibration | $40 | $40 | E |
| 2 x Murata MA40S4S, 40 kHz | strong tone, channel identity | $12 | $12 | [S][ma] $6.12 each |
| Spark: piezo igniter or coil across a 2-4 mm gap | impulse, proof of response at 100 kHz | $5 | $5 | E |
| Box 600 x 400 x 400 mm, 40 mm melamine foam | echoes, quiet for noise | $50 | $50 | E |
| Thermometer, +-0.5 K | speed of sound | $10 | $10 | E |
| Printed jig, front plates, gaskets | geometry, plate tests | $15 | $15 | E |
| Used PCB 378C01 (1/4 in capsule + preamp) | reference | - | $750-999 | [S][e1] [S][e2], search summaries |
| Constant-current (ICP) supply for it, home built | reference | - | $20 | E |
| E1DA Cosmos ADC, 384 kS/s, or a USB scope | digitises the reference | - | $320 | [S][cos] EUR 299, marked discontinued |
| SensComp 604142 electrostatic transducer | clean tones and sweeps 20-100 kHz | - | $366 | [S][sc] $36.62, **10 pieces minimum** |
| 150 V bias and drive amplifier for it | | - | $60 | E |
| Laser-drilled orifices 5, 10, 25 um, fittings | leak limit (system tests) | - | $150-350 | E, no price found |
| **Total** | | **about $130** | **about $1800-2200** | |

**Reference microphones looked at**

| Microphone | Band | Price | Verdict |
|---|---|---|---|
| PCB 378C01, used | 80 kHz +-2 dB ([S][pcbc] for its capsule 377C01) | $750-999; new $1605 [S][pcb] | **take**: prepolarised, cheap supply |
| GRAS 46BE, new | 80-100 kHz | $2152, sold out [S][gras] | too dear |
| B&K 4939/4135, used | 100 kHz | about $300-1700 [S][bk] | needs a 200 V polarisation supply |
| Earthworks M50 | 50 kHz | $1299 [S][m50] | stops too low |
| Spark N-wave against theory | 10 kHz-1 MHz | $5 | a published method, [with optics][spark]; not for us yet |

Without a reference the common response of the whole chain stays unknown, ±10 dB at worst [E]: no noise in dB SPL, and the resonance only to
about ±1 kHz. Taking the data sheet's typical curve as reference gives ±3 dB [E], but it cannot answer whether the hole changes that curve.

## 3. The room

What has to be kept in mind when one measures ultrasound on a table?

- **No special room.** For phase, put source and board 0.3 to 0.5 m apart into a box lined with foam. An echo 20 dB down is 0.1 rad of error
  for one placement and averages out over several [C].
- **Cutting echoes off** works with a sweep or a short tone: source and board 0.5 m apart and 0.6 m above the table give 2.3 ms free of
  echoes, which resolves 430 Hz [C]. A resonance is 5 kHz wide. With the hissing needle, correlate with the reference and cut that.
- **Everything is near.** At 100 kHz the ring of 75 mm sees flat waves only beyond some 3 m [C]. So calculate with curved waves, and find
  the place of the source by fitting it (3 numbers against 32 phases), not with a ruler: 2 mm sideways at 0.5 m are 34 degrees across 80 mm
  at 100 kHz [C].
- **Air** swallows 0.5, 1.3, 2.6 and 3.3 dB a metre at 20, 40, 80 and 100 kHz (20 °C, 50 % humidity) [C]. This matters for leaks at 10 m,
  not on the bench.
- **Temperature** changes the speed of sound by 0.18 % a degree. Straight ahead it hardly matters; at 45 degrees across the whole array 1
  degree is about 10 degrees of phase at 100 kHz [C]. Write it down, and fit the speed.
- **The board's own edges** bend the sound: about ±1 dB and ±6 degrees, different from place to place [E]. The mean over a
  group of eight, spread round the ring, and over several directions of the source makes it small; a second board of the same kind does not.

## 4. Which channel is which

An open camera that we studied had exchanged the two microphones of every pair and did not notice ([review](research/soniccam-review.md)): a
source straight ahead looks right even then. So this test comes first, on every board, and after every change to pins or wiring.

1. Needle 0.3 m away, placed to 5 mm: **straight ahead**, then **30 degrees towards +x**, then **30 degrees towards +y**.
2. For each channel and placement, take the delay against channel 0 by correlation from 10 to 20 kHz.
3. Subtract the result of straight ahead from the other two. The response of each channel drops out, and only geometry is left.
4. Compare with the geometry, for the order of the table and with the two channels of each line exchanged. **Pass**: every channel within 15
   degrees of phase at 15 kHz of its own place. On the small board an exchanged pair is off by 48 degrees or more in one of the two
   placements [C, from `array-32.csv`].
5. Once for each board type: hold the needle 5 mm over each hole in turn. The loudest channel must be that hole's.

## 5. Questions the small board answers

**Clock edges, on the first small board**: probe `MCLK6` at MK22 and MK23, then `MCLK1` at MK3, for a step in the rising edge between 0.6 and 1.2 V.

**What is compared with what?** Every small board carries two types of microphone and two sound holes, 2 x 2, in four groups of eight spread
round the ring ([small board](boards/small-board.md), "Microphones and positions"). Two boards give 64 microphones, 16 in each group.

| Question | Compare | Free of |
|---|---|---|
| Which hole? | 0.6 against 0.8 mm, **within each type**: two answers that should agree | the type |
| Which microphone? | SPH0655LM4H-1 against SPH0641LU4H-1, **within each hole** | the hole |
| Does the best hole depend on the type? | the difference of the two differences | both |
| How alike are they? | each microphone against the mean of its own group | type and hole |

**How**: one board, one source, one recording of all 32 channels. Divide the spectrum of each channel by that of a source that fits the
phases, for the distance from it; then take the mean of each group, and the differences between groups. Source, room and air drop out, and
**the two boards need not be alike**: compare groups only within a board, then see whether the second board says the same. Repeat with the
source straight ahead and from four sides 30 degrees aside, for the board's edge bends the sound differently at each place.

- *Uncertainty* of a difference between two groups [E]: about ±0.5 dB and ±3 degrees from the board's edge (±1 dB and ±6 degrees at each place, eight
  places), plus the spread of the microphones divided by 2 (by 2.8 with both boards). A difference smaller than that is no answer.
- *Not compared*: another thickness than 1.0 mm. That would be an order of its own.
- **Order**: section 4 first, and the instant of reading (5.4). Levels of the two types differ by 11 dB; without a calibration file
  maps of all 32 are wrong between 15 and 35 kHz. Comparing groups needs none.

### 5.1 Response, and resonance through the hole

- *Measure*: needle or sweep, 10 to 100 kHz, the reference where the board's middle was; fit frequency and sharpness of the resonance for
  each microphone.
- *Uncertainty* [E]: resonance ±0.3 kHz, level ±2.5 dB up to 80 kHz and ±4 above. Without reference ±1 kHz.
- *Expected* from the model, 0.6 / 0.8 mm [C]: SPH0655LM4H-1 26.8 / 29.5 kHz, SPH0641LU4H-1 19.0 / 21.0, if the makers' curves are those of the bare
  microphone. The wider hole should lie 2 to 3 kHz higher with both types; that difference needs no reference.
- *Decides the hole*: 0.8 mm stays, unless 0.6 mm is at least as good in response, in how alike the microphones are (5.2), and with plate
  and mesh (5.6).
- *Confirms*, for SPH0655LM4H-1 at 0.8 mm: resonance at 30 to 36 kHz, and no dip of more than 6 dB below the level at 1 kHz from 20 to 80 kHz. 30 or 36 also tells how
  the maker measured its curve.
- *Refutes*: resonance below 26 kHz, or further ones. Then the model (`docs/simulations/sound_port/`) is fitted again, and the array gets a thinner
  board, a wider hole and ring, or a countersink.

### 5.2 How alike are the microphones

- *Measure*: response of each against the mean of its own group. Again after a week, after a second
  soldering of one board, and at about 0 and 40 °C.
- *Uncertainty* [E]: ±3 degrees at 40 kHz, ±6 at 80.
- *Confirms*: the resonances spread by 3 % rms or less, and a stored table for each microphone still holds to 10 degrees after time and
  temperature.
- *Refutes*: the table does not hold; that, and not the spread itself, breaks calibration. Then the second type of microphone, a lower limit
  of the band, or calibration as a routine.

### 5.3 Noise above 20 kHz

- *Measure*: board in the closed box, nothing on, long average; take off what neighbours share. Also at a clock of 3.84 MHz.
- *Uncertainty* [E]: ±0.5 dB against full scale, ±3 dB in dB SPL.
- *Confirms* the assumption: at or below -10, 2 and 9 dB SPL in 1 Hz at 50, 80 and 100 kHz.
- *Refutes*: 10 dB worse. Then the second type if it is better, 208 instead of 128, or a narrower band.

### 5.4 Reading the bits

- *Measure*: raw data of all 16 lines, those of the two types apart (each half of the lines that share one setting has both); step the instant of reading by 5.2 ns at 4.8 and at 3.84 MHz, and watch the noise and what one
  microphone of a pair shows of the other. Look at the test points with a scope.
- *Confirms*: at 4.8 MHz a window of 15 ns or more that all lines and boards share.
- At 3.84 MHz the clock is high for 48 % of the time, the least the SPH0641LU4H-1 allows: if only that type errs there, it is the clock, not the
  reading.
- *Refutes*: run at 3.84 MHz; if that too has less than 15 ns, one microphone a line on the array. **Repeat it on the array**, where the
  tracks are longer.

### 5.5 Is there anything at 80 to 100 kHz

- *Measure*: tones at 80, 90 and 100 kHz from an electrostatic source; at least needle and spark. It counts only if the phase across the
  board fits a source in the air.
- *Confirms*: all microphones hear it, within 10 dB of each other; noise below 20 dB SPL in 1 Hz.
- *Refutes*: the camera is specified to 80 kHz, or 50. The hardware stays.

### 5.6 Plate, mesh and gasket

- *Measure*: the same microphones with each stack, put together three times each, against bare.

| # | Stack | Question |
|---|---|---|
| 1 | bare | reference |
| 2 | mesh 32 rayl flush; spaced 0.3 and 1 mm | is the loss under 1 dB; what the gap does |
| 3 | mesh about 90-160 rayl | does more resistance damp the 36 kHz peak (a gain, if so) |
| 4 | 0.5 mm plate, 2.5 mm holes, mesh, gasket | the proposed stack |
| 5 | same without the gasket | crosstalk and cavity modes |
| 6 | countersunk 1 mm plate | if stiffness needs more |
| 7 | one ePTFE vent sample | confirm that it is unusable |
| 8 | each, wetted and dried | recovery |

- *Uncertainty* [E]: differences to ±0.5 dB and ±5 degrees.
- *Confirms*: the proposed stack moves the resonance by less than 3 kHz, adds no dip over 6 dB below 80 kHz, and the microphones stay as
  alike as before.
- *Refutes*: no plate over the holes; gasket and mesh only, or deeper countersinks.

### 5.7 How many fail in assembly

- *Measure*: the gateware's flags for stuck lines, then every microphone with the needle. Faulty is what is silent or 6 dB off the median.
- *Confirms*: 0 of 64. That means a rate under 4.6 % at 95 % certainty [C]; to show 2 % takes some 150 microphones, which two boards have not.
- *Refutes*: 2 or more of 64. Find the cause (ring, stencil), make the array in parts, or order spares.

### 5.8 Which type of microphone

- *Measure*: signal against noise of the same source, groups of either type with the same hole, for each band. No reference is needed.
- *Confirms the present choice*: the SPH0641LU4H-1 is less than 6 dB better at 60 and 80 kHz, and question 5.2 passed. *Refutes*: fit it on
  the array, about USD 350 more for 208.

## 6. Does the camera hear itself

Every source of the [noise map](ARCHITECTURE.md#9-noise-why-a-camera-for-ultrasound-needs-quiet-electronics) is switched on and off while a
microphone board listens in the closed box, first on a laboratory supply with both USB ports empty.

| Switch | Look at |
|---|---|
| Network against USB as way for the data; number of microphones sent | the rate of packets and its multiples; 8 kHz |
| Screen beside the board; brightness from 0 to 100 % | 51 kHz; an unknown frequency of the backlight. A photodiode finds it |
| Several USB-C chargers | 20 to 40 kHz |
| Each converter of the carrier, at light and full load | anything that moves with the load |
| Load of the graphics processor on and off | 25 Hz and its multiples |
| Candidates for keys, stick and knobs, worked at 0.3 m | pass: no band rises by more than 3 dB [E] |
| Hands rubbing and tapping the case | whether the stack of plate and board needs a soft mount |

## 7. Array calibration

How are 208 slightly different microphones made alike? A hissing needle is held at some places in front of the finished camera. From all
recordings together a program finds the gain and phase of every microphone, the places of the needle, and the speed of sound. It has been
simulated (`agent-loop/calibration/selfcal.py`, 35 s) with places known to 3 cm, 0.1 mm of error in the microphones' positions, a bow of 0.3
mm, a resonance at 36 kHz spread by 3 %, gains spread by 1 dB, and three echoes 30 dB down.

Worst case from 10 to 100 kHz, error of phase in rad rms, wanted 0.2 or less:

| Case | Phase, rad | Pointing, deg |
|---|---|---|
| No calibration | 0.36 (0.12 at 50 kHz) | 0.11 |
| 3 / 6 / **12** / 24 places | 0.120 / 0.114 / **0.113** / 0.108 | 0.50 / 0.36 / **0.30** / 0.24 |
| 12 places, echoes at -14 / -20 / -40 dB | 0.137 / 0.120 / 0.113 | 0.41 / 0.34 / 0.29 |
| Signal-to-noise per microphone and bin 0 / 10 / 30 dB | **0.82** / 0.134 / 0.111 | 1.24 / 0.35 / 0.28 |
| Resonance spread 1 / 6 / 10 % | 0.113 / 0.113 / 0.114 | 0.30 |

- **Procedure**: needle at 12 places, 0.6 to 1.2 m away and up to 45 degrees off the axis, 10 s each, camera held still. Store the table
  with the temperature.
- **Signal**: 10 dB over the noise for each microphone and step of frequency, after averaging. How loud the needle is at 100 kHz is not
  known.
- **What remains**, 0.11 rad at 100 kHz, comes from the 0.1 mm of position, which one table cannot hold for all directions. A tilt over all
  microphones cannot be told from a moved source: an error of 0.3 degrees in pointing, which the alignment with the video takes out with one
  known source.
- **Steps of 1 kHz** in the table are enough: 0.017 rad.
- **Temperature**: read the table at f x c0/c, and 20 degrees cost under 0.016 rad, if the resonance follows the speed of sound. Question
  5.2 checks this. Calibrate again after a knock, after a change of the plate, or once a year [E].
- **Exchanged channels** fit no place: they leave 1.4 rad or more where good ones leave 0.21 at most. The whole table is then wrong, so the
  program must **stop** when more than 0.6 rad are left.
- **Not simulated**: that each microphone changes with the angle, by the bending of sound at edge and case; moving air; the build with 128.
  Check by holding the needle at a place that was left out of the fit.

## 8. Carrier, computer, app

| What | How | Good, or else |
|---|---|---|
| Supplies without module | [boards/power.md](boards/power.md) 6 | **a supply that does not cut off is not used** |
| Load steps on VM and 5 V, release and step within a few ms | scope | under 5 %, no ringing |
| The controller's part that touches the chip; current asleep | ammeter | 30 uA for each battery |
| Maps on an RK3588: open driver and Arm's | `host/bench.py`, 30 min, camera and screen running | 25 maps a second in the 10 kHz band; share of the graphics processor, ms of CPU, W, °C |
| 799 Mbit/s for one hour | `wcam play` from a second machine | no packet lost |
| Network link of the array through both transformers | errors counted by the gateware | none; errors on receive only point at the delay strap |
| Programming the FPGA by the module | openFPGALoader | works with the flash blank and with a bad file |
| Power key to live picture | a phone films key and screen | set the requirement from the result |
| Sound to mark on the screen | spark and light in one picture | set the requirement |
| Battery pulled 100 times while recording | | clips play up to the cut |
| Phone page on real phones; the hotspot script | | |
| Video camera: lens, holder, delay, distortion | calipers, flashing light, checkerboard | must fit the hole of 16 mm |

## 9. System tests

Each test notes the noise of the surroundings in each band.

| Test | Method | Pass | CRY8124 publishes |
|---|---|---|---|
| Leak limit | air at 5.6 bar through 10, then 5 um orifice (0.005, 0.0012 L/min [C]) at 0.5 and 10 m; flow checked by pressure decay of 1 L (2 mbar/min at 0.002 L/min [C]) | peak within one beam width of the orifice in 9 of 10 maps of 1 s, none with air off | 0.0022 L/min at 10 m, 0.0015 at 0.5 m; about a 6.7 and 5.5 um hole [C] |
| Direction | source at 25 measured directions to 35 deg, 1-3 m, 40 kHz | 0.5 deg rms or better | nothing; its sibling 2623 says +-3 mm at 1 m (0.17 deg) |
| Two sources | two independent noise sources at 1 m, 40 kHz | 7 cm apart (4 deg): 3 dB dip in delay-and-sum | nothing; beam 3.7 deg simulated |
| Weak next to strong | 20 deg apart | the source 18 dB down is found (functional map) | nothing |
| Threshold per frequency | tones against the reference, B = 2 kHz, 0.1 s | report; FLIR Si2-Pro: -7 / 4 / 10 / 36 / 51 dB SPL at 20 / 35 / 50 / 80 / 100 kHz | range 28-132 dB only |

[ma]: https://www.digikey.com/en/products/detail/murata-electronics/MA40S4S/4358147
[e1]: https://www.ebay.com/itm/187115598819
[e2]: https://www.ebay.com/itm/196381274064
[cos]: https://www.audiophonics.fr/en/devices-hifi-audio-adc/e1da-cosmos-grade-a-balanced-adc-es9822pro-32bit-384khz-p-15762.html
[sc]: https://www.senscomp.com/product/pid-604142-series-600-instrument-grade-ultrasonic-transducer/
[pcb]: https://www.pcb.com/products?m=378c01
[pcbc]: https://www.pcb.com/Products/ProductCompare?cm=377C01%2C377B11%2C377A13%2C377B20%2C377A14
[gras]: https://shop.axiometrixsolutions.com/products/gras-46be-1-4-ccp-free-field-standard-microphone-set
[bk]: https://www.ebay.com/shop/bruel-and-kjaer?_nkw=bruel+and+kjaer
[m50]: https://www.bhphotovideo.com/c/product/359562-REG/Earthworks_M50_M50_Measurment_Microphone.html
[spark]: https://hal.archives-ouvertes.fr/hal-00811138
