#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Design the two decimation filters, write their tables to ../coef/ and report the response.

Needs numpy. The tables are committed, so building the gateware does not need this script.

Stage 1: 48 taps on the 1-bit PDM stream (4.8 or 3.84 MHz), decimates to 480 kS/s.
Stage 2: 48 taps, symmetric, decimates to 240 kS/s and undoes the droop of stage 1.
"""
from pathlib import Path

import numpy as np

COEF = Path(__file__).resolve().parent.parent / "coef"
TAPS = 48
FS_MID, FS_OUT, F_PASS = 480e3, 240e3, 100e3
RATES = (4.8e6, 3.84e6)          # index = the PDM rate bit
S1_GAIN, S1_SHIFT = 17, 2        # table sum is 2**17; the sum of the lookups is shifted by 2
S2_FRAC = 17                     # stage 2 coefficients are Q1.17


def response(h, f, fs):
    """Magnitude of the FIR h at frequencies f."""
    n = np.arange(len(h)) - (len(h) - 1) / 2
    return np.abs(np.cos(2 * np.pi * np.outer(f, n) / fs) @ h)


def fit(f, fs, want, weight, rounds=60):
    """Linear-phase FIR of TAPS (even) taps: weighted least squares, then Lawson to even the error."""
    basis = 2 * np.cos(2 * np.pi * np.outer(f, np.arange(TAPS // 2) + 0.5) / fs)
    lawson = np.ones_like(f)
    best = None
    for _ in range(rounds):
        w = np.sqrt(weight**2 * lawson)
        half = np.linalg.lstsq(basis * w[:, None], want * w, rcond=None)[0]
        err = np.abs(basis @ half - want) * weight
        if best is None or err.max() < best[0]:
            best = (err.max(), half)
        lawson *= np.sqrt(err / err.max() + 1e-9)
        lawson /= lawson.sum() / len(f)
    half = best[1]
    return np.concatenate([half[::-1], half])


def design_s1(fs):
    """Stop only what folds into the pass band after both stages: k * 480 kHz +- 100 kHz."""
    f_pass = np.linspace(0, F_PASS, 100)
    f_stop = np.concatenate([np.linspace(k * FS_MID - F_PASS, k * FS_MID + F_PASS, 160)
                             for k in range(1, int(fs / 2 / FS_MID) + 2)])
    f_stop = f_stop[f_stop <= fs / 2]
    f = np.concatenate([f_pass, f_stop])
    want = np.concatenate([np.ones_like(f_pass), np.zeros_like(f_stop)])
    # The pass band only has to stay smooth: stage 2 corrects it.
    weight = np.concatenate([np.full(f_pass.shape, 0.01), np.ones_like(f_stop)])
    h = fit(f, fs, want, weight)
    q = np.round(h / h.sum() * 2**S1_GAIN).astype(int)
    q[TAPS // 2 - 1: TAPS // 2 + 1] += (2**S1_GAIN - q.sum()) // 2
    assert np.abs(q).sum() < 2**(S1_GAIN + 1), "stage 1 output could overflow 17 bits"
    return q


def design_s2(h1, fs):
    f_pass = np.linspace(0, F_PASS, 400)
    f_stop = np.linspace(FS_OUT - F_PASS, FS_MID / 2, 400)
    f = np.concatenate([f_pass, f_stop])
    droop = response(h1, f_pass, fs) / h1.sum()
    want = np.concatenate([1 / droop, np.zeros_like(f_stop)])
    weight = np.concatenate([np.ones_like(f_pass), np.full(f_stop.shape, 8.0)])
    h = fit(f, FS_MID, want, weight)
    q = np.round(h * 2**S2_FRAC).astype(int)
    assert np.abs(q).max() < 2**17
    return q


def total(h1, h2, f, fs):
    """Gain of the whole chain for an input tone at f: full-scale PDM in to full-scale PCM out."""
    return response(h1, f, fs) * response(h2, f, FS_MID) / 2**(S1_GAIN + S2_FRAC)


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-12))


def alias_rejection(h1, h2, fs):
    """Worst gain of any input frequency that lands in 0..100 kHz without belonging there."""
    f = np.arange(0, fs / 2, 100.0)
    folded = np.abs(f - FS_OUT * np.round(f / FS_OUT))
    bad = (folded <= F_PASS) & (f > FS_OUT / 2)
    g = total(h1, h2, f[bad], fs)
    return db(g.max()), f[bad][g.argmax()]


def alias_at(h1, h2, fs, out):
    """Gain of the strongest input frequency that lands on `out`, relative to a wanted tone there."""
    f = np.arange(1, int(fs / 2 / FS_OUT) + 2) * FS_OUT
    f = np.concatenate([f - out, f + out])
    f = f[f <= fs / 2]
    g = total(h1, h2, f, fs)
    return db(g.max() / total(h1, h2, np.array([out]), fs)[0]), f[g.argmax()]


def tables():
    """[(h1, h2)] per rate."""
    out = []
    for fs in RATES:
        h1 = design_s1(fs)
        out.append((h1, design_s2(h1, fs)))
    return out


def write_hex(path, values):
    path.write_text("".join(f"{v & 0x3ffff:05x}\n" for v in values))


def main():
    COEF.mkdir(exist_ok=True)
    tabs = tables()
    for j in range(TAPS // 8):
        # entry = sum of +-h over taps 8j..8j+7; address bit b is the sample of age 8j+b
        rom = [int(sum(h1[8 * j + b] * (1 if a >> b & 1 else -1) for b in range(8)))
               for h1, _ in tabs for a in range(256)]
        assert max(map(abs, rom)) < 2**17
        write_hex(COEF / f"s1_rom{j}.hex", rom)
    # address {rate, m}: coefficient of the taps of age 2m and 47-2m (equal by symmetry)
    write_hex(COEF / "s2_coef.hex",
              [int(h2[2 * m]) if m < TAPS // 2 else 0 for _, h2 in tabs for m in range(32)])

    for fs, (h1, h2) in zip(RATES, tabs):
        f = np.arange(0, F_PASS + 1, 100.0)
        g = db(total(h1, h2, f, fs))
        print(f"PDM {fs / 1e6} MHz")
        print("  stage 1 droop alone at 40/80/100 kHz, dB:",
              " ".join(f"{x:.2f}" for x in db(response(h1, np.array([40e3, 80e3, 100e3]), fs) / h1.sum())))
        print(f"  DC gain: {db(total(h1, h2, np.array([0.0]), fs)[0]):+.4f} dB")
        print("  whole chain at 40/80/100 kHz, dB:",
              " ".join(f"{g[int(x / 100)]:+.4f}" for x in (40e3, 80e3, 100e3)))
        print(f"  pass band 0..100 kHz: {g.min():+.4f} .. {g.max():+.4f} dB")
        rej, at = alias_rejection(h1, h2, fs)
        print(f"  alias into 0..100 kHz: {rej:.1f} dB (input at {at / 1e3:.1f} kHz)")
        for x in (40e3, 80e3, 100e3):
            a, at = alias_at(h1, h2, fs, x)
            print(f"  alias landing on {x / 1e3:.0f} kHz: {a:.1f} dB (from {at / 1e3:.0f} kHz)")
        print(f"  group delay: {((TAPS - 1) / 2 / fs + (TAPS - 1) / 2 / FS_MID) * 1e6:.2f} us")


if __name__ == "__main__":
    main()
