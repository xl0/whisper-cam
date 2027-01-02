# What the camera must do

This is the specification: what the camera, its small board and each board alone must do, and not how they do it. How it works and why it is
built so is in [ARCHITECTURE.md](ARCHITECTURE.md); how a requirement is checked on hardware is in [TEST_PLAN.md](TEST_PLAN.md).

**Nothing has been built or measured.** Each requirement carries its state:

| State | Meaning |
|---|---|
| decided | The owner of the project has decided it (section 15) |
| proposed | A working value from simulation, calculation or comparison. It holds until somebody decides otherwise |
| open | It is wanted, but the value or the way is not known; see section 14 |

## 1. Purpose and users

What is it for? The camera shows where a sound comes from: it draws the sound over a live video picture. Its main use is ultrasound, which
people cannot hear but which escaping gas, electrical discharge and worn machinery give off.

| No. | Requirement | State |
|---|---|---|
| 1.1 | The camera finds leaks of compressed air and gas, electrical discharge and noisy machinery by their sound, and shows each at its place in the picture. | decided |
| 1.2 | One person carries it and works it, without a computer beside it. This holds from the first version on. | decided |
| 1.3 | It can be worked in a noisy, badly lit plant, with gloves and with ear protection: no information is given by sound alone. | proposed |
| 1.4 | It is an open design for people who want to build, repair or change one, not a certified instrument. | proposed |

## 2. The reference

What is it measured against? The CRYSOUND CRY8124, a commercial hand-held acoustic camera. The aim is to match what it can do, and to give
way where a part is hard to get or costly (decided). Its figures below are its maker's claims; we have checked none of them ([collected
data](research/CRY8124.md)).

| Property | Reference | This camera | State |
|---|---|---|---|
| Microphones | 208 (sold as "200") on a disc of about 132 mm | 208 places on 132 mm; 128 fitted in the first full build | decided |
| Band | 2 to 100 kHz | the same, see 3.1 | proposed |
| Field of view, video | 94 x 76 degrees | see 4.1 | proposed |
| Smallest leak | 0.0022 L/min at 5.6 bar from 10 m, conditions not stated | see 3.6 | open |
| Screen | 8 inch, 1920 x 1200, 600 nit | see 6.4 | proposed |
| Run time | up to 5 h | see 8.1 | proposed |
| Size, weight | 270 x 190 x 51 mm, 1.5 kg | see section 7 | open |
| Protection | IP54, falls of 1.2 m | see section 9 | proposed |
| Price | about USD 17,500 (seen once, at a reseller) | see section 13 | proposed |

Functions of the reference that are **not** required of the first version: an estimate of the leak rate, analysis of discharge against the
phase of the mains, inputs for external sensors, lights, satellite positioning and mobile data (proposed).

## 3. What it must hear

| No. | Requirement | State |
|---|---|---|
| 3.1 | It records sound from 2 to 100 kHz, flat in its own signal processing (simulated: within 0.01 dB). What the microphones deliver above 80 kHz is not known (14.1). | proposed |
| 3.2 | It shows a live map of a band about 10 kHz wide, placed anywhere from 2 to 100 kHz. | decided |
| 3.3 | It shows a live map of the full band at once. At a laptop of the kind it is developed on, the small board and the array must do so; for the camera's own computer it is still open (14.3). | open |
| 3.4 | A tone or a noise of a few kHz width is shown at its place from about 5 kHz upwards. Below that the picture is too blurred to point at a thing (4.2). | proposed |
| 3.5 | The weakest sound it lists, straight ahead, in a band of 2 kHz and within 0.1 s, is no louder than -5 dB SPL at 20 to 35 kHz, -2 at 50, 10 at 80 and 17 at 100 kHz. These values rest on an assumed noise of the microphones. | open |
| 3.6 | It finds a leak of air at 5.6 bar through a hole of 10 micrometres (0.005 L/min) from 0.5 m and from 10 m; and tries 5 micrometres (0.0012 L/min). | open |
| 3.7 | It takes sounds up to 115 dB SPL at the frequency where the microphones are most sensitive (36 kHz) and 132 dB SPL at 1 kHz without overload. | proposed |
| 3.8 | It works from 0.33 m to as far as the sound carries: a source of 50 dB SPL at 1 m and 35 kHz is found at 25 m. | proposed |
| 3.9 | In silence it lists no source. | proposed |

