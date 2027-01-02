"""Is a disc the best outline for the microphones? The same count in other outlines, each with its places optimised as in optimise.py:
  python outline.py OUTDIR [--n 208] [--seeds 4] [--gpus 0,1,2]        torch and a GPU; about a minute a seed
Outlines are superellipses |x/a|^m + |y/b|^m <= 1: m = 2 is a disc or an ellipse, 4 a rounded square, 12 nearly a square. Writes NAME.csv and prints width of
the beam at 40 kHz (-3 dB, straight ahead) across, upwards and on the diagonal, and the worst and mean ghost: for 40 kHz at 45 degrees, and for 100 kHz ahead."""
import argparse
import os
import subprocess
import sys

import numpy as np

import sim

CASES = {"disc 132": (132, 132, 2), "disc 142": (142, 142, 2), "rounded square 132": (132, 132, 4), "rounded square 142": (142, 142, 4), "square 142": (142, 142, 12),
         "square, 2 corners kept": (142, 142, 12), "square, 4 corners kept": (142, 142, 12), "square, kept, 10 mm off": (142, 142, 12)}
# left free for electronics ("10 mm off": and the distance that ceramic capacitors and the like want from a microphone), mm: x from, to, y from, to; mirrored to the other side
KEEP = {"square, 2 corners kept": [(28, 99, -99, -39)], "square, 4 corners kept": [(41, 99, -99, -46), (47, 99, 50, 99)],
        "square, kept, 10 mm off": [(31, 99, -99, -36), (37, 99, 40, 99)]}
HOLE, DMIN, Q, Q2, RELAX = .0195, .006, 2000, 3130, 4.5


def reach(p, a, b, m):
    """1 on the outline, less inside."""
    return ((abs(p[:, 0]) / a) ** m + (abs(p[:, 1]) / b) ** m) ** (1 / m)


def optimise(p0, a, b, m, steps, keep=(), dev="cuda"):
    import torch
    p = torch.tensor(p0, dtype=torch.float32, device=dev, requires_grad=True)
    n, d = len(p0), 2 * max(a, b)
    step = 2 * np.pi / (d * (1.0 if m < 3 else 1.25)) / 5
    k = int(np.ceil(Q2 / step)); ax = torch.arange(-k, k + 1, device=dev) * step
    r = torch.hypot(ax[:, None], ax[None, k:])
    sel = (r > 4.4 / (d / 2)) & (r <= Q2)
    wt = torch.where(r <= Q, 1.0, 10 ** (-RELAX / 10))[sel]
    opt = torch.optim.Adam([p], lr=3e-4); sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, 2e-6); eye = torch.eye(n, device=dev)
    for i in range(steps):
        opt.zero_grad()
        jit = (torch.rand(2, device=dev) - .5) * step
        x, y = torch.outer(ax + jit[0], p[:, 0]), torch.outer(p[:, 1], ax[k:] + jit[1])
        cx, sx, cy, sy = x.cos(), x.sin(), y.cos(), y.sin()
        w = ((cx @ cy - sx @ sy) ** 2 + (sx @ cy + cx @ sy) ** 2)[sel] * wt / n ** 2
        beta = 1000 * 10 ** (i / steps)
        gap = torch.cdist(p, p, compute_mode="donot_use_mm_for_euclid_dist") + eye
        rho = (((p[:, 0] / a).abs() + 1e-6) ** m + ((p[:, 1] / b).abs() + 1e-6) ** m) ** (1 / m)
        out = (torch.relu(DMIN * 1.01 - gap) ** 2).sum() / 2 + (torch.relu(rho - 1) ** 2).sum() * a * a + (torch.relu(HOLE / 2 - torch.hypot(p[:, 0], p[:, 1])) ** 2).sum()
        for x0, x1, y0, y1 in keep:                       # how deep inside a block that is kept free, by the shortest way out
            deep = torch.stack([p[:, 0].abs() - x0, y1 - p[:, 1] if y0 < -.09 else p[:, 1] - y0]).min(0).values
            out = out + (torch.relu(deep) ** 2).sum()
        (torch.logsumexp(w * beta, 0) / beta + 3e4 * out).backward()
        opt.step(); sched.step()
    p = p.detach().cpu().numpy().astype(float)
    inside = sum(((abs(p[:, 0]) > x0 + 2e-4) & ((p[:, 1] < y1 - 2e-4) if y0 < -.09 else (p[:, 1] > y0 + 2e-4))).sum() for x0, x1, y0, y1 in keep)
    assert not inside, f"{inside} microphones in a block that is kept free"
    return p / np.maximum(reach(p, a, b, m), 1)[:, None]


