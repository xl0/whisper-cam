"""Cheaper ways to a live 2-100 kHz map, on simulated snapshots. Needs torch (GPU).
  python wideband.py mixed|fp16 [scenes], or faint [scenes] [leak|tone|pd]
One map = 40 ms: 200 bins of 488 Hz, 20 snapshots each, 208 microphones, view 94 x 76 deg. Noise is
equal in every bin (samples whitened per bin). Sources: 'leak' flat 20-60 kHz, 'pd' flat 40-100 kHz,
'tone' one random bin; level = total power. A source is visible when the map there beats every spot
that is not a source. Every method ends in one map on the grid of 100 kHz, powers summed over bins."""
import pathlib
import re
import sys
import numpy as np
import torch
import torch.nn.functional as F
import sim

DEV, C, K, FPS = "cuda", sim.C, 20, 25
P = sim.load(pathlib.Path(__file__).parents[2] / "docs/array-208.csv")
N, D = len(P), 2 * np.hypot(*P.T).max()
FREQ = np.arange(5, 205) * 250e3 / 512
SPAN = np.array([np.sin(np.radians(47)), np.sin(np.radians(38))])
T = lambda x: torch.tensor(np.asarray(x), dtype=torch.float32, device=DEV)


def grid(f, coarse=1.0, d=D, mult=1):
    """Points of a grid with step lambda/2d * coarse; mult: point counts become a multiple of it."""
    n = [int(np.ceil(2 * s / (C / f / 2 / d * coarse))) + 1 for s in SPAN]
    n = [int(np.ceil(x / mult)) * mult for x in n]
    return torch.meshgrid(*[torch.linspace(-s, s, x, device=DEV) for s, x in zip(SPAN, n)], indexing="ij")


FULL = grid(FREQ[-1])


def groups():
    """Bins that share a grid: steps of 1/6 octave, grid sized for the top bin."""
    g = np.floor(np.log2(FREQ / FREQ[0]) * 6)
    return [np.flatnonzero(g == i) for i in np.unique(g)]