## 4. The picture

| No. | Requirement | State |
|---|---|---|
| 4.1 | The map covers at least 94 x 76 degrees. The video covers at least the width of the map. Its height may be less (about 60 to 70 degrees), and then a source above or below it is marked at the edge. | proposed |
| 4.2 | Two sources can be told apart on the axis at about 16 degrees at 10 kHz, 4 degrees at 40 kHz and 1.6 degrees at 100 kHz; at 45 degrees off the axis 1.4 times as wide. | proposed |
| 4.3 | A single source gives no false source: in the plain map the strongest ghost is 14 dB or more under the source up to 60 kHz, and none of them enters the list. | proposed |
| 4.4 | A weak source is listed beside another that is 25 dB louder, if they are 6 degrees or more apart, and its level is right within 1.1 dB. | proposed |
| 4.5 | The direction of a source is right within 0.5 degrees rms, video and map together. | proposed |
| 4.6 | New maps come 25 times a second, new video pictures 30 times. | proposed |
| 4.7 | Picture and map on the screen belong to the same moment. | proposed |
| 4.8 | The delay from a sound to its mark on the screen is as short as physics and parts that can be bought allow. Forecast: about 0.1 s, of which 40 ms are the sound itself; the video picture needs 80 to 130 ms by itself. | proposed |
| 4.9 | A source outside the picture is not drawn as a source inside it, but marked at the edge on its side. | proposed |
| 4.10 | A sound that is only a reflection of a listed source is marked as a possible reflection. | proposed |
| 4.11 | Focus is found by itself, and can be set by hand. | proposed |

## 5. Functions

| No. | Requirement | State |
|---|---|---|
| 5.1 | It lists the sources, loudest first, each with number, level, and distance where that is known; a source keeps its number while it is heard. | proposed |
| 5.2 | **Freeze**: the scene is held as it was when the key was pressed, and can then be looked at in another band or focus. | proposed |
| 5.3 | **Capture**: a picture with map, sources, settings and a note is stored; on request also the raw sound of all microphones, from 1 s before the key. | proposed |
| 5.4 | **Recording**: video with the map and the sound listened to, up to 5 minutes. | proposed |
| 5.5 | **Listening**: the sound from one chosen direction is made audible, its frequency shifted down where people cannot hear it. | proposed |
| 5.6 | The person sets band, focus, range of levels and lowest level, and calls presets for kinds of source (leak, discharge, machine). | proposed |
| 5.7 | Stored captures can be looked at, played, noted, deleted and copied to a USB stick on the camera itself. | proposed |
| 5.8 | It says in words what is wrong: no sound and why, faulty microphones, battery, storage. | proposed |
| 5.9 | Levels are given in dB SPL. Until a camera has been compared with a calibrated microphone they are marked as relative. | open |
| 5.10 | The camera can calibrate its microphones against each other with a simple source of noise, without a special room. | proposed |

## 6. Controls and screen

| No. | Requirement | State |
|---|---|---|
| 6.1 | Everything can be done with physical controls, as in an aircraft: keys round the screen with their meaning beside them on the screen, knobs, and on the grips a trigger and a thumb control. | decided |
| 6.2 | Touch is an extra; nothing needs it. | decided |
| 6.3 | The hand that holds the camera can find, choose, freeze, listen and capture without letting go. Left-handed and right-handed people can do so alike. | proposed |
| 6.4 | The screen is 8 inches, 1280 x 800 or more, and readable in a lit hall and under a cloudy sky. For work in the sun a brighter one can be fitted. | proposed |
| 6.5 | Keys are 12 mm wide, 8 mm or more apart, and can be worked with gloves. | proposed |
| 6.6 | Working a control raises no band of the microphones by more than 3 dB over a quiet room at 0.3 m. | proposed |
| 6.7 | Red means "act now", amber "act soon", and nothing else is red or amber. | proposed |
| 6.8 | From pressing the power key to a live picture. "A few seconds" is wanted; 6 to 12 are guessed. | open |