def widths(p, f=40e3):
    """Full width at half power, degrees, across, upwards, diagonal."""
    u = np.linspace(0, .12, 4001); out = []
    for t in (0, 90, 45, 135):
        e = np.array([np.cos(np.radians(t)), np.sin(np.radians(t))])
        b = abs(np.exp(1j * sim.k_of(f) * np.outer(u, p @ e)).mean(1)) ** 2
        out.append(2 * np.degrees(np.arcsin(u[np.argmax(b < .5)])))
    return out[0], out[1], (out[2] + out[3]) / 2


def judge(p):
    r = sim.profile(p, 2000)
    near = r.at(np.radians(45), sim.k_of(40e3)); far = r.at(0, sim.k_of(100e3))
    return (*widths(p), *near[1:], *far[1:])


def line(name, p):
    return f"{name:24}" + "{:6.2f}{:6.2f}{:6.2f} deg   40 kHz at 45: {:6.1f} {:6.1f}   100 kHz ahead: {:6.1f} {:6.1f} dB   ".format(*judge(p)) + f"spacing {1e3 * sim.spacing(p).min():.2f}"


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("out"); a.add_argument("--n", type=int, default=208); a.add_argument("--seeds", type=int, default=4)
    a.add_argument("--steps", type=int, default=1000); a.add_argument("--gpus", default="0"); a.add_argument("--only", default="", help="cases with this in their name"); a.add_argument("--one", help="internal: a case"); a = a.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.one:
        name, seed = a.one.rsplit(":", 1); w, h, m = CASES[name]; g = np.random.default_rng(int(seed))
        p0 = sim.vogel(a.n, 2e-3 * max(w, h) / 2, HOLE, g.uniform(.1, .4) * 2 * np.pi, g.uniform(1.6, 2))
        p0 = p0 / np.maximum(np.hypot(*p0.T) / (max(w, h) / 2e3), 1e-9)[:, None] * (np.hypot(*p0.T) / (max(w, h) / 2e3) / np.maximum(reach(p0 / np.hypot(*p0.T)[:, None], w / 2e3, h / 2e3, m) * max(w, h) / 2e3, 1e-9))[:, None]
        p = optimise(p0, w / 2e3, h / 2e3, m, a.steps, [[v * 1e-3 for v in k] for k in KEEP.get(name, ())])
        np.savetxt(f"{a.out}/{name.replace(' ', '-')}-{seed}.csv", p * 1e3, "%.3f", ",", header=f"{name}, seed {seed}; x_mm,y_mm")
        sys.exit()
    CASES = {k: v for k, v in CASES.items() if a.only in k}
    gpus = a.gpus.split(","); jobs = [f"{c}:{s}" for c in CASES for s in range(a.seeds)]; run = []
    for i, j in enumerate(jobs):
        run.append(subprocess.Popen([sys.executable, __file__, a.out, "--one", j, "--n", str(a.n), "--steps", str(a.steps)], env=os.environ | dict(CUDA_VISIBLE_DEVICES=gpus[i % len(gpus)], OMP_NUM_THREADS="2")))
    assert not any(r.wait() for r in run)
    print(f"{'':24}beam at 40 kHz: across, up, diagonal; worst and mean ghost")
    for c in CASES:
        every = [np.loadtxt(f"{a.out}/{c.replace(' ', '-')}-{s}.csv", delimiter=",") * 1e-3 for s in range(a.seeds)]
        print(line(c, min(every, key=lambda p: max(judge(p)[3], judge(p)[5]))), flush=True)
