#!/usr/bin/env python3
"""Self-calibration of the finished array, simulated: complex gain per microphone and frequency,
with a broadband source at K places known only roughly. Behind "Array calibration" in
docs/test-plan.md. numpy only, about 40 s:  python3 agent-loop/calibration/selfcal.py

Model, per frequency bin:  y[i,k] = g[i] s[k] exp(-j w r[i,k]/c) / r[i,k]  + echoes + noise.
y is what the principal eigenvector of the cross-spectral matrix gives at source place k.
Unknown: g per bin, s per bin and place, the K places (shared by all bins), c. Divided by the
spreading model, y is rank one (g s), so g and s drop out by SVD and Gauss-Newton only moves
the places and c. Positions of the microphones are the design ones.
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "3")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "3")
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "agent-loop/array"))
import sim  # noqa: E402

CSV = np.loadtxt(ROOT / "docs/array-208.csv", delimiter=",", comments="#", skiprows=2)
XY, PAIR = CSV[:, :2] * 1e-3, CSV[:, 3].astype(int)
N = len(XY)
F = np.arange(10e3, 100.1e3, 1e3)
C0 = 343.0


def mics(f, f0, q, delay, gain):
    """(F,N) complex response: port resonance (second order) x gain x delay."""
    x = f[:, None] / f0[None]
    return gain / (1 - x ** 2 + 1j * x / q) * np.exp(-2j * np.pi * f[:, None] * delay)


class World:
    def __init__(s, seed=0, spread=0.03, k=12, snr=20, echo=-30, dT=0.0, swap=(), f=F):
        g = np.random.default_rng(seed)
        s.f, s.snr, s.echo, s.g = f, snr, echo, g
        # true microphone positions: design + 0.1 mm + a bow of 0.3 mm at the rim
        r2 = (XY ** 2).sum(1) / 0.066 ** 2
        s.p = np.c_[XY, 3e-4 * r2] + g.normal(0, 1e-4, (N, 3))
        s.f0 = 36e3 * (1 + spread * g.standard_normal(N))
        s.q = 7 * (1 + 0.1 * g.standard_normal(N))
        s.delay = g.normal(0, 0.1e-6, N)                 # everything that is a plain delay
        s.gain = 10 ** (g.uniform(-1, 1, N) / 20)
        s.c = C0 * np.sqrt(1 + dT / 293.0)
        # source places: up to 45 deg off axis, 0.6-1.2 m
        th = np.sqrt(g.uniform(0, 1, k)) * np.radians(45)
        ph = (np.arange(k) + g.uniform()) * 2.4
        d = g.uniform(0.6, 1.2, k)
        s.src = d[:, None] * np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph),
                                       np.cos(th)], 1)
        s.guess = s.src + g.normal(0, 0.03, s.src.shape)  # tape measure, 30 mm per axis
        y = np.zeros((len(f), N, k), complex)
        w = 2 * np.pi * f
        for j in range(k):
            r = np.linalg.norm(s.p - s.src[j], axis=1)
            y[:, :, j] = np.exp(-1j * np.outer(w, r) / s.c) / r
            for _ in range(3):                            # echoes: image sources elsewhere
                u = g.standard_normal(3)
                u[2] = abs(u[2])
                im = u / np.linalg.norm(u) * (d[j] + g.uniform(0.2, 1.5))
                ri = np.linalg.norm(s.p - im, axis=1)
                a = 10 ** (echo / 20) * ri.mean() / d[j]
                y[:, :, j] += a * np.exp(-1j * (np.outer(w, ri) / s.c + g.uniform(0, 7))) / ri
        y *= mics(f * np.sqrt(293.0 / (293.0 + dT)), s.f0, s.q, s.delay, s.gain)[:, :, None]
        y *= np.exp(2j * np.pi * g.uniform(size=(len(f), 1, k)))
        sig = 10 ** (-snr / 20) * np.abs(y).mean((1, 2), keepdims=True) / 2 ** .5
        y += sig * (g.standard_normal(y.shape) + 1j * g.standard_normal(y.shape))
        perm = np.arange(N)
        for a, b in swap:
            perm[[a, b]] = perm[[b, a]]
        s.y = y[:, perm]

    def truth(s, f=None):
        f = s.f if f is None else f
        return mics(f, s.f0, s.q, s.delay, s.gain)


def rank1(z):
    """z (F,N,K) -> g (F,N), s (F,K)."""
    u, sv, vh = np.linalg.svd(z, full_matrices=False)
    return u[:, :, 0] * sv[:, :1], vh[:, 0]


def solve(w, iters=8):
    """-> g (F,N), places (K,3), c, residual per channel: rms phase (N,) in rad."""
    k = w.y.shape[2]
    src, c, p = w.guess.copy(), C0, np.c_[XY, np.zeros(N)]
    centre = lambda a: a - a.mean(0, keepdims=True) - a.mean(1, keepdims=True) + a.mean((0, 1))
    for fmax in [20e3] * 4 + [40e3] * 4 + [F[-1] + 1] * iters:    # low first: no phase wraps
        use = w.f <= fmax
        f = w.f[use]
        d = p[:, None] - src[None]
        r = np.linalg.norm(d, axis=2)
        z = w.y[use] * r * np.exp(2j * np.pi * f[:, None, None] * r / c)
        g, s = rank1(z)
        res = np.angle(z * np.conj(g[:, :, None] * s[:, None]))
        kk = 2 * np.pi * f / c
        path = -(kk[:, None, None] * res).sum(0) / (kk ** 2).sum()     # (N,K) metres
        jac = np.zeros((N, k, 3 * k + 1))
        for j in range(k):
            jac[:, j, 3 * j:3 * j + 3] = -d[:, j] / r[:, j, None]
        jac[:, :, -1] = -r / c                                          # per m/s of c
        a = centre(jac).reshape(N * k, -1)
        # priors, in units of the path noise (10 um): places 30 mm, c 1 m/s
        prior = 1e-5 / np.r_[np.full(3 * k, 0.03), 1.0]
        off = np.r_[(src - w.guess).ravel(), c - C0]
        step = np.linalg.solve(a.T @ a + np.diag(prior ** 2),
                               a.T @ centre(path[:, :, None])[:, :, 0].ravel() - prior ** 2 * off)
        src += step[:-1].reshape(k, 3)
        c += step[-1]
    r = np.linalg.norm(p[:, None] - src[None], axis=2)
    z = w.y * r * np.exp(2j * np.pi * w.f[:, None, None] * r / c)
    g, s = rank1(z)
    res = np.angle(z * np.conj(g[:, :, None] * s[:, None]))
    return g, src, c, np.sqrt((res[w.f >= 40e3] ** 2).mean((0, 2)))


def deplane(ph):
    """Phases (F,N) without their constant and plane (the pointing) -> rest, (F,3) coefficients."""
    a = np.c_[np.ones(N), XY]
    x = np.linalg.lstsq(a, ph.T, rcond=None)[0]
    return ph - (a @ x).T, x.T


def errors(g, w, t=None):
    """What the beamformer gets wrong with table g and the design positions, for far sources on
    axis and 40 deg to four sides: true response at the true positions against the assumed one.
    -> per frequency: rms rad with only the constant removed, rms with the plane (pointing) also
    removed, pointing error deg, gain error dB rms."""
    t = w.truth() if t is None else t
    a = np.sin(np.radians(40))
    u = np.array([[0, 0], [a, 0], [-a, 0], [0, a], [0, -a]])
    u = np.c_[u, np.sqrt(1 - (u ** 2).sum(1))]
    extra = (w.p - np.c_[XY, np.zeros(N)]) @ u.T                     # (N,5) metres
    raw, flat, point = [], [], []
    for d in extra.T:
        e = g * np.conj(t * np.exp(2j * np.pi * w.f[:, None] / w.c * d))
        ph = np.angle(e * np.exp(-1j * np.angle(e.sum(1)))[:, None])
        rest, slope = deplane(ph)
        raw.append((ph ** 2).mean(1))
        flat.append((rest ** 2).mean(1))
        point.append(np.hypot(*slope[:, 1:].T) / (2 * np.pi * w.f / w.c))
    amp = 20 * np.log10(np.abs(g) / np.abs(t))
    amp -= amp.mean(1, keepdims=True)
    return (np.sqrt(np.mean(raw, 0)), np.sqrt(np.mean(flat, 0)), np.degrees(np.max(point, 0)),
            np.sqrt((amp ** 2).mean(1)))


def row(label, n=3, **kw):
    e = []
    for seed in range(n):
        w = World(seed=seed, **kw)
        raw, flat, point, amp = errors(solve(w)[0], w)
        e.append([raw.max(), flat.max(), flat[w.f == 50e3][0], point.max(), amp.max()])
    m = np.mean(e, 0)
    print(f"{label:34s}{m[0]:8.3f}{m[1]:8.3f}{m[2]:8.3f}{m[3]:8.2f}{m[4]:8.2f}")


def interp(g, f, fine):
    """Linear interpolation of the complex gain between calibrated bins."""
    return np.stack([np.interp(fine, f, g[:, i].real) + 1j * np.interp(fine, f, g[:, i].imag)
                     for i in range(N)], 1)


def main():
    print("worst bin over 10-100 kHz, mean of 3 draws. Phase error in rad rms, as fitted and with the"
          "\npointing error removed; the latter at 50 kHz; pointing deg; gain dB rms")
    print(f"{'':34s}{'raw':>8s}{'flat':>8s}{'@50k':>8s}{'point':>8s}{'gain':>8s}")
    w = World()
    raw, flat, point, amp = errors(np.ones((len(F), N)), w)
    print(f"{'no calibration':34s}{raw.max():8.3f}{flat.max():8.3f}{flat[F == 50e3][0]:8.3f}"
          f"{point.max():8.2f}{amp.max():8.2f}")
    for k in (3, 6, 12, 24):
        row(f"K={k}, echo -30 dB, SNR 20", k=k)
    for echo in (-14, -20, -40):
        for k in (12, 24):
            row(f"K={k}, echo {echo} dB", k=k, echo=echo)
    for snr in (0, 10, 30):
        row(f"K=12, SNR {snr} dB", snr=snr)
    for spread in (0.01, 0.06, 0.10):
        row(f"K=12, resonance spread {spread:.0%}", spread=spread)

    print("\nagainst frequency (K=12, one draw), rad rms, pointing removed")
    w = World()
    flat = errors(solve(w)[0], w)[1]
    print("  " + "  ".join(f"{f/1e3:.0f}k {flat[F == f][0]:.3f}"
                          for f in (10e3, 20e3, 36e3, 50e3, 80e3, 100e3)))

    print("\ninterpolation between calibration bins (spread 3 %), worst phase rad rms, 30-42 kHz")
    w = World(spread=0.03)
    fine = np.arange(30e3, 42e3, 50.0)
    for step in (0.5e3, 1e3, 2e3, 4e3):
        f = np.arange(10e3, 100.1e3, step)
        g = interp(w.truth(f), f, fine)
        ph = np.angle(g * np.conj(w.truth(fine)))
        ph -= ph.mean(1, keepdims=True)
        print(f"  every {step/1e3:g} kHz: {np.sqrt((ph ** 2).mean(1)).max():.3f}")

    print("\nair temperature changed after calibration; the port resonance follows c (worst case)")
    for dT in (2, 5, 10, 20):
        k_ = np.sqrt(293.0 / (293.0 + dT))
        warm = w.truth(F * k_)                        # what the microphones do at 20 + dT
        def rms(g, t):
            ph = np.angle(g * np.conj(t))
            return np.sqrt(((ph - ph.mean(1, keepdims=True)) ** 2).mean(1)).max()
        stale = rms(w.truth(), warm)
        warped = rms(interp(w.truth(), F, F * k_)[:-2], warm[:-2])
        print(f"  {dT:+3d} K: stored table {stale:.3f}, table read at f*c0/c {warped:.3f} rad")

    print("\nexchanged channels (K=12): residual phase per channel above 40 kHz, rad rms")
    adj = [tuple(np.flatnonzero(PAIR == p)) for p in np.unique(PAIR)]
    near = min(adj, key=lambda a: np.linalg.norm(XY[a[0]] - XY[a[1]]))
    for label, swap in (("none", ()), (f"closest pair, {np.linalg.norm(XY[near[0]]-XY[near[1]])*1e3:.1f} mm",
                                        (near,)), ("two far apart", ((0, N - 1),)),
                        ("every pair (SonicCam)", adj)):
        w = World(swap=swap)
        g, _, _, res = solve(w)
        hit = sorted({i for s_ in swap for i in s_})
        others = np.delete(res, hit) if len(hit) < N else res
        msg = f"  {label:28s}"
        if hit:
            msg += f"exchanged: min {res[hit].min():.2f} median {np.median(res[hit]):.2f}"
        if len(hit) < N:
            msg += f"   others: max {others.max():.2f}"
        flat = errors(g, w)[1]
        print(msg + f"   gain table phase error {flat.max():.2f}")


if __name__ == "__main__":
    main()