The present layout of the keys is good enough to go on with and is not final (decided).

## 7. Carrying and handling

| No. | Requirement | State |
|---|---|---|
| 7.1 | It is held with both hands at its sides, like a tablet: the body itself is the grip, without handles. Whether each hand keeps a trigger is open (14.4). | decided |
| 7.2 | The body is about 40 to 45 mm deep. | decided |
| 7.3 | Its weight. No limit has been set; the reference weighs 1.5 kg, the present model 1.85 kg. | open |
| 7.4 | It is no larger than about 240 x 160 mm seen from the front. | proposed |
| 7.5 | Put down, it lies safely on its back. It either stands firmly or does not stand at all: standing barely is the worst of the three. | decided |
| 7.6 | Laid on its back it rests on rubber corners; nothing else touches the table. | proposed |
| 7.7 | It has an anchor for a strap on each side, and a tripod thread. | proposed |
| 7.8 | Its balance point lies near the hands: held level it does not tip. No value has been set. | open |

## 8. Power

| No. | Requirement | State |
|---|---|---|
| 8.1 | It runs 2.4 hours on one set of batteries with 128 microphones and the screen at half brightness. | proposed |
| 8.2 | It uses batteries that ordinary shops sell nearly everywhere: two camcorder batteries of the most common type. | decided |
| 8.3 | The batteries lie inside the outline of the camera, not under it. | decided |
| 8.4 | One battery can be changed while the camera runs on the other. | proposed |
| 8.5 | It runs from USB-C with an ordinary phone charger of 20 W or more. | proposed |
| 8.6 | The batteries are charged in the charger they are sold with; the camera does not charge them. | proposed |
| 8.7 | It is safe with batteries that contain no protection of their own. | proposed |
| 8.8 | When a battery runs low it warns, finishes its files and switches itself off. Pulling the last battery loses at most the last second of a recording. | proposed |
| 8.9 | Switched off, it takes less than a tenth of a battery in six months. | proposed |

## 9. Environment

| No. | Requirement | State |
|---|---|---|
| 9.1 | It works from 0 to 60 °C. A wider range follows if the people who use it ask for one. | decided |
| 9.2 | It stands splashes and dust in daily use. No IP class and no height of fall is claimed. | proposed |
| 9.3 | It has no fan and no vents. | decided |
| 9.4 | Its own electronics are not heard by its microphones. It is checked by switching off each part in turn; how much change is allowed has not been set. | open |

## 10. Connections

| No. | Requirement | State |
|---|---|---|
| 10.1 | A phone shows the live view, takes a capture and downloads the captures, by a web page that the camera serves. No app is needed. | decided |
| 10.2 | It does so over the camera's own Wi-Fi only; the camera joins no other network. | decided |
| 10.3 | The Wi-Fi is off until the person switches it on, and protected by a password that is different for each camera. | proposed |
| 10.4 | The microphones' data reach any computer over an ordinary network connection, in a documented format. | decided |
| 10.5 | Captures leave the camera in formats that ordinary programs open. | proposed |

## 11. Openness

| No. | Requirement | State |
|---|---|---|
| 11.1 | Hardware, gateware and documents are under CERN-OHL-S-2.0, software under MIT. | decided |
| 11.2 | Others can build it: every part can be ordered by a private person, and the boards can be made and assembled by a mail-order factory. | decided |
| 11.3 | It runs plain Linux with a mainline kernel. If the computer needs a maker's patches, the project carries them to new kernels. | decided |
| 11.4 | The owner of a camera can install changed software. | proposed |
| 11.5 | The computer can be replaced by another type without a new microphone board. | decided |

## 12. The boards

### 12.1 The small board, a product of its own

The small board has 32 microphones and its own electronics. It is a camera for the bench, the test bed for the large array, and possibly
later a microphone board in front of a smartphone.

