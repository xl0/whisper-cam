#!/usr/bin/env python3
"""Which mixing products |m*fa - n*fb| of two converters can land in 0-100 kHz, over tolerance.

Order = m + n; low orders are the strong ones. The module's own converters are not included: their
frequencies are not known. Also against the PDM microphone clock (4.8 or 3.84 MHz, crystal
accurate), whose difference products reach the mics through their supply.
"""
import itertools

BAND, TOL, F22, ORDER = 100.0, 0.10, 2400.0, 8


def hits(fa, fb, order=ORDER, tb=TOL, ta=TOL):
    """[(m+n, m, n, lowest, highest)] of the products that can fall in the band, kHz."""
    out = []
    for m, n in itertools.product(range(1, order), repeat=2):
        if m + n > order:
            continue
        lo = m * fa * (1 - ta) - n * fb * (1 + tb)
        hi = m * fa * (1 + ta) - n * fb * (1 - tb)
        low = 0.0 if lo <= 0 <= hi else min(abs(lo), abs(hi))
        if low <= BAND:
            out.append((m + n, m, n, low, max(abs(lo), abs(hi))))
    return sorted(out)


if __name__ == "__main__":
    lock, tol = 64000 / 70, 0.01         # the MCU's 16 MHz oscillator x 4 / 70, +-1 %
    print(f"VM, 5 V and Wi-Fi locked to {lock:.0f} kHz +-1 %: no products among them. Against the 2.2 V converter, "
          f"{F22:.0f} kHz +-10 %, and the mic clock, up to order {ORDER}:")
    for name, fb, tb in (("2V2", F22, TOL), ("4800", 4800.0, 0.0), ("3840", 3840.0, 0.0)):
        h = hits(lock, fb, tb=tb, ta=tol)
        print(f"  {name}: " + (", ".join(f"{m}x{lock:.0f}-{n}x{fb:.0f} from {low:.0f} kHz" for _, m, n, low, _ in h) or "none"))
    for clk in (4800.0, 3840.0):
        print(f"  2V2 against {clk:.0f}: " + ", ".join(f"{m}x{F22:.0f}-{n}x{clk:.0f}" for _, m, n, *_ in hits(F22, clk, tb=0.0)))
    print("Not locked (no program, both RT 51.1 k): 1 x VM - 1 x 5V anywhere from 0")
