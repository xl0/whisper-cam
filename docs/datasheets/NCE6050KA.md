# NCE6050KA: 60 V N-channel MOSFET, and BZT52C15, its gate clamp

Used in the DeWalt dock's cell guard (`../boards/power.md` 4). LCSC C96013 and C19077412.
Sources, from LCSC's datasheet links, 2026-12-24: `NCE6050KA.pdf`, sha256
b529cfff3ca175a0451ee3571f681ce3eadb6bac2369305f8b9660b50b31a778; `BZT52C15.pdf`, sha256
6c66d1a4354d67a86200f0764e0b71641731b67985e0618cf7cd05147392799a.

| NCE6050KA | Value |
|---|---|
| Drain to source, maximum | 60 V |
| **Gate to source, maximum** | **±20 V** |
| Gate threshold, 250 uA | 1.4 / 1.9 / 2.5 V |
| On resistance at 10 V, 20 A | 14 typ, 20 max mOhm |

| BZT52C15 | Value |
|---|---|
| Zener voltage at 5 mA | 14.25 / 15 / 15.75 V |
| Power | 350 mW |

- Two zeners back to back clamp at 15.75 V plus one diode drop, about 16.5 V: under the gate's 20 V.
- The protector's `DSG` drives 11-14 V: below the clamp, so it does not load it.