| No. | Requirement | State |
|---|---|---|
| 12.1.1 | It runs alone at a PC: one USB-C cable for supply and programming, and a network cable for the sound. | decided |
| 12.1.2 | It has a second USB-C port that carries supply and sound together, for a PC or a phone. | decided |
| 12.1.3 | It can take the array's place in the camera, with the same cable. | decided |
| 12.1.4 | A camera looks through a hole of 18 to 20 mm in its middle. The first boards carry two types of microphone and two sizes of sound hole, half and half, to choose between them. | decided |
| 12.1.5 | It locates sources with a spot of 12 degrees at 20 kHz and 6 at 40 kHz, the strongest ghost 10 dB down up to 60 kHz. | proposed |
| 12.1.6 | A phone can lie flat on the side with the parts, its camera over the hole. | proposed |
| 12.1.7 | Fed by a phone, it draws no more than 0.5 A at 5 V. | proposed |
| 12.1.8 | It can also be fed from a quiet laboratory supply, and survives 12 V or reversed wires there. | proposed |

### 12.2 Every board alone

| No. | Requirement | State |
|---|---|---|
| 12.2.1 | Each microphone board runs alone at a PC, without the carrier. | decided |
| 12.2.2 | All its sources may be plugged in at once, in any order. **No board ever feeds a neighbour backwards**, and none is damaged by a neighbour that is off. | proposed |
| 12.2.3 | A board can always be programmed again from outside, whatever its memory holds, and in the closed camera too. | proposed |
| 12.2.4 | A failure of one voltage converter damages nothing behind it. | proposed |
| 12.2.5 | The array has 208 places and is one design for builds of 64, 96, 128 and 208 microphones. | decided |
| 12.2.6 | One faulty microphone does not stop the others; its loss is reported. | proposed |
| 12.2.7 | The carrier accepts a computer module that can be bought, and later one of our own, in the same socket. | decided |
| 12.2.8 | The key board works at any PC as an ordinary USB keyboard. | proposed |

## 13. Cost

Costs are counted at international prices, without import tax and shipping (decided).

| No. | Aim | State |
|---|---|---|
| 13.1 | One camera with 128 microphones: about USD 1,050; with 208 about 1,100. This was estimated on 2026-12-24, before the milled case and the present boards. | open |
| 13.2 | One small board: about USD 125, in an order of five. | proposed |
| 13.3 | Where two ways are equal, the one with cheaper and better available parts is taken. | proposed |

## 14. Open questions

1. **How weak a sound do the microphones hear above 20 kHz, and do they hear anything useful from 80 to 100 kHz?** Nobody knows; no maker says. Requirements
   3.1, 3.5 and 3.6 hang on it. The small board answers it.
2. **The case and its weight.** The layout is decided (section 15), its model is being made. About 1.6 kg are expected, the reference weighs 1.5 kg; about
   1.8 kg is probably acceptable.
3. **Full band live, on the camera's own computer.** For tests and demonstrations the boards run at a laptop, which can do it. What the camera needs is decided
   when its computer is at hand.
4. **Controls on two grips.** What there is, is provisional; it will be worked out later.
5. **Hole and microphone.** Both holes (0.6 and 0.8 mm) and both types of microphone are compared on one small board, half and half, before the array is
   ordered. The thickness stays 1.0 mm everywhere: another one would be an order of its own.
6. Time from the power key to a live picture (6.8): 6 to 12 s are guessed.
7. Should it stand at all (7.5)?
8. **Cost.** No limit is set; lower is better, within physics and the market. The sum has to be made anew with the milled case and the present boards (13.1).
9. Phones with the small board: if it becomes a product, a board in a box with brackets for a few popular phones. Not before the board has run.
10. Must absolute levels in dB SPL be right, and how well? It needs a reference microphone of some USD 1,500 to 1,900 with its equipment. Cannot be
    answered yet.
11. **How warm may the air be?** 0 to 60 °C are wished for (9.1). By calculation the batteries reach their limit of 60 °C at about 46 °C of air in typical use and 41 at full load (3D calculation).
    Accept about 0 to 40 °C, save power when it is hot, or use other batteries?

