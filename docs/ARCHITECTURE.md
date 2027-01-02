# How the camera works, and why it is built so

Start here. This document explains the whole design in the order in which one understands it, and links to the depth. What the camera must
do is in [REQUIREMENTS.md](REQUIREMENTS.md). You need to know electronics; you need to know nothing about acoustics. Words of the trade are
explained where they first come, and again in the [glossary](#glossary).

**State on 2026-12-31: no hardware has been built, and nothing has been measured.** The microphone array, a small test board and the carrier
board are drawn and routed. Gateware and software run in simulation, on a PC. So every number below was calculated, simulated, estimated, or
taken from a data sheet, and the text says which. Where a number comes from is listed at the end of each section.

1. [The camera in four pictures](#1-the-camera-in-four-pictures)
2. [The ideas the design rests on](#2-the-ideas-the-design-rests-on)
3. [From sound to picture](#3-from-sound-to-picture)
4. [Microphones and their boards](#4-microphones-and-their-boards)
5. [FPGA and gateware](#5-fpga-and-gateware)
6. [The link to the computer, and use without the camera](#6-the-link-to-the-computer-and-use-without-the-camera)
7. [Computer and software](#7-computer-and-software)
8. [Power](#8-power)
9. [Noise: why a camera for ultrasound needs quiet electronics](#9-noise-why-a-camera-for-ultrasound-needs-quiet-electronics)
10. [Heat](#10-heat)
11. [Case and controls](#11-case-and-controls)
12. [What simulation has shown, and what only hardware will show](#12-what-simulation-has-shown-and-what-only-hardware-will-show)
13. [Rejected alternatives](#13-rejected-alternatives)
14. [Risks and open decisions](#14-risks-and-open-decisions)

## 1. The camera in four pictures

*What are the parts, and what does each do?*

![Sound and light enter at the front; the FPGA passes the sound to the computer module, which draws the map over the video on the screen](figures/overview.svg)

A gas leak hisses mostly in ultrasound, above the 20 kHz that people can hear. The camera has a disc full of microphones at its front. From
the tiny differences in the time at which a sound reaches each of them it works out the direction the sound came from. It does so for every
direction in view, 25 times a second, and draws the result as a coloured map over the picture of an ordinary video camera in the middle of
the disc.

Three boards do the work:

- The **array** carries the microphones and an FPGA that reads them all at once, filters the signals and sends them on as network packets.
- The **carrier** carries a computer module that turns the packets into maps, and everything around it: power, connectors, Wi-Fi.
- The **key board** has the keys and knobs round the screen, and looks like a USB keyboard to the computer.

A fourth one, the **small board**, has 32 microphones, its own FPGA and its own USB ports. It is the first to be built: a test bed for the
array, and a small camera of its own.

**What runs between the boards?** The sound of all microphones goes through one gigabit network link in the flat cable. Screen, video camera
and keys hang on the carrier by ordinary HDMI and USB.

![Buses between array, carrier and the parts around them, with wires, speed and level](figures/signals.svg)

**Where does the power go?** From two batteries or USB-C onto one bus, and from there through three converters. More in [section 8](#8-power).

![Two batteries and USB-C meet on one bus through electronic fuses; converters make 4.1, 5, 3.3 and 2.3 V for the loads](figures/power-tree.svg)

**Where does it all sit?** One behind the other in a flat body: microphones at the front, screen at the back, the computer's chip against a
wall of aluminium between them. More in [section 11](#11-case-and-controls).

![Section through the case: plate, array board, video camera, aluminium floor with the computer's chip on it, carrier, screen](figures/case-stack.svg)

The project measures itself against a commercial instrument, the CRYSOUND CRY8124. It has 208 microphones on a disc of about 132 mm and
costs, by one reseller, USD 17,500. What is known about its inside comes from a [published teardown](research/teardown/README.md) and
[public filings](research/fcc/README.md).

## 2. The ideas the design rests on

*Which few facts decide nearly everything else?*

**Time differences give the direction.** Sound travels 343 m/s, 34 mm in 0.1 ms. A sound from the left reaches the left edge of a disc of
132 mm up to 0.38 ms before the right edge. Delay the signal of each microphone by just the amount that belongs to one direction, add all
signals up, and a sound from that direction adds in step while all others mostly cancel. This is called **beamforming**: one listens along a
beam. Repeat it for some thousand directions, and there is the map.

**The size of the disc sets the sharpness.** The beam is as wide as the wavelength divided by the diameter allows. At 40 kHz the wavelength
is 8.6 mm, and 132 mm give a beam of 4 degrees. At 5 kHz it is 30 degrees, and at 2 kHz there is hardly a picture. High frequencies are
therefore not only where leaks are loud, but also where the camera sees sharply.

**The number of microphones sets how clean the map is.** Between the directions the cancelling is not perfect: the map of one source shows
weak false sources elsewhere, called *sidelobes* or, in this project, **ghosts**. Twice the microphones push them 3 to 4 dB lower and lower
the noise by 3 dB. More microphones do not make the beam narrower.

**The places must be irregular.** Microphones on a regular grid that stand more than half a wavelength apart show each source several times
at full strength. Half a wavelength at 100 kHz is 1.7 mm, and no microphone is that small. On an irregular layout the false copies are
spread over all directions and stay weak. The places on the array were found by a program that moves microphones until the strongest ghost
is as low as possible.

**The data rate is modest, the arithmetic is not.** All 208 microphones together give 0.8 Gbit/s, which one network cable carries. The beams
for the full band take about 70 billion multiplications a second. So the work is parted: a small FPGA does what must happen at the same
instant for all microphones, and the graphics processor of an ordinary computer does the arithmetic, in a program that is easy to change.

**A network cable is the seam.** The microphones talk to the computer by plain UDP packets over gigabit Ethernet. No driver is needed; the
array can be tried at any laptop, and the computer can be exchanged as prices and stock change.

**A camera that hears ultrasound hears itself.** Voltage converters, screens, USB and chargers all make noise between 2 and 100 kHz,
electrically and as sound. That rules much of the power design ([section 9](#9-noise-why-a-camera-for-ultrasound-needs-quiet-electronics)).

## 3. From sound to picture

*What happens to the sound on its way, how much data is it, and how long does it take?*

![Seven steps from the microphones to the list of sources, with data rates for 128 and 208 microphones](figures/signal-chain.svg)

1. **Microphones.** Each gives a stream of single bits at 4.8 MHz, whose density follows the sound pressure (PDM, *pulse density
   modulation*). Two microphones share a wire: one speaks while the clock is high, the other while it is low.
2. **Filters in the FPGA.** Two filters turn each bit stream into 16-bit samples, 240,000 a second. The result is flat within 0.01 dB up to
   100 kHz, and what lies above and folds back into the band is 72 dB down.
3. **Network.** Samples of all microphones, taken at the same time, travel together in one packet with a time stamp and a counter, so that a
   lost packet is noticed.
4. **Spectra.** The computer cuts the signal into pieces of 512 samples and splits each into frequencies 469 Hz apart. In a spectrum a delay
   is just a turn of phase, so that the delays of beamforming become multiplications.
5. **Beams.** For each frequency and each direction the graphics processor turns and adds the microphones. A short cut makes this
   affordable: 16 groups of neighbouring microphones are added first, for every third direction only, and the groups are combined after that
   ("two-stage"). It needs a fifth of the arithmetic and costs about 0.4 dB of accuracy.
6. **Two maps** come from the same beams. The *level map* is the plain sum of power; every level in dB is read off it. The *sharpened map*
   favours directions from which the sound is coherent over the whole disc (*functional beamforming*). It has practically no ghosts and
   tells sources apart, but its values are no levels.
7. **List of sources.** Peaks of the sharpened map are candidates. For each the program finds the distance at which the beam is strongest,
   works out the levels of all of them together, and drops what does not stand out from the noise. Reflections of a listed source and
   sources outside the picture are marked as such.

**Focus.** A near source sends out curved waves, and a beam made for flat ones misses it: at 0.5 m and 40 kHz it loses 5 dB. So the maps are
made in turn for five distances, from 0.33 m to 3 m; the last also serves everything beyond. Each direction shows the best of the five. The
curvature also tells the distance, but only near by: to within a third up to 6 m at 40 kHz.

**Over the picture.** The program knows the lens, ordinary or fisheye, and puts map and marks where each pixel looks. For a fisheye the map can span
everything in front; to the side it blurs: a spot of 4 degrees at 40 kHz is 6 at 45 degrees off the axis, 8 at 60 and 12 at 70.

**What the camera should see**, simulated for ideal microphones in free air:

| | 10 kHz | 40 kHz | 100 kHz | |
|---|---|---|---|---|
| Width of the beam, straight ahead | 15.9° | 4.0° | 1.6° | 1.4 times as wide at 45° |
| Strongest ghost of a tone at 45°, 128 microphones | -17 dB | -15 dB | -11 dB | in the plain level map |
| The same, 208 microphones | -21 dB | -18 dB | -14 dB | |
| The same, layout of the reference | -17 dB | -14 dB | -13 dB | our simulation of its hole pattern |

A real leak is a broad hiss and not a tone, and then ghosts blur away: from 20 to 50 kHz they are 19 dB down with 128 microphones.

**How weak a sound it finds is not known.** The formula is: noise of one microphone, plus 10 log of the bandwidth, less 10 log of the number
of microphones, less 5 log of bandwidth times duration, plus 7 dB. With 128 microphones, a band of 2 kHz and 0.1 s that is the noise density
plus 7.4 dB. But no maker publishes the noise of a microphone above 20 kHz. With an assumed one the limit is -5.5 dB SPL at 20 to 35 kHz,
-2.5 at 50 and 17 at 100.

**How long it takes.** One map needs 40 ms of sound. The rest was timed on a laptop only.

![Time from a sound to its mark on the screen, step by step](figures/time-budget.svg)

*Sources: beams, ghosts, noise limit, two-stage method: [array simulation](research/array-simulation.md) 1, 4, 6 to 9. Focus, distance,
maps, list, times: [host/README.md](../host/README.md). Filters: [gateware/FIT.md](../gateware/FIT.md).*

## 4. Microphones and their boards

*Which microphone, how many, where, and what is special about the board under it?*

**The microphone** is the Knowles SPH0655LM4H-1, a phone microphone of 3.5 x 2.65 mm for about half a dollar. It was chosen because its
maker publishes a curve up to 80 kHz, because it takes a clock of 4.8 MHz, and because it stands 132 dB SPL. Its weak side is a sharp
resonance at 36 kHz, in the middle of the band where leaks are loud: there it is 17 dB more sensitive, and small differences between two
microphones turn into differences of phase. Nobody publishes how much they differ. The software can correct each microphone, but only after
it has been measured. A second type (SPH0641LU4H-1) fits the same pads, costs four to five times as much and is flatter; it is the way out. The small board
carries both, half and half, to compare them.

**Sound comes through the board.** The microphone's opening is on its underside. It is soldered to the back of the board and listens through
a hole of 0.8 mm. The front of the board stays bare and flat, which is what the sound wants. The hole is part of the instrument: with the
air in it the microphone resonates lower. A model says that a board of 1 mm moves the resonance from 36 to about 31 kHz, or not at all,
depending on how the maker measured; the model could not settle it. This is why the board is only 1.0 mm thick, and why the steel plate in
front of it is only 0.5 mm.

**The clock.** All microphones must sample at the same instant. At 100 kHz one degree of phase is 28 ns, and the clock reaches them within
some 3 ns; so no length of track needs matching. (The two microphones of one wire sample half a clock apart, 104 ns. That is known exactly,
and the software corrects it.) What is tight is the reading of the bit: at 4.8 MHz the data sheet promises a valid bit for only 5 to 9 ns of
each half period. The FPGA can shift the instant of reading in steps of 5.2 ns for each group of lines, and the best setting is searched on
the finished board. If 4.8 MHz does not work, 3.84 MHz does, with 25 ns more room and more noise.

**How do two of them share a wire?** One answers while the clock is high, the other while it is low; SELECT, a pin tied to 1.8 V or to
ground, tells each which.

![Two microphones on one data line, with clock buffer, coil and capacitors, and what is on the wires](figures/microphone-pair.svg)

**The boards**

| | Array | Small board |
|---|---|---|
| Purpose | the camera | test bed; small camera at PC or phone |
| Microphones | 208 places; 64, 96, 128 or 208 fitted | 32 |
| Where | irregular, disc of 132 mm | irregular, round a hole of 20 mm, 80 mm across |
| Size | 145 x 184.5 mm, 4 layers, 1.0 mm | 94 x 155.5 mm, 4 layers, 1.0 mm |
| Beam at 40 kHz | 4° | 6° |
| Strongest ghost up to 60 kHz | -15 dB (128) | -10 dB |
| Ports | flat cable; network and USB-C in the build for the PC | flat cable, network, two USB-C |
| State | drawn, routed; to be ordered after the small board has run | drawn, routed, reviewed, ready to order |
| Depth | [boards/array.md](boards/array.md) | [boards/small-board.md](boards/small-board.md) |

**Why 128 of 208?** 128 microphones on the places of the large layout already have weaker ghosts for tones than the reference with all its
208, and nearly the same beam. They cost less, and fewer of them can fail. One board design serves all builds.

*Sources: [microphone survey](research/microphones.md); [array simulation](research/array-simulation.md) 1 to 5; timing:
[gateware/FIT.md](../gateware/FIT.md), "The array board's traces and the PDM timing".*

## 5. FPGA and gateware

*Why is there an FPGA at all, what does it do, and does it fit?*

No processor has 104 inputs that it can read at the same instant 9.6 million times a second. An FPGA has. It is a Lattice ECP5 (LFE5U-25F),
chosen because it has enough pins, costs USD 24, and is served by open tools. It holds no beamforming: only what must be done in step for
all microphones.

**What happens inside?** The bits of each line are read at a set instant, filtered twice, and packed; a second, slow way takes commands.

![The gateware's blocks: read, two filters, packets; registers, commands, watch over the lines and the link](figures/fpga-inside.svg)

| | 208 microphones | 128 | 32 (small board) | of the chip |
|---|---|---|---|---|
| Logic | 23 % | 18 % | 15 % | 24,288 LUT |
| Block memory | 28 | 22 | 16 | 56 |
| Multipliers | 14 | 8 | 2 | 28 |

It also finds microphones that are stuck or silent, reports the state of the network link, and can stream the raw bits for tests. **Below a
gigabit link it sends nothing**; the light on the board shows this. The same core serves both boards; only the frame around it differs. The
array's gateware does not read lines on which no microphone is fitted.

The data path was simulated from the pins of the microphones to the network packets, for all builds, and every sample equals that of a
separate model. It has never run in a chip.

**The computer can rewrite the FPGA's memory over JTAG**, through the flat cable, in the closed camera. JTAG works whatever the memory
holds, so a bad file cannot lock the board.

*Depth: [gateware/README.md](../gateware/README.md) for packets, registers and pins; [gateware/FIT.md](../gateware/FIT.md) for size, timing
and filters.*

## 6. The link to the computer, and use without the camera

*How do the boards talk, and what can each do alone?*

![A microphone board in the camera, at a PC, and at a phone: supply, sound and programming in each case](figures/boards.svg)

Inside the camera one flat cable of 40 ways joins array and carrier. It carries gigabit Ethernet, two supplies, JTAG and the wires of a
temperature sensor. Array and small board have the same plug with the same pins, so either fits the camera. Both have a USB-C port and a
network jack too, and then need nothing but a PC. The small board has a second USB-C port, "Data", that carries supply and sound in one
cable. Its logic is written and runs in simulation, with a model of a PC at the other end; it was **never tried on hardware**. The same packets go that way as by
network, so the software is the same.

Three rules hold between the boards. *Only one network way is used at a time*: jack and flat cable hang on the same transformer. *The
carrier goes first*: when it feeds, the board's own supply steps back. *Nobody feeds backwards*: every supply enters through a switch that
blocks the other way, and lines to a chip that may be off pass a buffer that stays open without supply.

**Interfaces that are fixed**, and where they are written down:

| Interface | Where |
|---|---|
| Packets of the stream, control packets, address 192.168.77.2, UDP port 5000 | [gateware/README.md](../gateware/README.md) |
| Places of the microphones, which are fitted in which build, and which line and clock each has | `array-208.csv`, `array-208-wiring.csv`, `array-32.csv` in this folder |
| Pins of the flat cable | [boards/array-link.md](boards/array-link.md) |
| Directions: x to the right, y up, as the video camera sees. The tables show the board from the front, so there x is mirrored | [host/README.md](../host/README.md), "Conventions" |
| The engine as a library; recordings; calibration tables | `host/src/engine/engine.h`; [host/README.md](../host/README.md), "Formats" |
| Messages between service and screen | [app/README.md](../app/README.md), "Protocol" |

## 7. Computer and software

*Which computer, what runs on it, and is it fast enough?*

**The computer** is a module in a socket on the carrier: first a Radxa CM5 with the RK3588S2 chip, which can be bought, and later one of our
own around the bare RK3588. A module is cheaper than its own parts at present, because of the price of memory. A second board, the Dragon
Q6A with Qualcomm's QCS6490, serves for development and as a fallback.

**Is its graphics processor fast enough?** Two drivers exist for the RK3588, and they differ by a factor of 6. The table compares what the
maps need with the peak speed others have measured. A real program reaches only a part of the peak; ours reached 21 % on a laptop. **So a
share above some 20 % of the peak does not fit.**

| Maps, 25 a second, two-stage | Needs, GMAC/s | Arm's closed driver, 490 peak | Open driver, 75 peak | QCS6490, open driver, 790 peak |
|---|---|---|---|---|
| 20 to 50 kHz, 208 microphones | 9 | 2 % | 12 % | 1 % |
| 2 to 100 kHz, 128 microphones | 52 | 11 % | 69 %: no | 7 % |
| 2 to 100 kHz, 208 microphones | 67 | 14 % | 89 %: no | 8 % |

GMAC/s is a billion multiplications with addition a second, here with 16-bit numbers. The open driver is preferred, and its one measurement
is of 2025. The decided 10 kHz band should fit with either. **None of this has run on the RK3588**, and the work of the CPU (spectra and the
list of sources, 20 to 50 ms a map on a loaded laptop) may be the harder half there.

**The software** consists of separate programs, so that a fault in one does not end a recording:

![Service, screen and web page in the computer module, and what each talks to](figures/software.svg)

- The **engine** (`host/`, C++ with Vulkan) does everything of section 3 from the packets to the list. It knows nothing of screens.
- The **service** (`app/service/`) owns the engine, the video camera and the files.
- The **screen** (`app/qt/`) is a thin layer in Qt 6. What keys do and what is shown is decided in a part without any window system,
  `app/ui-core/`, which the phone page uses too.
- The **web page** (`app/web/`) shows a phone the live picture and the captures, over the camera's own Wi-Fi.
- The **power controller** has its own [firmware](../firmware/power/README.md). It asks the service to shut down before it cuts the power.

The past ten seconds of raw sound are kept in memory. A freeze or a capture can therefore use sound from before the key was pressed, without
the click of the key in it.

The system is plain Linux. Planned, and not built: a file system that is only read, with a separate part for recordings, so that a pulled
battery does no harm, and two copies of the system, so that a failed update falls back to the old one.

*Sources: [host options](research/host-options.md) 2, 4, 6a; loads: [array simulation](research/array-simulation.md) 9 and
[host/README.md](../host/README.md), "Measured"; the shares are calculated here. Toolkit, start-up and updates: [study of the
app](research/app.md).*

## 8. Power

*Where does the energy come from, how far does it reach, and what protects what?*

The camera (its [power tree](#1-the-camera-in-four-pictures) is in section 1) runs on **two camcorder batteries of the type NP-F550**, or on USB-C at 9 V. All three sources are joined on one bus by *eFuses*,
chips that switch, limit the current and block it backwards. The source with the highest voltage feeds. So one battery can be changed while
the other carries the camera.

| Load | Typical, W (128 microphones) | Peak, W |
|---|---|---|
| Computer module | 5.0 | 12 |
| Screen, half brightness / full | 3.0 | 4.0 |
| Microphones, clocks, FPGA, network chip | 1.5 | 2.1 |
| Video camera | 1.0 | 1.5 |
| Wi-Fi, sensors, sound | 0.3 | 1.0 |
| Thermal camera, an option | - | 0.5 |
| Lost in conversion and protection | 2.1 | 3.9 |
| **Together** | **13** | **25** |

Two batteries hold about 37 Wh, by their print: **2.4 hours** (estimated; less with cheap copies). The budget was made for an earlier
battery and another computer module; both halves need a measurement.

- **Batteries are taken to protect nothing.** Cheap copies may have no circuit inside. The camera limits each to 5 A, cuts it off below
  about 5.9 V, and has a melting fuse right at the contacts.
- **A converter that fails must not take the computer with it.** An eFuse behind each large converter cuts off within microseconds; the
  simulated worst case at the module is 4.5 V, where it stands 5.2.
- **The camera does not charge batteries**, which keeps a whole subject out of it.
- A **small controller** that is always on handles the power key, measures the currents, tells the computer how much it may draw, and asks
  it to shut down in time.

*Depth: [boards/power.md](boards/power.md). Budget: [study of the device](research/device.md) 2.1.*

## 9. Noise: why a camera for ultrasound needs quiet electronics

*What in the camera itself would the microphones hear?*

For ordinary audio, noise above 20 kHz does not matter, and designers push it there. Here it is the signal. Electronics disturb in two ways:
as ripple on the supply of the microphones, whose rejection at these frequencies is not published, and as real sound. Ceramic capacitors
with high permittivity (class 2, X5R or X7R) bend with the voltage on them and sing; coils hum.

![Frequencies made inside the camera, against the band the microphones hear](figures/noise-map.svg)

From this follow rules that hold for all boards:

1. **Converters run far above the band, always, and never skip pulses.** Many converters save energy at low load by leaving pulses out, and
   then their rhythm falls into the band. Only types that can be forced to run steadily are used.
2. **The three large converters share one clock.** Two free ones at 900 and 920 kHz would mix to a tone of 20 kHz.
3. **Only linear regulators stand near the microphones.** In the camera nothing switches on the array board. When it runs at a PC its own
   small converter is 49 mm or more from the nearest microphone.
4. **No class 2 capacitor within 10 mm of a microphone.** The capacitor at each microphone is of class 1 (C0G), and therefore large.
5. **Packets are a rhythm too**: 48,000 a second with 128 microphones. The FPGA sends them evenly, and its supply is separate from that of
   the microphones.
6. **No fan, no vibration, no beeper**; keys of silicone, knobs without clicks.
7. What cannot be avoided is known: USB beats at 8 kHz, the screen's lines at about 51 kHz, chargers were seen at 22 to 36 kHz in the
   reference. The brightness control of the screen is not documented and has to be measured first.

What still gets through is **left out of the picture by frequency**. Noise on the supply is alike in all microphones and looks like a source
straight ahead. The program learns such lines while the user swings the camera: what turns with the camera is its own. Each costs 1.4 kHz
of the band or more ([host/README.md](../host/README.md), "The camera's own noise").

The final judge is the array itself. Every noisy part can be switched off in turn while the microphones listen; that test is part of
[bringing up](TEST_PLAN.md) each board.

*Sources: [study of the device](research/device.md) 5; beats: [boards/power.md](boards/power.md) 3. Packets a second:
[gateware/README.md](../gateware/README.md). Further simulations of circuits: [simulations/README.md](simulations/README.md).*

## 10. Heat

*Where do 13 W go without a fan?*

Most of the heat is made by the computer module, 5 W typically and 12 W for short times. Its chip presses through a soft pad of 1 mm on the
floor of the core, a wall of aluminium between array and carrier. The core spreads it; rim, front piece and back piece give it to the air and
the hands. There are no fins, no vents and no fan, and no more is spent on it than this.

**Calculated in three dimensions, in still air**: the camera warms as one body. Each watt, wherever it arises, makes the batteries about 0.9 K warmer: 14 K above
the air with the computer at 5 W, 19 at a steady 12 W. They must not be used above 60 °C, so the limit is about 46 °C of air in typical use
([case_heat_3d](simulations/case_heat_3d/README.md)). All metal outside is anodised: bare, it would cost 3 K. Warm air in front of the microphones would bend
the sound, one more reason to give the heat off at the rim and the back.

The hottest single part on the array board is its 3.3 V regulator, 0.5 W typically: it needs copper around it
([boards/array.md](boards/array.md) 6).

## 11. Case and controls

*How is it held, and what is inside where?*

The [section through the case](#1-the-camera-in-four-pictures) is in section 1.

**The case** has three layers and measures about 244 x 164 x 38 mm. The *front piece*, plastic, holds the microphone board, its plate and the foam, and
comes off as a whole. The *core*, aluminium, is cut from behind in one pocket; its front is flat. It carries everything: microphone board in front, camera head, computer and carrier behind,
the anchors of a hand strap on each side, the tripod thread. The *back piece*, plastic, holds screen and keys. Two batteries lie at the bottom,
each in a closed well of plastic in a window of the core, and come out at the sides, so they can be changed on a table or a tripod, one while the camera runs on the other.

The model (`hardware/case/sandwich.py`) exists in four rugged shapes of this one layout; *Shield* is the one that goes on: its front is one folded sheet of
aluminium, 1 mm, and its battery doors are of aluminium too. With guards of rubber at the corners they measure
257 x 172 x 45 mm. By calculation Shield weighs 2.08 kg with the screen at 406 g, as its shop says, and 1.85 to 1.91 if the screen weighs what its parts
suggest ([screen options](research/screen-options.md)). The centre of gravity lies in the middle between the hands, 21 mm behind the front. The radio leaves through
the plastic, in Shield only backwards.

In front of the microphones lie a steel plate of 0.5 mm with holes of 2.5 mm, a water-repellent mesh, and a gasket of 0.3 mm with a hole for
each microphone, so that no shared cavity forms. They are clamped together with the board: a board that bows by 0.5 mm acts like a wrong
focus. No membrane against water is used, because none with a published loss at ultrasound was found. So splashes are fine, and no IP class
is claimed.

**The video camera** is a small head with a view of 120 degrees over the diagonal, 12 mm deep, screwed to the back of the core; its lens looks through core and microphone board. A flat cable brings
its picture to the carrier's back. At a laptop a USB camera takes its place. It looks through the middle of the disc, because from
beside it the picture would not match the sound at short distance: 75 mm beside the middle are 4 degrees of error at 1 m, more than the
width of the beam.

**The screen** is an 8-inch HDMI module of 1280 x 800 with 400 nit, enough under a cloudy sky. In the sun a brighter one with the same
picture area fits.

**The controls** follow the cockpit of an aircraft: 15 keys round the screen whose meaning stands beside them on the screen, two knobs, a
trigger with two stages (freeze, capture) and a thumb stick. The hand at the grip can find, choose, freeze and capture without letting go.
The reason is use with gloves and in bad light. **All this was laid out for an earlier case with a grip, and is provisional**: the present one has five
keys on each side of the screen, a row below it, and a button on the upper edge at each index finger.

Pictures of the first shape, with that one grip, are in the [README](../README.md).

*Depth: [boards/controls.md](boards/controls.md). Screen, camera, front plate: [study of the device](research/device.md) 3, 4, 7. The
model's numbers: printed by `hardware/case/body.py`.*

## 12. What simulation has shown, and what only hardware will show

*How far can one trust all this?*

| Shown, by calculation or simulation | How |
|---|---|
| Layout of the microphones, beam, ghosts, partial builds | simulator checked against closed formulas and a second method |
| The gateware, from pins to packets, on models of microphones, network chip and USB chip | every sample compared with a separate model |
| It fits the FPGA and meets its clocks | place and route on the pins of the boards as drawn |
| Maps, list of sources, distance, reflections | simulated scenes, compared with a slow exact program |
| The app, from keys to files; phone page | driven by scripts on a PC |
| Power: behaviour of the controller, stability of the converters, a converter failing short | models of the circuit |
| Schematics and layouts agree with the documents, the data sheets and each other | scripts and separate readers |

| Only hardware will show | What answers it |
|---|---|
| Response, spread and noise of the microphones above 20 kHz | small board |
| Effect of hole, plate, gasket and mesh | small board and samples |
| The instant at which bits can be read safely | small board at 1.8 V, then the array |
| How many microphones fail in assembly | small board, then the array |
| Noise of screen, converters, USB and network in the band | any microphone board beside them |
| Speed, power and heat of the computer | any board with an RK3588 |
| Delay from sound to screen; time to start | screen, camera and computer |
| Wind, handling noise, the case's own shadow and echoes | the finished camera |

The tests are in [TEST_PLAN.md](TEST_PLAN.md).

## 13. Rejected alternatives

| Alternative | Why not |
|---|---|
| Beamforming in the FPGA | A far larger FPGA, and every change of method becomes a change of logic. The host has the speed |
| One FPGA board for all microphone boards | 104 data lines would have to cross connectors, or converter chips stand on every microphone board; no board could be tried alone |
| Converter chips between microphones and FPGA, as in the reference | 26 more chips, and at a clock of 4.8 MHz they reach only 150,000 samples a second, too few for 100 kHz |
| PCI Express, USB 3 or a camera link from FPGA to computer | A larger FPGA or a driver of our own, for speed that is not needed below 240 microphones |
| Analog microphones | About 50 converter chips, ten times the price, no better curve |
| Microphones with other digital outputs (I2S, TDM) | None reaches 100 kHz |
| A separate array with 64 microphones on 73 mm | The same sensitivity, a beam 1.6 times as wide; the large board with 64 fitted does better |
| Tool batteries (18 V) under the grip | The camera nearly stood on them, and fell; a protected dock for each maker |
| A battery built in, with charger | None suitable to be bought in ones, and no change in the field |
| 12 V on the boards | Not needed since the batteries give 6 to 8.4 V; no voltage above 9.5 V is easier to protect |
| x86 board, Raspberry Pi CM5, Jetson | Price and power; too slow a graphics processor; closed software and price |
| Android | The engine would stay the same, but upkeep and control over the hardware are harder |
| Case printed, with a pistol grip | Replaced by an aluminium core: flatter, stiffer, and it carries the heat away |
| Body milled in two halves, batteries in side grips | Two costly parts, 270 mm wide, 1.85 kg |
| Waterproof membrane over the microphones | The losses found are 5 to 12 dB for a film of 5 g/m² (calculated), and no maker publishes better |

*Reasons at length: [architecture options](research/architecture-options.md), [host options](research/host-options.md),
[microphones](research/microphones.md), [device](research/device.md).*

## 14. Risks and open decisions

In the order of what they would cost.

| No. | Risk | If it comes true | What settles it |
|---|---|---|---|
| 1 | Resonance, spread or noise of the microphones above 20 kHz are worse than assumed | narrower band, other microphone, or a new array board | small board |
| 2 | Bits cannot be read safely at 4.8 MHz | 3.84 MHz with more noise, or one microphone a line and a new board | scan on the small board, again on the array |
| 3 | Too many of 208 microphones fail in assembly | repair, spare boards, an array in parts | two small boards: 64 microphones |
| 4 | The computer is too slow or too hungry | narrower band, shorter run time, other module | our software timed on an RK3588 |
| 5 | Screen, USB or packets are heard | filters, other brightness control, other packet rhythm | small board beside them |
| 6 | Plate and mesh cost more than calculated | weaker protection | samples on the small board |
| 7 | No driver for the camera head on this computer; its picture needs the chip's own image processing | another head on the same plug, or a USB camera | try one on a module |
| 8 | Hard walls: a tone can show ghosts 10 to 16 dB down | a note to the user | recordings near walls |
| 9 | No calibrated microphone at hand | levels stay relative | buy or borrow one |

Open decisions of the owner are listed in [REQUIREMENTS.md](REQUIREMENTS.md#14-open-questions). Open points of the design itself:

- The small board at USB needs a vendor and product number of its own; now it has one that is only for tests.
- The case was modelled for an array board 12 mm shorter than the present one, which leaves 1.5 mm below it.
- The board for the battery contacts becomes two, one for each battery. It, the port board and the key board are not drawn.
- What is still open on the carrier is in [boards/carrier.md](boards/carrier.md) 9.

**Order of work**: the small board is ordered and measured first; beside it our software is timed on an RK3588. The array follows when the
small board has answered questions 1 to 3, then the carrier and the case.

## Glossary

| Word | Meaning here |
|---|---|
| Array | the board with 208 places for microphones, with its FPGA; also called microphone array |
| Small board | the board with 32 microphones (folder `hardware/tile`; "tile" and "test board" in older texts) |
| Carrier | the board with the socket for the computer module, power and connectors |
| Key board | the board with keys and knobs round the screen; two words, unlike the USB keyboard it pretends to be |
| Grip board | the little board in a grip with trigger, stick and select key |
| Computer module | the plug-in computer on the carrier, first a Radxa CM5; "host" in the software |
| 2.3 V, `2V2` | one and the same supply: set to 2.32 V on the carrier and 2.28 V on the microphone boards; `2V2` is its name in the schematics, and some plots say 2.2 V |
| Port board, contact board | the small boards for the USB-C socket and for the battery contacts |
| Beam, beamforming | listening in one direction by delaying and adding microphones |
| Ghost (sidelobe) | a false, weaker source that a map shows beside a true one |
| Level map, sharpened map | the two maps made from the same beams: one for levels, one for telling sources apart |
| dB SPL | loudness of a sound against 20 micropascal; speech is about 60 |
| dBFS | level against the largest number the digital signal can hold |
| Noise density | noise in a band of 1 Hz |
| Snapshot | one spectrum of 512 samples; 20 of them make a map |
| PDM | pulse density modulation: sound as a fast stream of single bits |
| FPGA, gateware | a chip whose logic is loaded at start; what is loaded |
| eFuse | a chip that switches a supply, limits its current and blocks it backwards |
| JTAG | the wires by which the FPGA is programmed |
| Class 1, class 2 ceramic | capacitors that do not, or do, change and sing with voltage (C0G; X5R, X7R) |
| Build | which of the 208 places are fitted: 64, 96, 128 or 208 |
| [S], [C], [E] | in tables of the board documents: from a source, calculated, estimated or our choice |
