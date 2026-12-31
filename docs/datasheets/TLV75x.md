# TLV757P (1 A, fixed) and TLV758P (500 mA, adjustable) LDOs

The array board's 2.5 and 1.1 V; its 3.3 V until 2026-12-31, now [LD39100](LD39100.md) (`../boards/power.md` 2). Not for the microphones.

Sources: `TLV757P.pdf`, TI SBVS322C (rev. Mar 2024),
https://www.ti.com/lit/ds/symlink/tlv757p.pdf
sha256 88996005b5d6a27de74b1248d571c2e468b2a68438b104b9c824e37a1c9d383b;
`TLV758P.pdf`, TI SBVS351D (rev. Oct 2023), https://www.ti.com/lit/ds/symlink/tlv758p.pdf
sha256 bd4cc8d8930a54037b4cef32bc8ec3cea63f64eb4fa159e028d892b1d9160fbe.

## Parts

| Ours | Family | Pins |
|---|---|---|
| TLV75801PDRVR, 1.1 V | TLV758P | WSON-6: 1 OUT, 2 FB, 3 GND, 4 EN, 5 do not connect, 6 IN, pad |
| TLV75725PDBVR, 2.5 V | TLV757P | SOT23-5: 1 IN, 2 GND, 3 EN, 4 NC, 5 OUT |
| TLV75733PDYDR, 3.3 V, no longer used | TLV757P | the same with a thermal pad (DYD) |

## What the design relies on

- IN 1.5-5.5 V recommended, 6 V absolute.
- TLV758P: FB 0.55 V; dropout at 500 mA for 1.0-1.2 V out: 420 mV typ, 570 max; EN high 1.0 V.
- Start-up about 0.5 ms.
- RthJA, C/W: TLV757P DYD 60-93, DBV 101-231 (maker's test board to standard board).

## Limits leaned on (PDF page)

IN abs max: TLV757P 6.0 V, TLV758P 6.5 V (p.4 of each).

## Supply (2026-12-24)

- C2876308 (TLV75801PDRVR): 290 in stock, $0.30. C2872563: 750, $0.23. C22399950: 13690, $0.30.

## Not checked

- Output capacitor derating, temperatures on our board.