## 15. Decisions

| Date | Decision | Reason |
|---|---|---|
| 2026-12-24 | Match the CRY8124; give way where a part is rare or dear | A known instrument is a clear aim |
| 2026-12-24 | Hand-held from the first version | A laptop on a cable is not the instrument that is wanted |
| 2026-12-24 | CERN-OHL-S-2.0 for hardware and gateware, MIT for software | Changes to the hardware stay open; the software can be used freely |
| 2026-12-24 | A live band of about 10 kHz is enough; wider if a good method exists | The computer decides the rest |
| 2026-12-24 | One array board with 208 places, 128 fitted first | One design for all builds, at less cost and risk for the first |
| 2026-12-24 | Mainline kernel; plain Linux with one full-screen app, not Android | Upkeep over years. The engine does not know the screen, so this can be reversed |
| 2026-12-24 | Physical controls first, touch as an extra | Gloves, bad light, one hand on the grip |
| 2026-12-24 | Phones get a web page over the camera's own Wi-Fi, no app | Nothing to install, no foreign network |
| 2026-12-24 | The key layout stays as it is for now | It is good enough to go on |
| 2026-12-24 | Nothing is ordered until the design is complete | One order instead of many |
| 2026-12-26 | Two camcorder batteries inside the camera, no tool pack at the grip's foot | The pack made the camera almost stand, and fall; these batteries are sold nearly everywhere |
| 2026-12-26 | The computer is a module in a socket: first a bought one, later our own | Availability at a reasonable cost |
| 2026-12-26 | One flat cable joins array and carrier | Less depth, nothing to crimp |
| 2026-12-26 | Costs without import tax and shipping | They differ from country to country |
| 2026-12-27 | The RK3588 is settled for the carrier without waiting for a trial | With the closed driver the load should fit; an open one that is fast enough is preferred |
| 2026-12-30 | The FPGA stays on each microphone board, and each board runs alone at a PC | Boards can be tested and used one by one |
| 2026-12-31 | The small board has two USB-C ports, the array's plug, a hole of 20 mm, and its microphones on a circle of 80 mm | It serves as test board, as a product, and in the camera |
| 2026-12-31 | The body is milled aluminium in two halves with two side grips; no fan, no vents | Flat, stiff, and it carries the heat away |
| 2026-12-31 | 0 to 60 °C to begin with | The users will say what they need |
| 2026-12-31 | Standing firmly or not at all, never barely | A camera that seems to stand falls |
| 2026-12-31 | Tests and demonstrations run at a laptop | The camera's computer need not be settled for them |
| 2026-12-31 | Two holes and two microphone types on one small board, one thickness | One order answers both questions |
| 2026-12-31 | Case in three layers: front piece of plastic with the microphone board, core of aluminium, back piece of plastic with the controls | One simple milled part; the front comes off as a whole |
| 2026-12-31 | The video camera is a small head on the core, on a flat cable | Thinner by 10 mm than with a USB camera, and firmly in place |
| 2026-12-31 | The batteries lie at the bottom behind the core, with doors at the sides | Hands get the whole height; batteries can be changed on a table or tripod |
| 2026-12-31 | The microphone board becomes a rectangle of about 150 x 150 mm; a trial placement holds | The camera gets 40 mm lower |
| 2027-01-01 | The front of the case is one surface; the microphone field does not stick forward | It looked stuck on |
| 2027-01-01 | The case is a rugged field tool: flat facets and guards, no smooth consumer look | It is used in the field, with gloves, and it falls |
| 2027-01-01 | The camera head sits behind the core and looks through it; the microphone board lies close to the core | About 6 mm thinner, and the core's front stays flat: milled from behind alone |
| 2027-01-01 | Each battery lies in a closed plastic well of its own, apart from the inside; the core is cut out round it | Water at a door does no harm; (the 5 K cooler batteries we expected did not hold in the 3D calculation) |
| 2027-01-01 | All aluminium outside is anodised | Wear, looks, and 3 K cooler batteries than with bare metal |
