# Raspberry Pi Camera Module 3 Wide: the camera head

Sources (2026-12-31): drawing `camera-module-3-wide-mechanical-drawing.pdf`, 1 p,
https://datasheets.raspberrypi.com/camera/camera-module-3-wide-mechanical-drawing.pdf
sha256 c5f87a9b48d63857fb3d9c0a3deeec797325c56d198c80bcb77a2062e6925b92;
product brief `camera-module-3-product-brief.pdf`, 7 p, same folder,
sha256 578efcad6337696a29b9c068815a01d63ddcf7beacf584051d61cf1cddeeaf0a.
A simplified STEP model is there too: `camera-module-3-step.zip`.

## Measures (maker's drawing, mm)

| Item | Value |
|---|---|
| Board | 25 x 23.86, 1.12 thick |
| Lens axis | in the middle of the width, **14.4 from the edge opposite the plug** (9.46 from the plug's edge) |
| Holes | four of 2.2, pads 4.75; 2.0 from the sides, at 2.0 and 14.5 from the edge opposite the plug |
| Before the board | sensor block 10.8 x 10.8 up to 4.07; lens 6.95 across up to **8.3** |
| Behind the board | plug, 19.6 wide, 5.71 high, 2.75 deep, flush with the board's edge |
| Whole depth | 12 |
| Field of view | 102 degrees wide, 67 high |

## What the design relies on

- It hangs upside down: plug below, over the slot in the core. The picture is turned by software.
- 3 mm spacers on the core's front: then the lens ends 1.6 mm behind the microphones' plane, and the plug needs no pocket.

## Easy to get wrong

- The lens is not in the middle of the board's height.
- Screwed flat onto the core the lens would end 4.6 mm behind the front, and a hole of 15 mm would cut the corners of the picture.
- Its plug is the 15-way one of 1 mm pitch; the carrier has 22 ways of 0.5 mm: cable "Standard - Mini".
