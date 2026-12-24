#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Simulated array: write what the gateware would send for a scene, as a recording (.wcr = the UDP
payloads back to back, format in ../gateware/README.md). Send it with `wcam play`. Needs numpy.

    sim.py out.wcr --source tone,30,-15,2,-30,40000 --source noise,-20,10,inf,-35,20000,60000

A source is TYPE,AZ,EL,DIST,LEVEL,F1[,F2]: tone, noise (flat band F1-F2) or burst (noise, 100 ms
in every 250); AZ, EL in degrees as the camera sees them (ux = sin AZ, uy = sin EL); DIST from the
array's centre in m or inf; LEVEL rms in dB re int16 full scale, at the array's centre.
The recording is periodic, so that it can be repeated without a seam.
"""
import argparse
import csv
import struct

import numpy as np

FS, C, HALF_PDM = 240_000, 343.0, 0.5 / 4.8e6
HEADER = struct.Struct("<2sBBHHIIHHHHH")


def positions(path, mics):
    """(mics, 2) in m, in channel order, x to the camera's right (the CSV is the front view).
    Channel = 2 * rank of the pair among the fitted pairs + order within the pair."""
    pairs = {}
    with open(path) as f:
        for row in csv.reader(f):
            if row and row[0][0] not in "#x" and int(row[2]) <= mics:
                pairs.setdefault(int(row[3]), []).append((-float(row[0]) * 1e-3, float(row[1]) * 1e-3))
    p = np.array([m for n in sorted(pairs) for m in pairs[n]])
    assert len(p) == mics, f"{path} has no build of {mics}"
    return p


def direction(az, el):
    return np.array([np.sin(np.radians(az)), np.sin(np.radians(el))])


def arrivals(p, f, az, el, dist):
    """(mics, freqs): a source's spectrum at the mics, relative to that at the array's centre."""
    u = direction(az, el)
    if np.isinf(dist):
        delay, amp = -(p @ u) / C, np.ones(len(p))
    else:
        s = dist * np.array([*u, np.sqrt(1 - u @ u)])
        r = np.linalg.norm(s - np.c_[p, np.zeros(len(p))], axis=1)
        delay, amp = (r - dist) / C, dist / r
    return amp[:, None] * np.exp(-2j * np.pi * f[None, :] * delay[:, None])


def signal(kind, level, f1, f2, n, rng):
    """One period, n samples, rms = level dBFS (bursts: while on)."""
    rms = 32768 * 10 ** (level / 20)
    f = np.fft.rfftfreq(n, 1 / FS)
    if kind == "tone":
        k = round(f1 * n / FS)
        return rms * np.sqrt(2) * np.cos(2 * np.pi * k * np.arange(n) / n + rng.uniform(0, 2 * np.pi))
    band = (f >= f1) & (f <= f2)
    x = np.fft.irfft(np.where(band, rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f)), 0), n)
    x *= rms / x.std()
    if kind == "burst":
        t = np.arange(n) / FS % 0.25
        x *= np.clip(np.minimum(t, 0.1 - t) / 2e-3, 0, 1)
    else:
        assert kind == "noise", f"unknown source type {kind}"
    return x


def diffuse(p, f, level, n, rng):
    """(mics, freqs): an isotropic noise field, flat up to 120 kHz. Its coherence between microphones
    a distance d apart is sin(kd)/(kd); one matrix square root per 250 Hz."""
    d = np.linalg.norm(p[:, None] - p[None], axis=2)
    out = np.zeros((len(p), len(f)), complex)
    # irfft of unit complex Gaussians (re, im of variance 1) has variance 4 (len(f) - 1) / n^2
    scale = 32768 * 10 ** (level / 20) * n / (2 * np.sqrt(len(f) - 1))
    for block in np.array_split(np.arange(len(f)), int(FS / 2 / 250)):
        l, v = np.linalg.eigh(np.sinc(2 * f[block].mean() * d / C))
        w = rng.standard_normal((len(p), len(block))) + 1j * rng.standard_normal((len(p), len(block)))
        out[:, block] = scale * (v * np.sqrt(np.maximum(l, 0))) @ w
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--source", action="append", default=[], help="TYPE,AZ,EL,DIST,LEVEL,F1[,F2]")
    ap.add_argument("--mics", type=int, default=208)
    ap.add_argument("--array", default=__file__.rsplit("/", 2)[0] + "/docs/array-208.csv")
    ap.add_argument("--seconds", type=float, default=0.5, help="length of the period")
    ap.add_argument("--noise", type=float, default=-60, help="each microphone's own, dBFS rms over 0-120 kHz")
    ap.add_argument("--diffuse", type=float, help="sound from all around, dBFS rms at each microphone")
    ap.add_argument("--gain-spread", type=float, default=0, help="dB, uniform +-")
    ap.add_argument("--phase-spread", type=float, default=0, help="rad rms, constant over frequency")
    ap.add_argument("--cal-out", help="write the true gains and phases as a calibration file")
    ap.add_argument("--dead", type=int, nargs="*", default=[], help="channels without a microphone")
    ap.add_argument("--swap", nargs="*", default=[], help="A:B, channels exchanged")
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    n_mics = args.mics
    per_packet = (723 - 13) // n_mics
    n = int(round(args.seconds * FS / per_packet)) * per_packet
    p = positions(args.array, n_mics)
    f = np.fft.rfftfreq(n, 1 / FS)

    spec = np.zeros((n_mics, len(f)), complex)
    for text in args.source:
        kind, az, el, dist, level, f1, *f2 = text.split(",")
        x = signal(kind, float(level), float(f1), float(f2[0]) if f2 else None, n, rng)
        spec += arrivals(p, f, float(az), float(el), float(dist)) * np.fft.rfft(x)
    if args.diffuse is not None:
        spec += diffuse(p, f, args.diffuse, n, rng)
    gain = 10 ** (rng.uniform(-1, 1, n_mics) * args.gain_spread / 20)
    phase = rng.standard_normal(n_mics) * args.phase_spread
    spec *= (gain * np.exp(1j * phase))[:, None]
    spec[1::2] *= np.exp(2j * np.pi * f * HALF_PDM)   # odd channels are sampled half a PDM period later
    if args.cal_out:
        with open(args.cal_out, "w") as out:
            out.write("# channel,freq_hz,gain_db,phase_deg: the simulated microphones' response\n")
            for m in range(n_mics):
                out.write(f"{m},1000,{20 * np.log10(gain[m]):.4f},{np.degrees(phase[m]):.4f}\n")

    data = np.empty((n, n_mics), np.int16)
    for m in range(n_mics):
        x = np.fft.irfft(spec[m], n) + rng.standard_normal(n) * 32768 * 10 ** (args.noise / 20)
        data[:, m] = np.clip(np.rint(x), -32768, 32767)
    for a, b in (s.split(":") for s in args.swap):
        data[:, [int(a), int(b)]] = data[:, [int(b), int(a)]]
    bad = set()
    for m in args.dead:          # the line holds the partner's bit; the gateware flags both
        data[:, m] = data[:, m ^ 1]
        bad |= {m, m ^ 1}

    status = {1: n_mics, 3: len(bad)}
    for m in bad:
        status[32 + m // 16] = status.get(32 + m // 16, 0) | 1 << (m % 16)
    with open(args.out, "wb") as out:
        for seq, at in enumerate(range(0, n, per_packet)):
            t, addr = 400 * at, seq % 64
            out.write(HEADER.pack(b"WC", 1, 0, n_mics, per_packet, seq, t & 0xffffffff, t >> 32, 0,
                                  len(bad), addr, status.get(addr, 0)))
            out.write(data[at:at + per_packet].tobytes())
    print(f"{args.out}: {n / FS:.3f} s, {n_mics} channels, {n // per_packet} packets, "
          f"peak sample {np.abs(data).max()}")


if __name__ == "__main__":
    main()
