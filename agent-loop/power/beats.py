#!/usr/bin/env python3
"""Which mixing products |m*fa - n*fb| of two converters can land in 0-100 kHz, over tolerance.

Assumes +-10 % on every converter (TPS62933 is specified so at 500 kHz; the TPS54620 +-17 % at 480 kHz; the 2.4 MHz part gives only
a typical value). Order = m + n; low orders are the strong ones. The Q6A's own converters are not
included: their frequencies are not known well enough. Also each converter against the PDM microphone
clock (4.8 or 3.84 MHz, crystal accurate), whose difference products reach the mics through their supply.

    beats.py                 the chosen set (920 and 620 kHz), alternatives, and the best pairs
"""
import itertools

BAND, TOL, F22, ORDER = 100.0, 0.10, 2400.0, 8


def hits(fa, fb, order=ORDER, tb=TOL):
    """[(m+n, m, n, lowest, highest)] of the products that can fall in the band, kHz."""
    out = []
    for m, n in itertools.product(range(1, order), repeat=2):
        if m + n > order:
            continue
        lo = m * fa * (1 - TOL) - n * fb * (1 + tb)
        hi = m * fa * (1 + TOL) - n * fb * (1 - tb)
        low = 0.0 if lo <= 0 <= hi else min(abs(lo), abs(hi))
        if low <= BAND:
            out.append((m + n, m, n, low, max(abs(lo), abs(hi))))
    return sorted(out)


def report(f12, f5):
    print(f"4 V {f12:.0f} kHz, 5 V {f5:.0f} kHz, 2.2 V {F22:.0f} kHz; products up to order {ORDER}:")
    for name, a, b in (("4V/5V", f12, f5), ("4V/2V2", f12, F22), ("5V/2V2", f5, F22)):
        h = hits(a, b)
        print(f"  {name}: " + (", ".join(f"{m}x{a:.0f}-{n}x{b:.0f}" for _, m, n, *_ in h) or "none"))


def mics(f12, f5, order=ORDER):
    for clk in (4800.0, 3840.0):
        for f in (f12, f5, F22):
            h = hits(f, clk, order, tb=0.0)
            print(f"  {f:.0f} kHz x mic clock {clk:.0f}: "
                  + (", ".join(f"{m}x{f:.0f}-{n}x{clk:.0f}" for _, m, n, *_ in h) or "none"))


def score(f12, f5):
    """(lowest order of any in-band product among the three pairs, number at that order)."""
    all_ = [h for a, b in ((f12, f5), (f12, F22), (f5, F22)) for h in hits(a, b)]
    if not all_:
        return (ORDER + 1, 0)
    k = min(h[0] for h in all_)
    return (k, -sum(h[0] == k for h in all_))


if __name__ == "__main__":
    report(920, 620)                     # chosen: 4 V (TPS54620), 5 V
    mics(920, 620)
    report(500, 500)                     # both RT pins open
    cands = range(300, 1401, 10)
    best = sorted(((score(a, b), a, b) for a in cands for b in cands if a < b), reverse=True)
    print("best pairs ((lowest in-band order, -count), slower, faster):", best[:3])
