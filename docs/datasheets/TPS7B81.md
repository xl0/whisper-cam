# TPS7B8133: 40 V, 150 mA, 2.7 uA LDO, 3.3 V, WSON-6 2 x 2

Always-on supply of the microcontroller, from the pack or USB through diodes (`../boards/power.md` 5).

Source: `TPS7B81-ind.pdf`, TI SBVS402 (Apr 2020), https://www.ti.com/lit/ds/symlink/tps7b81.pdf
sha256 1b9ed5ea20bcd6ea7b3cad05db6a8231a8a0589d4d74aa1e7e3954b94acf672f.

## Pins (DRV)

1 IN, 2 EN, 3 and 4 GND, 5 do not connect (ground or open), 6 OUT.

## What the design relies on

- IN 3-40 V, 45 V for 200 ms (the input TVS clamps about 39 V).
- IQ 2.7 uA typ, 4.5 max at light load. Stable with 1-200 uF out.

## Limits leaned on (PDF page)

IN 45 V for 200 ms (p.4); IQ (p.5).

## Supply (2026-12-24)

- TPS7B8133DRVR, LCSC C2876250: **182 in stock**, $1.31 (1). Other package: TPS7B8133DGNR,
  C2861004.

## Not checked

- Start-up through the diodes from a slowly rising input.