def blocks(p, depth=4):
    """Split the disc into 2^depth compact blocks of equal size."""
    parts = [np.arange(len(p))]
    for _ in range(depth):
        nxt = []
        for a in parts:
            ax = np.argmax(np.ptp(p[a], 0))
            a = a[np.argsort(p[a, ax])]
            nxt += [a[:len(a) // 2], a[len(a) // 2:]]
        parts = nxt
    return np.stack(parts)


def steer(p, u, f):
    """Conjugate steering (bins, points, mics) for frequencies f; p (mics, 2) or (blocks, mics, 2)."""
    ph = torch.stack([u[0].ravel(), u[1].ravel()], 1) @ T(p).reshape(-1, 2).T
    ph = (-2 * np.pi / C * T(f))[:, None, None] * ph
    return torch.polar(torch.ones_like(ph), ph)


def two_stage(x, p, u, f, b, t):
    """Beams of blocks on every t-th direction, then blocks combined at each direction with the phase
    of their centres. t odd; the grid must have a multiple of t points per side."""
    cen = np.stack([p[i].mean(0) for i in b])
    n0, n1 = u[0].shape
    uc = [v[t // 2::t, t // 2::t] for v in u]
    s = steer(p[b] - cen[:, None], uc, f).reshape(len(f), -1, *b.shape)            # bins, coarse, block, mic
    z = torch.einsum("fcbm,fbmk->fcbk", s, x[:, torch.tensor(b, device=DEV)])
    z = z.reshape(len(f), n0 // t, n1 // t, -1).repeat_interleave(t, 1).repeat_interleave(t, 2)
    w = steer(cen, u, f)                                # block centres at full resolution
    return torch.einsum("fgb,fgbk->fgk", w, z.reshape(len(f), n0 * n1, len(b), -1))


def make(rank=0, nu=0, coarse=1.0, snaps=K, every=1, blk=0, tile=3, small_above=0, fine_all=False):
    """Returns (map function of X (bins, N, K), GMAC/s at 25 maps/s). rank 0 = all snapshots;
    nu = functional beamforming; small_above: from this frequency only the mics within D/4 of the
    centre, on a grid twice as coarse; fine_all: 100 kHz grid for every bin."""
    b = blocks(P, blk) if blk else None
    inner = np.flatnonzero(np.hypot(*P.T) <= D / 4)
    kk = rank or snaps

    def run(xs):
        tot = 0
        for g in groups():
            small = small_above and FREQ[g[-1]] > small_above
            p, sel = (P[inner], inner) if small else (P, slice(None))
            u = FULL if fine_all else grid(FREQ[g[-1]], coarse, D / 2 if small else D, tile if blk else 1)
            g = g[g % every == 0]
            if len(g) == 0:
                continue
            x, n = xs[g][:, sel, :snaps], len(p)
            if rank or nu:                            # from the K x K Gram matrix
                l, v = torch.linalg.eigh(x.mH @ x)
                l, v = l[:, None, -kk:].clamp_min(1e-20), v[..., -kk:]
                x = x @ v                             # columns are sqrt(l) * eigenvectors
                if nu:
                    x = x * l ** (.5 / nu - .5)
            y = two_stage(x, p, u, FREQ[g], b, tile) if blk else steer(p, u, FREQ[g]) @ x
            m = (y.real ** 2 + y.imag ** 2).sum(2)
            m = m / n if nu else (m - (x.abs() ** 2).sum((1, 2))[:, None]) / (n * (n - 1) * snaps)
            m = F.interpolate(m.reshape(len(g), 1, *u[0].shape), FULL[0].shape, mode="bicubic", align_corners=True)
            if nu:                                    # power nu after interpolation: smoother before
                m = m.clamp_min(0) ** nu / n / snaps
            tot = tot + m.sum(0)[0] * every
        return tot
    mac = 0
    for g in groups():
        small = small_above and FREQ[g[-1]] > small_above
        n, gd = (len(inner), D / 2) if small else (N, D)
        size = (FULL if fine_all else grid(FREQ[g[-1]], coarse, gd, tile if blk else 1))[0].numel()
        mac += 4 * (g % every == 0).sum() * size * kk * FPS * (n / tile ** 2 + len(b) if blk else n)
    return run, mac / 1e9


METHODS = {
    "dense, 100 kHz grid for every bin": dict(fine_all=True),
    "matched grid": dict(),
    "matched grid, 1.5 x coarser": dict(coarse=1.5),
    "matched, half the snapshots": dict(snaps=K // 2),
    "matched, 1 in 4 snapshots": dict(snaps=K // 4),
    "matched, every second bin": dict(every=2),
    "matched, 4 eigenvectors": dict(rank=4),
    "matched, 8 eigenvectors": dict(rank=8),
    "matched, inner quarter above 50 kHz": dict(small_above=50e3),
    "two-stage, 16 blocks, 3 x 3": dict(blk=4, tile=3),
    "two-stage, 16 blocks, 5 x 5": dict(blk=4, tile=5),
    "functional 16, all snapshots": dict(nu=16),
    "functional 16, 4 eigenvectors": dict(nu=16, rank=4),
    "functional 16, two-stage 3 x 3": dict(nu=16, blk=4, tile=3),
    "functional 16, two-stage, 4 eigenv.": dict(nu=16, blk=4, tile=3, rank=4)}


def scene(rng, levels, kinds, gen):
    """Snapshots (bins, N, K). levels: total power, dB re the noise of one mic in one bin."""
    while True:
        u = rng.uniform(-.95, .95, (len(levels), 2)) * SPAN
        d = np.hypot(*(u[:, None] - u[None]).transpose(2, 0, 1)) + 9 * np.eye(len(u))
        if d.min() > .25:
            break
    cn = lambda *s: torch.randn(*s, dtype=torch.complex64, device=DEV, generator=gen)
    x = cn(len(FREQ), N, K)
    f = T(FREQ)
    for ui, l, kind in zip(u, levels, kinds):
        on = {"leak": (FREQ > 20e3) & (FREQ < 60e3), "pd": FREQ > 40e3,
              "tone": np.arange(200) == rng.integers(25, 200)}[kind]
        a = T(np.sqrt(on * 10 ** (l / 10) / on.sum()))
        arr = torch.exp(2j * np.pi / C * f[:, None] * T(P @ ui)[None])
        x += a[:, None, None] * arr[:, :, None] * cn(len(FREQ), 1, K)
    return x, u


def judge(m, u):
    """Per source: visible?, level read (dB)."""
    r = torch.stack([torch.hypot(FULL[0] - a, FULL[1] - b) for a, b in u])
    at = torch.stack([m[q < .035].max() for q in r])
    ghost = m[(r > .12).all(0)].max()
    return (at > ghost).cpu().numpy(), 10 * torch.log10(at.clamp_min(1e-9)).cpu().numpy()


def table(levels, kinds_of, scenes, methods):
    res = {}
    for nm in methods:
        run, _ = make(**METHODS[nm])
        rng, gen = np.random.default_rng(1), torch.Generator(DEV).manual_seed(1)    # same scenes for all
        out = []
        for _ in range(scenes):
            x, u = scene(rng, levels, kinds_of(rng), gen)
            v, l = judge(run(x), u)
            out.append(np.stack([v, l - levels]))
        res[nm] = np.array(out)            # scenes, (visible, level error), sources
    return res


def mixed(scenes=30):
    """5 sources, 0 to -24 dB, strong against the noise. Expect: matched grid = dense within 0.5 dB; 4 eigenvectors
    lose weak broadband sources; two-stage within 0.5 dB; every second bin loses half the tones."""
    rel = np.array([0, -6, -12, -18, -24])
    lv = 19 + rel               # strongest leak: 0 dB per microphone and bin
    r = table(lv, lambda g: g.choice(["leak", "pd", "tone"], 5), scenes, METHODS)
    print("visible, % at 0, -6, -12, -18, -24 dB; level error of the first three, mean and rms, dB; GMAC/s at 25 maps/s")
    for nm, a in r.items():
        e = a[:, 1, :3]
        print(f"{nm:38s}" + "".join(f"{v*100:5.0f}" for v in a[:, 0].mean(0)) +
              f"   {np.median(e):5.1f} {np.sqrt((e**2).mean()):4.1f}   {make(**METHODS[nm])[1]:5.0f}", flush=True)


def faint(scenes=16, kind="leak"):
    """One source near the noise limit. Expect: half the snapshots cost 1.5 dB for a leak, 4 eigenvectors much
    more (a weak source must first rise above the noise eigenvalues of its own bin); a tone loses nothing."""
    ms = [m for m in METHODS if not re.search("dense|coarser|5 x 5|4 eigenv\\.", m)]
    lv, hit = np.arange(-17, 0, 3), {m: [] for m in ms}
    for l in lv:
        for nm, a in table(np.array([l]), lambda g: [kind], scenes, ms).items():
            hit[nm].append(a[:, 0].mean() * 100)
    print(f"{kind}: % visible by level, dB re the noise of one mic in one bin; level for 80 %\n{'':38s}" + "".join(f"{l:5d}" for l in lv))
    for nm in ms:
        h = np.maximum.accumulate(hit[nm])
        need = np.interp(80, h + np.arange(len(h)) * 1e-6, lv) if h[-1] >= 80 else np.nan
        print(f"{nm:38s}" + "".join(f"{v:5.0f}" for v in hit[nm]) + f"   {need:6.1f}", flush=True)


def fp16(scenes=2):
    """Everything in FP16 with a running FP16 sum per microphone (the worst order). Expect: error below -45 dB."""
    rng, gen = np.random.default_rng(1), torch.Generator(DEV).manual_seed(1)
    for _ in range(scenes):
        x, u = scene(rng, np.array([39., 19]), ["leak", "pd"], gen)
        for i in (50, 110, 190):
            s = x[i] / x[i].abs().max()
            w = steer(P, grid(FREQ[i]), FREQ[i:i + 1])[0]
            a, b = [torch.zeros(len(w), K, dtype=torch.half, device=DEV) for _ in "ab"]
            wr, wi, sr, si = w.real.half(), w.imag.half(), s.real.half(), s.imag.half()
            for n in range(N):
                a += wr[:, n:n + 1] * sr[n:n + 1] - wi[:, n:n + 1] * si[n:n + 1]
                b += wr[:, n:n + 1] * si[n:n + 1] + wi[:, n:n + 1] * sr[n:n + 1]
            y = w @ s
            e = (a.float() - y.real) ** 2 + (b.float() - y.imag) ** 2
            m = (y.abs() ** 2).sum(1)
            m2 = (a.float() ** 2 + b.float() ** 2).sum(1)
            print(f"{FREQ[i]/1e3:.0f} kHz: map error re map peak: worst {sim.db(((m2-m).abs().max()/m.max()).item()):.0f} dB, "
                  f"beam error power {sim.db((e.sum(1).max()/m.max()).item()):.0f} dB")


if __name__ == "__main__":
    globals()[sys.argv[1]](*[int(a) if a.isdigit() else a for a in sys.argv[2:]])
