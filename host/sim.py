#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Simulated array: write what the gateware would send for a scene, as a recording (.wcr = the UDP
payloads back to back, format in ../gateware/README.md). Send it with `wcam play`. Needs numpy.

    sim.py out.wcr --source tone,30,-15,2,-30,40000 --source noise,-20,10,inf,-35,20000,60000

A source is TYPE,AZ,EL,DIST,LEVEL,F1[,F2]: tone, noise (flat band F1-F2) or burst (noise, 100 ms
in every 250); AZ, EL in degrees as the camera sees them (ux = sin AZ, uy = sin EL); DIST from the
array's centre in m or inf; LEVEL rms in dB re int16 full scale, at the array's centre.
The recording is periodic, so that it can be repeated without a seam.

A surface is AXIS=POS[,LOSS[,AXIS=LO:HI[,AXIS=LO:HI]]], a plane across axis x (right), y (up) or z
(ahead), POS m from the array's centre; LOSS in dB per reflection (default 1), a number or
F:DB/F:DB..., F in kHz, interpolated; the ranges make it a plate. Every source with a finite DIST
then also arrives from its mirror images (--order: reflections in a row), weaker by the longer path,
air absorption (ISO 9613-1, 20 C, 50 % RH) over the extra length, and the loss. Specular only: no
diffraction at edges, no scattering, nothing in the way of anything. Levels stay those of the
direct sound.

    sim.py out.wcr --source noise,10,0,3,-30,25000,60000 --surface x=1,1 --surface y=-1.2,2 --order 2

The camera's own noise is TYPE,PATH,LEVEL,F1[,F2]: PATH "supply" puts it into all microphones alike, but
for a spread of 1 dB and 0.1 rad rms (--own-spread) that no calibration knows; X:Y:Z (m from the array's
centre, Z < 0 behind it) is a place it sounds from, freely: nothing of the case is modelled. With --turn
the camera swings during the recording, by so many degrees to both sides and half that up and down: sources
at DIST inf move, its own noise does not.

    sim.py out.wcr --seconds 4 --own tone,supply,-50,51200 --source tone,0,0,inf,-50,40000 --turn 30
"""
import argparse
import csv
import struct
from pathlib import Path

import numpy as np

FS, C, HALF_PDM = 240_000, 343.0, 0.5 / 4.8e6
HEADER = struct.Struct("<2sBBHHIIHHHHH")


def layout(mics):
    """The file with the positions of a board of so many microphones."""
    return Path(__file__).resolve().parent.parent / f"docs/array-{32 if mics == 32 else 208}.csv"


def positions(path, mics):
    """(mics, 2) in m, in channel order, x to the camera's right (the CSV is the front view, its header
    names the columns: x_mm, y_mm, line, select, and fit where a board has partial builds).
    Channel = 2 * rank of the line among the fitted lines, + 1 for the microphone with SELECT low."""
    fitted = {}
    with open(path) as f:
        for row in csv.DictReader(line for line in f if line[0] != "#"):
            if int(row.get("fit", 0)) <= mics:
                fitted[int(row["line"]), 1 - int(row["select"])] = (-float(row["x_mm"]) * 1e-3, float(row["y_mm"]) * 1e-3)
    p = np.array([fitted[k] for k in sorted(fitted)])
    assert len(p) == mics, f"{path} has {len(p)} microphones for a build of {mics}"
    assert all((line, 1 - side) in fitted for line, side in fitted), "a line is not whole"
    return p


def direction(az, el):
    return np.array([np.sin(np.radians(az)), np.sin(np.radians(el))])


def surface(text):
    """A --surface option: (axis 0-2, position, (kHz, dB) of the loss, {axis: (lo, hi)})."""
    plane, *rest = text.split(",")
    axis, pos = plane.split("=")
    loss = rest[0] if rest else "1"
    pairs = [t.split(":") for t in loss.split("/")] if ":" in loss else [(0, loss)]
    bounds = {"xyz".index(a): tuple(map(float, r.split(":"))) for a, r in (t.split("=") for t in rest[1:])}
    return "xyz".index(axis), float(pos), np.array(pairs, float).T, bounds


def images(s, surfaces, order=1):
    """Mirror images of a source at s (m) that the array's centre sees: [(position, surfaces hit)]."""
    def mirror(x, plane):
        y = x.copy()
        y[plane[0]] = 2 * plane[1] - y[plane[0]]
        return y

    def seen(chain):
        """Position of the image after reflecting in chain's surfaces in turn, or None."""
        stack = [s]
        for plane in chain:
            stack.append(mirror(stack[-1], plane))
        at = np.zeros(3)
        for plane, image in zip(reversed(chain), reversed(stack[1:])):   # walk the ray back
            axis, pos, _, bounds = plane
            step = image[axis] - at[axis]
            t = (pos - at[axis]) / step if step else -1
            if not 1e-9 < t < 1 - 1e-9:
                return None
            at = at + t * (image - at)
            if any(not lo <= at[i] <= hi for i, (lo, hi) in bounds.items()):
                return None
        return stack[-1]

    found, chains = [], [[]]
    for _ in range(order):
        chains = [c + [w] for c in chains for w in surfaces if not c or w is not c[-1]]
        for c in chains:
            image = seen(c)
            # in a corner both orders of two surfaces give the same image; one of them is seen
            if image is not None and not any(np.allclose(image, x) for x, _ in found):
                found.append((image, c))
    return found


