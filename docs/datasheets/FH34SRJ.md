# FH34SRJ-22S-0.5SH: plug for a flat cable, 22 ways, 0.5 mm

On the carrier, J13, for the camera head (`../boards/carrier.md` 4).

Source: Hirose, FH34SRJ series, 2017.5, https://www.farnell.com/datasheets/2691085.pdf, local `FH34SRJ.pdf`,
sha256 8c821838781eb3a7dbb62e5a5277224b0d20bcd50a0b714617c02ea506abb9bf.

## What the design relies on

- 1.0 mm high, 13 x 3.8 mm. Contacts above **and** below: a cable can be put in either way round, and then its order is mirrored.
- The lock flips up at the back, on the side of the solder contacts.
- Cable 0.3 +-0.03 mm thick at its end, 11.5 mm wide, gold-plated contacts recommended.
- 0.5 A a contact, 70 % of it if all carry current. No bare contacts below: tracks may run under it.
- Land: contacts 0.3 x 0.8 mm; tabs 0.4 x 0.8 mm, 12.1 mm apart inside; 3.3 mm over all. Stencil 0.1 mm.

## Easy to get wrong

- Hirose's contact 1 is at the right, seen from above with the mouth down. Our footprint counts as a Raspberry Pi does for a cable with its
  contacts up: 1 is at the left.

## Supply (2026-12-31, from a list 42 days old)

- FH34SRJ-22S-0.5SH(50), LCSC C2889325: 17,000 in stock, $0.55.
