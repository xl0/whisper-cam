#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""What to do with the camera's own noise (README, "The camera's own noise"): leave its bins out, take the
part common to all microphones away, take a learned pattern away, or subtract a learned covariance matrix.
numpy only, no engine: snapshots drawn per bin, level map with the diagonal removed, 30-60 kHz.

    own.py            prints, per method, the loudest false source in a quiet place and what real ones read
"""
import numpy as np

import sim

BIN, K, MICS, MAPS = 468.75, 20, 208, 10
bins = np.arange(64, 129)
f = bins * BIN
p = sim.positions(sim.layout(MICS), MICS)
rng = np.random.default_rng(1)
NOISE = 10 ** (-60 / 10) / 256                 # of one microphone, per bin: -60 dBFS up to 120 kHz
# the camera's own lines: Hz, dBFS; the Hann window spreads each over four bins
LINES = [(32700, -65), (43600, -65), (51200, -45), (54500, -65)]


def hann(d):                                   # power of a tone d bins away, all bins adding up to 1
    d = np.where(np.abs(np.abs(d) - 1) < 1e-6, d + 1e-5, d)
    return (np.sinc(d) / (1 - d ** 2)) ** 2 / 1.5


own = sum(10 ** (l / 10) * hann(bins - hz / BIN) for hz, l in LINES)
out = own > NOISE / 10                         # what learning finds: the bins where they matter


def wave(u):
    return np.exp(2j * np.pi * f[:, None] / sim.C * (p @ u))          # bins, mics


def pattern(db, rad, base=1):
    """The coupling into each microphone: base, off by so much rms."""
    a, b = rng.standard_normal((2, MICS))
    return base * 10 ** (a * db / 20) * np.exp(1j * b * rad)


def draw(shape):
    return (rng.standard_normal(shape) + 1j * rng.standard_normal(shape)) / np.sqrt(2)


def snapshots(g, sources, gain=1):
    """(bins, mics, K): own noise by pattern g, sources (direction, power per bin), microphone noise."""
    x = np.sqrt(NOISE) * draw((len(bins), MICS, K))
    x += (np.sqrt(own * gain)[:, None] * g)[:, :, None] * draw((len(bins), 1, K))
    for u, power in sources:
        x += (np.sqrt(power)[:, None] * wave(u))[:, :, None] * draw((len(bins), 1, K))
    return x.astype(np.complex64)


def away(x, v):                                # the part along v taken away
    v = v / np.linalg.norm(v)
    return x - v[:, None] * np.einsum("m,bmk->bk", v.conj(), x)[:, None]


grid = np.stack(np.meshgrid(np.linspace(-.73, .73, 37), np.linspace(-.61, .61, 31)), -1).reshape(-1, 2)
steer = np.exp(2j * np.pi * f[:, None, None] / sim.C * (grid @ p.T)).astype(np.complex64)   # bins, directions, mics


def level(x, learned, a):
    """Level map at the steering vectors a (bins, directions, mics), diagonal removed, added over the bins."""
    n = MICS
    total = (np.abs(a.conj() @ x) ** 2).sum(2) / K - ((np.abs(x) ** 2).sum((1, 2)) / K)[:, None]
    if learned is not None:                    # covariance: power times pattern, its diagonal removed too
        total = total - own[:, None] * (np.abs(a.conj() @ learned) ** 2 - np.linalg.norm(learned) ** 2)
    return total / (n * (n - 1))


METHODS = {
    "nothing": lambda x, g, a: level(x, None, a).sum(0),
    "left out": lambda x, g, a: level(x, None, a)[~out].sum(0),
    "common part taken away": lambda x, g, a: level(np.where(out[:, None, None], away(x, np.ones(MICS)), x), None, a).sum(0),
    "learned pattern taken away": lambda x, g, a: level(np.where(out[:, None, None], away(x, g), x), None, a).sum(0),
    "learned covariance subtracted": lambda x, g, a: level(x, g, a).sum(0),
}


def db(v):
    return 10 * np.log10(np.maximum(v, 1e-20))


def main():
    flat = np.full(len(bins), 10 ** (-75 / 10) / len(bins))
    tone = 10 ** (-65 / 10) * hann(bins - 51200 / BIN)
    side, ahead = sim.direction(20, 0), sim.direction(0, 0)
    bare = 9 * np.sqrt(2 * len(bins) / (MICS * (MICS - 1) * K)) * NOISE
    print(f"{out.sum()} of {len(bins)} bins hold own noise; the list's threshold without any: {db(bare):.0f} dBFS\n")
    print(f"{'':48s}| false | 20 deg off, real: | straight ahead,\n"
          f"{'drift since learning; method':48s}| dBFS  | noise -75 tone -65 | real noise -75")
    for drift in ((0, 0), (0.2, 0.02), (0.5, 0.05), (1, 0.1)):
        rows = {m: [] for m in METHODS}
        for _ in range(MAPS):
            g = pattern(1, 0.1)
            now = pattern(*drift, g)
            gain = 10 ** (rng.standard_normal() * drift[0] / 10)
            quiet = snapshots(now, [], gain)
            scenes = [(snapshots(now, [(u, power)], gain), wave(u)[:, None]) for u, power in
                      ((side, flat), (side, tone), (ahead, flat))]
            for m, method in METHODS.items():
                rows[m].append([method(quiet, g, steer).max()] + [method(x, g, a)[0] for x, a in scenes])
        for m, r in rows.items():
            v = db(np.mean(r, 0))
            print(f"{f'{drift[0]} dB, {drift[1]} rad; {m}':48s}| {v[0]:5.0f} | {v[1]:8.1f}  {v[2]:8.1f} | {v[3]:8.1f}")
        print()


if __name__ == "__main__":
    main()