def air(f):
    """Absorption of air in dB/m, ISO 9613-1 at 20 C, 50 % relative humidity, 1 atm."""
    h = 50 * 10 ** (-6.8346 * (273.16 / 293.15) ** 1.261 + 4.6151)
    o, n = 24 + 4.04e4 * h * (0.02 + h) / (0.391 + h), 9 + 280 * h
    return 8.686 * f ** 2 * (1.84e-11 + 0.01275 * np.exp(-2239.1 / 293.15) / (o + f ** 2 / o)
                             + 0.1068 * np.exp(-3352 / 293.15) / (n + f ** 2 / n))


def arrivals(p, f, az, el, dist, surfaces=(), order=1):
    """(mics, freqs): a source's spectrum at the mics, relative to that of its direct sound at the
    array's centre."""
    u = direction(az, el)

    def wave(delay, amp):
        return amp[:, None] * np.exp(-2j * np.pi * f[None, :] * delay[:, None])

    if np.isinf(dist):
        return wave(-(p @ u) / C, np.ones(len(p)))
    mics = np.c_[p, np.zeros(len(p))]
    s = dist * np.array([*u, np.sqrt(1 - u @ u)])
    r = np.linalg.norm(s - mics, axis=1)
    out = wave((r - dist) / C, dist / r)
    for image, hit in images(s, surfaces, order):
        r = np.linalg.norm(image - mics, axis=1)
        loss = sum(np.interp(f / 1e3, *w[2]) for w in hit) + air(f) * (np.linalg.norm(image) - dist)
        out += wave((r - dist) / C, dist / r) * 10 ** (-loss / 20)
    return out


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


def turning(p, x, az, el, turn):
    """(mics, samples): x from a far direction while the camera swings by +-turn degrees and back, once."""
    n, up = len(x), 8
    fine = np.fft.irfft(np.fft.rfft(x), n * up) * up
    t = 2 * np.pi * np.arange(n) / n
    yaw, pitch = np.radians(turn) * np.sin(t), np.radians(turn / 2) * np.sin(2 * t)
    ux, uy = direction(az, el)
    uz = np.sqrt(max(1 - ux * ux - uy * uy, 0))
    vx, vz = ux * np.cos(yaw) - uz * np.sin(yaw), ux * np.sin(yaw) + uz * np.cos(yaw)
    vy = uy * np.cos(pitch) - vz * np.sin(pitch)
    out = np.empty((len(p), n))
    for m, (px, py) in enumerate(p):
        at = (np.arange(n) + (px * vx + py * vy) * FS / C) * up
        i = np.floor(at).astype(int)
        out[m] = fine[i % (n * up)] * (i + 1 - at) + fine[(i + 1) % (n * up)] * (at - i)
    return out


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
    ap.add_argument("--surface", action="append", default=[], help="AXIS=POS[,LOSS[,AXIS=LO:HI,...]]")
    ap.add_argument("--order", type=int, default=1, help="reflections in a row")
    ap.add_argument("--mics", type=int, default=208, help="208, 128, 96 or 64 of the array; 32: the small board")
    ap.add_argument("--array", type=Path, help="positions, if not those of docs/")
    ap.add_argument("--seconds", type=float, default=0.5, help="length of the period")
    ap.add_argument("--noise", type=float, default=-60, help="each microphone's own, dBFS rms over 0-120 kHz")
    ap.add_argument("--diffuse", type=float, help="sound from all around, dBFS rms at each microphone")
    ap.add_argument("--own", action="append", default=[], help="TYPE,PATH,LEVEL,F1[,F2], the camera's own noise")
    ap.add_argument("--own-spread", type=float, nargs=2, default=(1, 0.1), help="dB and rad rms, of PATH supply")
    ap.add_argument("--turn", type=float, default=0, help="degrees, swing of the camera; needs DIST inf")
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
    p = positions(args.array or layout(n_mics), n_mics)
    f = np.fft.rfftfreq(n, 1 / FS)

    spec = np.zeros((n_mics, len(f)), complex)
    for text in args.source:
        kind, az, el, dist, level, f1, *f2 = text.split(",")
        x = signal(kind, float(level), float(f1), float(f2[0]) if f2 else None, n, rng)
        if args.turn:
            assert np.isinf(float(dist)) and not args.surface, "--turn: far sources only, no surfaces"
            spec += np.fft.rfft(turning(p, x, float(az), float(el), args.turn), axis=1)
            continue
        spec += arrivals(p, f, float(az), float(el), float(dist), [surface(t) for t in args.surface],
                         args.order) * np.fft.rfft(x)
    if args.diffuse is not None:
        spec += diffuse(p, f, args.diffuse, n, rng)
    gain = 10 ** (rng.uniform(-1, 1, n_mics) * args.gain_spread / 20)
    phase = rng.standard_normal(n_mics) * args.phase_spread
    spec *= (gain * np.exp(1j * phase))[:, None]
    own = np.random.default_rng(args.seed + 1000)     # its own stream: scenes without it stay as they were
    for text in args.own:
        kind, path, level, f1, *f2 = text.split(",")
        x = np.fft.rfft(signal(kind, float(level), float(f1), float(f2[0]) if f2 else None, n, own))
        if path == "supply":
            spread = own.standard_normal((2, n_mics)) * np.array(args.own_spread)[:, None]
            spec += (10 ** (spread[0] / 20) * np.exp(1j * spread[1]))[:, None] * x
        else:
            at = np.array(path.split(":"), float)
            r = np.linalg.norm(np.c_[p, np.zeros(n_mics)] - at, axis=1)
            z = np.linalg.norm(at)
            spec += (z / r)[:, None] * np.exp(-2j * np.pi * f * ((r - z) / C)[:, None]) * x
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
