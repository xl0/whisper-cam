#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Simulate the gateware with synthetic microphones and check every packet.

    run.py [-j N] [test ...]    tests: see TESTS; default all, N = 4 at a time. Needs numpy and the
                                fetched tools.

Each test builds (once per configuration) the real top with Verilator, drives sigma-delta
streams through the datasheet's two-mics-per-line timing, and compares the received samples
bit for bit with an integer model of the filters. Response, alias rejection and noise are measured
on the received samples against the spectrum of the very bit streams that went in.
"""
import argparse
import concurrent.futures
import contextlib
import fcntl
import io
import re
import struct
import subprocess
import sys
import time
import traceback
import zlib
from pathlib import Path

import numpy as np

GW = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(GW / "host"), str(GW / "scripts"), str(GW.parent / "host")]
import check_board  # noqa: E402
import filters  # noqa: E402
import pins  # noqa: E402
import sim as scene  # noqa: E402  (host/sim.py)
import whisper_rx as rx  # noqa: E402
import wiring  # noqa: E402
from filters import S1_SHIFT, S2_FRAC, TAPS  # noqa: E402

SUITE = GW.parent / ".local/tools/oss-cad-suite"
BUILD = GW / "build/sim"
CLK = 96e6
HOST = dict(mac=bytes.fromhex("020000000001"), ip=bytes([192, 168, 77, 1]), port=40000)


@contextlib.contextmanager
def locked(path):
    """So that two runs of this script do not write to the same directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(f"{path}.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def build(n_mics, top="top", start=0):
    """The simulator of one configuration: top module, N_MICS, MIC_START."""
    out = BUILD / f"{top}-{n_mics}-{start}"
    exe = out / "sim"
    bench = GW / ("sim/tb_ulpi.cpp" if top == "ulpi" else "sim/tb.cpp")
    sources = sorted((GW / "rtl").glob("*.v")) + [GW / "sim/ecp5_sim.v", bench]
    parameters = [] if top == "ulpi" else [
        f"-GN_MICS={n_mics}", f"-GMIC_START={start}", f'-GCOEF_DIR="{GW / "coef"}"',
        "-GPOLL_BITS=16"]               # poll the PHY every 0.68 ms
    if top == "top_tile":
        parameters.append("-GNO_LINK_BITS=17")      # 1.4 ms without a link are enough
    with locked(out):
        cflags = f"-DN_MICS={n_mics} -I{GW / 'sim'} -std=c++17 -O2" + (f" -D{top.upper()}" if top != "top" else "")
        cmd = [SUITE / "bin/verilator", "--cc", "--exe", "--build", "-j", "1", "-O3",
               "--x-assign", "unique", "--pins-inout-enables", "--top-module", top, "--prefix", "Vtop",
               *parameters,
               "-CFLAGS", cflags, "-Wno-fatal", "-Wno-WIDTH", "--Mdir", out, "-o", "sim", *sources]
        cmd = [str(c) for c in cmd]
        inputs = sources + list((GW / "coef").glob("*.hex")) + [GW / "sim/usb3320.h", GW / "sim/usb_host.h"]
        built = out / "command"                # the command of the simulator that is there
        if (exe.exists() and built.exists() and built.read_text() == "\n".join(cmd)
                and exe.stat().st_mtime > max(p.stat().st_mtime for p in inputs)):
            return exe
        out.mkdir(exist_ok=True)
        with open(out / "build.log", "w") as log:
            if subprocess.run(cmd, cwd=GW, stdout=log, stderr=log).returncode:
                raise RuntimeError(f"Verilator failed, see {out / 'build.log'}")
        built.write_text("\n".join(cmd))
    return exe


def control_frame(addr, value):
    """An Ethernet frame holding one control packet, as the host's network stack would send it."""
    payload = rx.control_payload(addr, value)
    udp = struct.pack(">HHHH", HOST["port"], rx.CONTROL_PORT, 8 + len(payload), 0) + payload
    ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), 0, 0, 64, 17, 0, HOST["ip"], b"\xff" * 4)
    ip = ip[:10] + struct.pack(">H", ip_checksum(ip)) + ip[12:]
    frame = b"\xff" * 6 + HOST["mac"] + b"\x08\x00" + ip + udp
    frame += bytes(max(0, 60 - len(frame)))
    return frame + struct.pack("<I", zlib.crc32(frame))


def ip_checksum(header):
    s = sum(struct.unpack(">10H", header))
    while s >> 16:
        s = (s & 0xffff) + (s >> 16)
    return ~s & 0xffff


def parse_frames(path):
    """Check Ethernet, IP and UDP framing; return the parsed payloads."""
    data = path.read_bytes()
    packets, at = [], 0
    while at < len(data):
        n = struct.unpack_from("<I", data, at)[0]
        f = data[at + 4:at + 4 + n]
        at += 4 + n
        assert struct.unpack("<I", f[-4:])[0] == zlib.crc32(f[:-4]), "bad FCS"
        assert f[0:6] == HOST["mac"] and f[12:14] == b"\x08\x00", "bad Ethernet header"
        ip = f[14:34]
        s = sum(struct.unpack(">10H", ip))
        assert ((s & 0xffff) + (s >> 16)) == 0xffff, "bad IP checksum"
        total = struct.unpack(">H", ip[2:4])[0]
        assert ip[16:20] == HOST["ip"] and total == len(f) - 18 and total <= 1500, "bad IP header"
        sport, dport, ulen, _ = struct.unpack(">HHHH", f[34:42])
        assert (sport, dport, ulen) == (rx.CONTROL_PORT, HOST["port"], total - 20), "bad UDP header"
        packets.append(rx.parse(f[42:14 + total]))
    return packets


def sigma_delta(x):
    """4th-order single-bit modulator, x in [-1, 1] as (periods, mics). Returns 0/1."""
    # CIFF loop with a Butterworth-like noise transfer function (out-of-band gain about 1.6)
    a = (0.7919, 0.3047, 0.0701, 0.0083)
    s = np.zeros((4, x.shape[1]))
    out = np.empty(x.shape, np.uint8)
    rng = np.random.default_rng(2)
    for n in range(len(x)):
        y = a[0] * s[0] + a[1] * s[1] + a[2] * s[2] + a[3] * s[3] + x[n]
        v = np.where(y + 1e-4 * rng.standard_normal(x.shape[1]) >= 0, 1.0, -1.0)
        out[n] = v > 0
        e = x[n] - v
        s[3] += s[2]
        s[2] += s[1]
        s[1] += s[0]
        s[0] += e
    assert np.abs(s[0]).max() < 50, "modulator unstable"
    return out


# tones: bins of a 4096-point record at 240 kS/s, about 1, 10, 25, 40, 63, 80 and 100 kHz
NFFT = 4096
BINS = np.array([17, 171, 427, 683, 1075, 1365, 1707])
LOBE = 7          # bins either side of a tone that belong to it (window main lobe)


def stimulus(n_mics, seconds, fs):
    """Every mic gets one tone; partners differ. Returns the bits and each mic's frequency bin."""
    mics = np.arange(n_mics)
    k = BINS[(3 * mics) % len(BINS)]
    amp = np.full(n_mics, 0.25)
    phase = (0.37 * mics) % (2 * np.pi)
    f = k * 240e3 / NFFT
    n = np.arange(int(seconds * fs))[:, None]
    # a falling-edge mic samples half a period after its partner
    t = (n + 0.5 * (mics % 2)) / fs
    bits = sigma_delta(amp * np.sin(2 * np.pi * f * t + phase))
    return bits, k


def simulate(name, n_mics, bits, writes, seconds, top="top", start=0, said=False, **mic):
    """writes: [(seconds, address, value, corrupt)]; an address that is a name changes the PHY
    model (tb.cpp) instead. mic: tb.cpp's options. Returns the packets received,
    and with `said` also what the simulator printed."""
    exe = build(n_mics, top, start)
    out = BUILD / "run" / name
    out.mkdir(parents=True, exist_ok=True)
    (out / "bits").write_bytes(np.packbits(bits, axis=1, bitorder="little").tobytes())
    lines = []
    for t, addr, value, *bad in writes:
        if isinstance(addr, str):
            lines.append(f"{int(t * CLK)} @{addr}={value}")
            continue
        f = control_frame(addr, value)
        if bad:
            f = f[:-1] + bytes([f[-1] ^ 1])
        lines.append(f"{int(t * CLK)} {f.hex()}")
    (out / "control").write_text("\n".join(lines) + "\n")
    done = subprocess.run([exe, out / "bits", out / "control", out / "frames", str(int(seconds * CLK)),
                           *[f"{k}={v}" for k, v in mic.items()]], capture_output=True, text=True)
    assert not done.returncode, done.stderr
    packets = parse_frames(out / "frames")
    return (packets, done.stdout) if said else packets


def coefficients(rate):
    """The committed tables, decoded: (stage 1 taps, stage 2 taps)."""
    def read(name):
        v = np.array([int(x, 16) for x in (GW / "coef" / name).read_text().split()])
        return np.where(v >= 1 << 17, v - (1 << 18), v)
    h1 = np.zeros(TAPS, int)
    for j in range(TAPS // 8):
        rom = read(f"s1_rom{j}.hex")[256 * rate:]
        for b in range(8):
            h1[8 * j + b] = (rom[255] - rom[255 ^ (1 << b)]) // 2
    half = read("s2_coef.hex")[32 * rate:][:TAPS // 2]
    h2 = np.zeros(TAPS, int)
    h2[::2], h2[1::2] = half, half[::-1]
    return h1, h2


def model(bits, rate, gain, phase):
    """The filters in integers. `phase` is the bit index that ends the first chunk."""
    r1 = 8 if rate else 10
    h1, h2 = coefficients(rate)
    ends = np.arange(phase, len(bits), r1)
    ends = ends[ends >= TAPS - 1]
    x = 2 * bits.astype(np.int64) - 1
    y1 = sum(h1[j] * x[ends - j] for j in range(TAPS))
    y1 = (y1 + (1 << (S1_SHIFT - 1))) >> S1_SHIFT
    out = []
    for parity in (0, 1):            # which chunk of a pair is the newer one
        m = np.arange(TAPS - 1 + parity, len(y1), 2)
        acc = sum(h2[j] * y1[m - j] for j in range(TAPS))
        s = S2_FRAC - gain
        out.append(np.clip((acc + (1 << (s - 1))) >> s, -32768, 32767))
    return out


def stream(packets):
    """Concatenate packets; check sequence numbers and timestamps."""
    first = packets[0]
    for a, b in zip(packets, packets[1:]):
        assert b.seq == a.seq + 1, f"sequence jumps {a.seq} -> {b.seq}"
        period = (25 if b.rate else 20) if b.raw else 400
        assert b.time - a.time == period * len(a.data), "timestamps not contiguous"
        assert not b.overflow
    assert first.channels == len(first.data[0]) or first.raw
    return np.concatenate([p.data for p in packets])


def match_model(got, bits, rate, gain):
    """Find the alignment at which every mic equals the model, sample for sample.

    Returns (samples compared, index of the newest PDM period in the first sample)."""
    r1 = 8 if rate else 10
    for phase in range(r1):
        for y in model(bits[:, :8], rate, gain, TAPS + phase):
            probe = got[:40, 0]
            for lag in np.flatnonzero(y[:-len(probe), 0] == probe[0]):
                if np.array_equal(y[lag:lag + 40, :8], got[:40, :8]):
                    parity, full = next(
                        (i, f) for i, f in enumerate(model(bits, rate, gain, TAPS + phase))
                        if np.array_equal(f[lag:lag + 40, :8], got[:40, :8]))
                    full = full[lag:]
                    n = min(len(full), len(got))
                    assert n > len(got) - 4, "stimulus too short for the record"
                    bad = np.flatnonzero((full[:n] != got[:n]).any(axis=0))
                    assert bad.size == 0, f"mics {bad[:10]} differ from the model"
                    return n, TAPS + phase + r1 * (TAPS - 1 + parity + 2 * lag)
    raise AssertionError("no alignment with the model: wrong samples or swapped microphones")


# samples of one record, and PDM periods covering the same time
def periods(rate):
    return NFFT * (16 if rate else 20)


def spectrum(x):
    """Amplitude spectrum, windowed: the 1-bit streams carry so much noise above the band that a
    bare record would leak it into the bins being measured."""
    w = np.kaiser(len(x), 14)
    return np.fft.rfft(x * w.reshape(-1, *[1] * (x.ndim - 1)), axis=0) * 2 / w.sum()


def bit_spectrum(bits, rate):
    """Spectrum of the last record's worth of PDM input; same bin spacing as the output."""
    x = bits[-periods(rate):]
    # one mic at a time: these records are long
    return np.stack([spectrum(2.0 * x[:, m] - 1) for m in range(x.shape[1])], axis=1)


def computed_db(f, rate):
    h1, h2 = coefficients(rate)
    return filters.db(filters.total(h1, h2, np.array([f]), filters.RATES[rate]))[0]


def analyse(pcm, bits, k, rate, gain, dead=()):
    """Response, inter-channel phase and noise of the last NFFT samples against the input."""
    spec = spectrum(pcm[-NFFT:] / 32768 / 2**gain)
    ref = bit_spectrum(bits, rate)
    mics = np.setdiff1d(np.arange(pcm.shape[1]), dead)
    got = spec[k[mics], mics]
    gain_db = 20 * np.log10(np.abs(got) / np.abs(ref[k[mics], mics]))
    # Phase against the bit stream of the same mic: all the gateware may add is one delay, the
    # same for every channel (filters, and the offset between the two records).
    err = np.angle(got / ref[k[mics], mics])
    f = k[mics] * 240e3 / NFFT
    tau = np.arange(0, NFFT, 0.001) / 240e3
    low = np.argmin(f)
    cand = tau[np.abs(np.angle(np.exp(1j * (err[low] + 2 * np.pi * f[low] * tau)))) < 0.02]
    scores = [np.abs(np.angle(np.exp(1j * (err + 2 * np.pi * f * c)))).max() for c in cand]
    res = np.angle(np.exp(1j * (err + 2 * np.pi * f * cand[int(np.argmin(scores))])))
    delay, = np.linalg.lstsq((2 * np.pi * f)[:, None], res, rcond=None)[0]
    res = res - 2 * np.pi * f * delay
    for b in BINS:
        sel = k[mics] == b
        if sel.any():
            want = computed_db(b * 240e3 / NFFT, rate)
            print(f"    {b * 240 / NFFT:6.1f} kHz: response {gain_db[sel].mean():+.4f} dB"
                  f" (computed {want:+.4f}), phase between channels {np.degrees(np.abs(res[sel]).max()):.3f} deg")
            assert np.abs(gain_db[sel] - want).max() < 0.01

    # noise up to 100 kHz, without DC and the tone: what came out against what went in
    band = int(100e3 / 240e3 * NFFT) + 2
    def noise(s):
        power = np.abs(s[:band, mics])**2 / 2
        power[0:LOBE] = 0
        for i, m in enumerate(mics):
            power[k[m] - LOBE + 1:k[m] + LOBE, i] = 0
        # the window's noise bandwidth, in bins
        w = np.kaiser(NFFT, 14)
        enbw = NFFT * (w**2).sum() / w.sum()**2
        return 10 * np.log10(power.sum(axis=0).mean() / enbw / 0.5)
    out_noise, in_noise = noise(spec), noise(ref)
    print(f"    noise to 100 kHz: {out_noise:.2f} dBFS out, {in_noise:.2f} dBFS in the bit streams")
    assert abs(out_noise - in_noise) < 0.5 and np.degrees(np.abs(res)).max() < 0.05


def test_pcm(n_mics=208, rate=0, gain=0, name="pcm208", dead=True, **how):
    fs = filters.RATES[rate]
    seconds = 0.040 if dead else 0.021
    bits, k = stimulus(n_mics, seconds, fs)
    broken = []
    if dead:
        bits[:, 5] = 0                  # stuck output
        bits[:, 11] = bits[:, 10]       # dead mic: the line keeps the partner's bit
        broken = [5, 10, 11]            # which of a mirrored pair is dead cannot be told
    ctrl = 1 | rate << 2 | gain << 4
    writes = [(20e-6, 0, ctrl), (60e-6, 0, 0, "corrupt")]    # the corrupt one must be ignored
    packets = simulate(name, n_mics, bits, writes, seconds, **how)
    pcm = stream(packets)
    first, last = packets[0], packets[-1]
    assert not last.raw and last.rate == rate and last.channels == n_mics and last.gain == gain
    n, newest = match_model(pcm, bits, rate, gain)
    print(f"    {len(packets)} packets, {n} samples of {n_mics} mics equal the model")
    if not rate:    # a rate change restarts the PDM clock, so period numbers then mean nothing
        late = first.time - 20 * newest
        print(f"    timestamp - time of the newest PDM period in the sample: {late} ticks")
        assert 0 <= late < 100
    # the record ends where the output does, `tail` periods before the end of the input
    tail = len(bits) - (newest + (16 if rate else 20) * (n - 1))
    analyse(pcm[:n], bits[:len(bits) - tail], k, rate, gain,
            dead=[5, 11] if dead else [])
    status = {}
    for p in packets:
        status[p.status_addr] = p.status_data
    assert status[1] == n_mics and status[2] == 0
    if dead:
        found = [16 * w + b for w in range(13) for b in range(16) if status.get(32 + w, 0) >> b & 1]
        print(f"    bad microphones reported: {found}, count {last.bad}")
        assert found == broken and last.bad == 3


def test_alias(rate):
    """Tones outside the band that land on 40, 80 and 100 kHz: the nearest and the worst ones."""
    fs = filters.RATES[rate]
    ko = [683, 1365, 1707]
    far = [(2, -1), (2, 1), (4, -1)] if not rate else [(2, 1), (6, -1), (6, 1)]
    tones = [(NFFT - b, b) for b in ko] + [(m * NFFT + sign * b, b) for (m, sign), b in zip(far, ko)]
    n_mics, seconds = 208, 0.0185
    mics = np.arange(n_mics)
    which = mics % len(tones)
    kin = np.array([tones[i][0] for i in which])
    t = np.arange(int(seconds * fs))[:, None] / fs
    bits = sigma_delta(0.5 * np.sin(2 * np.pi * kin * 240e3 / NFFT * t + (0.37 * mics) % 6.28))
    packets = simulate(f"alias{rate}", n_mics, bits, [(20e-6, 0, 1 | rate << 2)], seconds)
    pcm = stream(packets)
    n, newest = match_model(pcm, bits, rate, 0)
    end = newest + (16 if rate else 20) * (n - 1) + 1
    spec = spectrum(pcm[n - NFFT:n] / 32768)
    ref = bit_spectrum(bits[:end], rate)
    for i, (k_in, k_out) in enumerate(tones):
        sel = np.flatnonzero(which == i)
        x = ref[k_in, sel]
        if (k_in + NFFT // 2) % NFFT - NFFT // 2 < 0:     # folded with its spectrum mirrored
            x = x.conj()
        # the gain is the same complex number for every mic; averaging it takes the noise down
        got = filters.db(abs(np.mean(spec[k_out, sel] / x)))
        # the same measurement a few bins away, where there is no tone: what it can resolve
        floor = filters.db(max(abs(np.mean(spec[k_out - d, sel] / x)) for d in range(20, 60, 2)))
        f = k_in * 240e3 / NFFT
        want = computed_db(f, rate)
        print(f"    {f / 1e3:6.1f} kHz lands on {k_out * 240 / NFFT:5.1f} kHz at {got:6.1f} dB"
              f" (computed {want:6.1f}, floor {floor:6.1f})")
        assert got < -65


def test_clip(n_mics=64, gain=4):
    """Saturation: the same tones with a gain that drives them far past full scale."""
    bits, *_ = stimulus(n_mics, 0.004, 4.8e6)
    packets = simulate("clip", n_mics, bits, [(20e-6, 0, 1 | gain << 4)], 0.004)
    pcm = stream(packets)
    n, _ = match_model(pcm, bits, 0, gain)
    assert pcm.max() == 32767 and pcm.min() == -32768
    print(f"    {n} samples equal the model, {np.mean(np.abs(pcm) >= 32767):.0%} at the rails")


def test_raw(n_mics=208, **how):
    """Raw PDM: at 4.8 MHz up to 128 mics, above that the gateware goes to 3.84 by itself."""
    rate = int(n_mics > 128)
    fs = filters.RATES[rate]
    bits, _ = stimulus(n_mics, 0.0035, fs)
    packets = simulate(f"raw{n_mics}{how.get('top', '')}", n_mics, bits, [(20e-6, 0, 3)], 0.003,
                       **how)
    got = stream(packets)
    assert packets[0].raw and packets[0].rate == rate and packets[0].channels == n_mics
    assert find_rows(got, bits) is not None, "raw bits differ from the stimulus"
    print(f"    {len(packets)} packets, {len(got)} PDM periods x {n_mics} mics at {fs / 1e6} MHz"
          " equal the stimulus")


def test_start(n_mics=32, periods=300):
    """MIC_START: 2.4 MHz after reset and again after a write to register 2, then full speed."""
    bits, _ = stimulus(n_mics, 0.0012, 4.8e6)
    edges = BUILD / "run/start/edges"
    # streaming is asked for while the mics are still starting
    packets = simulate("start", n_mics, bits, [(20e-6, 0, 3), (500e-6, 2, 0)], 0.0009,
                       start=periods, edges=edges)
    t, level = np.loadtxt(edges).T
    assert (np.abs(np.diff(level)) == 1).all()
    width = np.diff(t)
    assert width.min() > 98, f"a pulse of {width.min()} ns"      # no runt at either switch
    period = np.diff(t[level == 1])
    slow = np.abs(period - 40 / CLK * 1e9) < 1
    fast = np.abs(period - 20 / CLK * 1e9) < 1
    runs = [len(r) for r in "".join("s" if x else " " for x in slow).split()]
    assert runs == [periods - 1, periods - 1] or runs == [periods - 1, periods], runs
    assert slow[0] and fast[-1] and (~slow & ~fast).sum() <= 3    # the joins
    assert packets[0].time > 40 * periods, "streamed before the start was over"
    parts = [[packets[0]]]
    for a, b in zip(packets, packets[1:]):
        if b.time - a.time != 20 * len(a.data):
            parts.append([])
        parts[-1].append(b)
    assert len(parts) == 2 and parts[1][0].time - parts[0][-1].time > 40 * periods
    for part in parts:
        assert find_rows(np.concatenate([p.data for p in part]), bits) is not None
    print(f"    {periods} periods at 2.4 MHz, twice; shortest pulse {width.min():.0f} ns;"
          f" {len(packets)} packets, none during a start")


def phy_words(packets, start, end):
    """The status words of the packets stamped within [start, end) seconds."""
    return {p.status_addr: p.status_data for p in packets if start * CLK <= p.time < end * CLK}


def test_phy():
    """MDIO against the PHY model: status in the stream, the host's register access, link loss, a
    100 Mbit/s link and a PHY that stops answering. The samples must not notice any of it."""
    bits, _ = stimulus(208, 0.015, 4.8e6)
    led = BUILD / "run/phy/led"
    read, write, phy = rx.REG_MDIO, rx.REG_MDIO_DATA, 1 << 8
    packets = simulate("phy", 208, bits, [
        (20e-6, 0, 1),
        (2.0e-3, "idle", 7),
        (2.5e-3, read, phy | 2),
        (4.0e-3, write, 0x0101), (4.05e-3, read, 0x8000 | phy | 4),
        (5.2e-3, read, phy | 4),
        (6.0e-3, "link", 0), (8.0e-3, "link", 1),
        (10.0e-3, "speed", 100), (11.5e-3, "speed", 1000),
        (13.0e-3, "phy", -1),
    ], 0.015, led=led)

    state = lambda **k: k["phy"] << 8 | 32 | k["full"] << 4 | k["speed"] << 2 | k["link"] << 1 | k["answered"]
    up = state(phy=1, full=1, speed=2, link=1, answered=1)
    s = phy_words(packets, 1.0e-3, 2.0e-3)
    assert (s[48], s[49], s[50]) == (up, 0, 0), s
    print(f"    {rx.phy_text(s)}")
    s = phy_words(packets, 3.2e-3, 4.0e-3)
    assert s[50] == 7 and s[52] == 0x001C and s[51] & 0xdfff == 0x4000 | phy | 2, s

    # the host's side of the register access, on the packets that came of it
    for at, reg, want in ((2.5e-3, 2, 0x001C), (5.2e-3, 4, 0x0101)):
        sent = []
        replay = iter(p for p in packets if p.time >= (at - 0.9e-3) * CLK)
        got = rx.mdio(lambda a, v: sent.append((a, v)), lambda: next(replay), reg)
        assert (got, sent) == (want, [(rx.REG_MDIO, phy | reg)]), (got, sent)
    print("    register 2 read, register 4 written and read back")

    s = phy_words(packets, 7.6e-3, 8.0e-3) | phy_words(packets, 7.0e-3, 8.0e-3)
    assert s[48] == state(phy=1, full=0, speed=0, link=0, answered=1) and s[49] == 1, s
    assert phy_words(packets, 9.1e-3, 10.0e-3)[48] == up

    gap = [p for p in packets if 10.05e-3 * CLK <= p.time < 11.5e-3 * CLK]
    assert not gap, f"{len(gap)} packets sent at 100 Mbit/s"
    cut = next(i for i, p in enumerate(packets) if p.time >= 11.5e-3 * CLK)
    for part in (packets[:cut], packets[cut:]):
        n, _ = match_model(stream(part), bits, 0, 0)
        print(f"    {len(part)} packets, {n} samples equal the model")
    assert packets[cut].time < 11.6e-3 * CLK and packets[-1].time > 14.9e-3 * CLK

    s = phy_words(packets, 14.0e-3, 15.0e-3)
    assert s[48] & 0xff == 32 and s[49] == 2 and s[50] == 7, s
    print(f"    {rx.phy_text(s)}")

    t, on = np.loadtxt(led).T
    at = lambda ms: int(on[np.searchsorted(t, ms * 1e6) - 1])
    got = [at(ms) for ms in (5, 7.5, 9.5, 11, 12.5, 14.5)]
    assert got == [1, 0, 1, 0, 1, 1], f"LED {got}"


def test_physcan():
    """top_i5 does not know its PHY's address: the search for it, and none answering at all."""
    bits, _ = stimulus(32, 0.015, 4.8e6)
    stream_on = (20e-6, 0, 1)
    packets = simulate("physcan", 32, bits, [stream_on, (7.0e-3, "phy", 9), (7.0e-3, rx.REG_PHY_ADDRESS, 9)],
                       0.015, top="top_i5", phy=3)
    for start, end, address in ((1.0e-3, 7.0e-3, 3), (8.0e-3, 15.0e-3, 9)):
        s = phy_words(packets, start, end)
        assert s[48] == address << 8 | 0x3b, (hex(s[48]), address)
        print(f"    {rx.phy_text(s)}")
    packets = simulate("nophy", 32, bits, [stream_on], 0.008, top="top_i5", phy=-1)
    s = phy_words(packets, 1.0e-3, 8.0e-3)
    assert s[48] & 0xff == 32 and s[49] == 0, hex(s[48])
    print(f"    {rx.phy_text(s)}")
    match_model(stream(packets), bits[:int(0.008 * 4.8e6)], 0, 0)


def test_ulpi():
    """rtl/ulpi.v alone, its bus free, and taken by the chip more and more often."""
    exe = build(0, "ulpi")
    for accesses, noise, delay in ((20000, 0, 3.5), (200000, 0.02, 3.5), (200000, 0.2, 1.0), (100000, 0.3, 2)):
        said = subprocess.run([exe, str(accesses), str(noise), str(delay)], capture_output=True, text=True)
        assert not said.returncode, said.stderr
        print(f"    {said.stdout}", end="")


def test_tile():
    """What only the small board has: plugs, USB3320, DBG, UART (tb.cpp looks at it), the PHY's power."""
    files = {name: BUILD / f"run/tile/{name}" for name in ("power", "dbg")}
    power, usb, ulpi = rx.REG_POWER, rx.REG_USB, rx.REG_ULPI
    ms = 1e-3
    packets = simulate("tile", 32, np.zeros((1, 32), np.uint8), [
        (20e-6, 0, 1), (30e-6, usb, 2), (1 * ms, "vbus", 1), (1 * ms, "car", 1),
        (8.6 * ms, usb, 3), (9.0 * ms, ulpi, 0x8000 | 0x16 << 8 | 0xA0),
        (9.1 * ms, ulpi, 0x8000 | 0x17 << 8 | 0x0F), (9.2 * ms, ulpi, 0x16 << 8), (9.3 * ms, "line", 1),
        (17 * ms, ulpi, 0),
        (23.2 * ms, "uart", 0), (23.3 * ms, "uart", 1), (23.5 * ms, "car", 0),
        (24 * ms, power, 1), (26 * ms, "vbus", 0),                  # off by hand, on by pulling the plug
        (34 * ms, "vbus", 1), (35 * ms, power, 6), (36 * ms, "link", 0),        # off by itself
        (40 * ms, "link", 1), (41 * ms, "vbus", 0)], 0.044, top="top_tile", **files)
    words = lambda start, end: [phy_words(packets, start * ms, end * ms).get(a) for a in range(56, 60)]
    assert words(2, 8.5) == [0b00011, 0, 0, 0], words(2, 8.5)
    board, access, line, clock = words(10.5, 16.9)
    assert (board, access, line & 0xff) == (0b01011, 1 << 14 | 0x16 << 8 | 0xAF, 0x4D) and abs(clock - 5120) <= 1, \
        [hex(w) for w in (board, access, line, clock)]
    assert words(17.1, 23.2)[1] == 0x24                             # Microchip's number, low byte
    print("    USB3320: scratch register written, bits set, read back; its number; line state; 60 MHz")
    assert words(27.5, 33.9)[0] == 0b01000

    t, value = np.loadtxt(files["power"]).T
    assert value.astype(int).tolist() == [0x1840, 0x1040, 0x1840, 0x1040], [hex(int(v)) for v in value]
    assert (np.array([24, 26, 37.4, 41]) < t / 1e6).all() and (t / 1e6 < [24.5, 27, 39, 42]).all(), t / 1e6
    at = np.array([p.time for p in packets]) / CLK * 1e3
    for off, on in t.reshape(2, 2) / 1e6:
        assert not ((at > off + 0.1) & (at < on)).any() and (at > on).any(), "streamed without the PHY"
    print(f"    PHY off at {t[0] / 1e6:.2f} and {t[2] / 1e6:.2f} ms, on at {t[1] / 1e6:.2f} and {t[3] / 1e6:.2f}")

    t, driven, level = np.loadtxt(files["dbg"]).T
    assert set(driven) == {0, 3} and (np.diff(driven) != 0).sum() == 2
    start, end = t[np.flatnonzero(np.diff(driven)) + 1] / 1e6
    assert 1 < start < 2.5 and abs(end - 23.5) < 2e-5, (start, end)
    mark = level.astype(int) & 1
    edges = t[1:][np.diff(mark) != 0] / 1e6
    assert np.abs(edges - np.array([1, 2]) * 2**20 / CLK * 1e3).max() < 1e-3, edges
    print(f"    DBG driven only while the carrier feeds: {start:.2f} to {end:.5f} ms")


def usb_host(name, writes, seconds, bits=np.zeros((1, 32), np.uint8), **how):
    """The small board at a USB host (sim/usb_host.h), plugged in at 50 us. Returns the bulk transfers as [(ms,
    bytes)], the packets that came by the network, the control transfers {setup: answer, None if refused}, and
    what the host counted."""
    files = {k: BUILD / f"run/{name}/{k}" for k in ("usb", "usbctl")}
    packets, said = simulate(name, 32, bits, [(50e-6, "vbus", 1), *writes], seconds, top="top_tile", said=True,
                             **files, **how)
    data, at, transfers = files["usb"].read_bytes(), 0, []
    while at < len(data):
        n, us = struct.unpack_from("<II", data, at)
        transfers.append((us / 1e3, data[at + 8:at + 8 + n]))
        at += 8 + n
    answers = {}
    for line in files["usbctl"].read_text().splitlines():
        setup, how, answer = line.split(" ")
        answers[bytes.fromhex(setup)] = bytes.fromhex(answer) if how == "ok" else None
    words = said.split()
    return transfers, packets, answers, dict(zip(words[::2], map(int, words[1::2])))


def usb_write(ms, register, value):
    return ms * 1e-3, "write", register << 16 | value


# the board shows itself after some 0.8 ms, is asked and configured by the host within 6
USB_ON = [usb_write(6.5, rx.REG_POWER, 5), usb_write(6.6, rx.REG_CTRL, 1)]


def pauses(*times):
    """The host fetches nothing from `start` on for `length`, ms."""
    return [(t * 1e-3, "polls", on) for start, length in times for t, on in ((start, 0), (start + length, 1))]


def usb_said(packets):
    return {p.status_addr: p.status_data for p in packets}


def test_usb():
    """From the microphones' pins through the USB3320's bus to a host: how the board presents itself, then the
    sound at full rate while the host keeps stopping for 0.5 ms, and once for 2.5 ms. The network chip is off."""
    bits, k = stimulus(32, 0.0325, 4.8e6)
    power = BUILD / "run/usb/power"
    gaps = [(t, 0.5) for t in np.arange(8, 24, 1.5)] + [(25, 2.5)]
    transfers, packets, answers, count = usb_host("usb", USB_ON + pauses(*gaps), 0.032, bits, power=power)
    ask = lambda *setup: answers[struct.pack("<BBHHH", *setup)]
    device, config = ask(0x80, 6, 0x0100, 0, 18), ask(0x80, 6, 0x0200, 0, 255)
    vid, pid = struct.unpack_from("<HH", device, 8)
    assert device[:8] == bytes([18, 1, 0, 2, 0, 0, 0, 64]) and len(config) == config[2] == 25
    assert config[9:] == bytes([9, 4, 0, 0, 1, 255, 255, 255, 0, 7, 5, 0x81, 2, 0, 2, 255]), config.hex()
    name = ask(0x80, 6, 0x0302, 0x409, 255)[2:].decode("utf-16-le")
    assert ask(0x80, 6, 0x03EE, 0, 18)[2:16].decode("utf-16-le") == "MSFT100"
    assert b"WINUSB" in ask(0xC0, 0x20, 0, 4, 40) and ask(0x80, 6, 0x0700, 0, 9) is None
    guid = ask(0xC1, 0x20, 0, 5, 1024)
    assert len(guid) == guid[0] and "{8ce4c9fb".encode("utf-16-le") in guid and guid.endswith(b"}\0\0\0\0\0")
    print(f"    {vid:04x}:{pid:04x} '{name}', {2 * config[8]} mA, high speed; answers after at most {count['slowest']}"
          " of 14 clocks")
    got = [rx.parse(data) for _, data in transfers]
    assert got[0].seq == 0
    pcm = stream(got)
    n, _ = match_model(pcm, bits, 0, 0)
    ms = np.array([t for t, _ in transfers])
    status = usb_said(got)
    assert status[2] == 0 and count["retries"] == 0 and ms[-1] > 31.8
    assert status[rx.ST_BOARD] == 0b101101101, bin(status[rx.ST_BOARD])
    print(f"    {len(got)} packets, {n} samples of 32 microphones equal the model; the host stopped {len(gaps)} times;"
          f" {np.diff(ms).max():.2f} ms without a packet, at most {status[rx.ST_WAITED]} of 32 waited, none lost")
    fast = (ms > 27.5) & (ms < 28.2)
    print(f"    after the long stop {8e-3 * sum(len(d) for (_, d), f in zip(transfers, fast) if f) / 0.7:.0f} Mbit/s,"
          f" at most {count['most']} packets in a microframe")
    t, value = np.loadtxt(power, ndmin=2)[0]
    assert not packets and value == 0x1840 and 6.5 < t / 1e6 < 7.5


def test_usb_raw():
    """The fuller stream, raw PDM, and both ways at once, which only who asks for it gets."""
    bits, _ = stimulus(32, 0.0155, 4.8e6)
    transfers, packets, _, _ = usb_host("usbraw", [
        (20e-6, rx.REG_CTRL, 3), (6.5e-3, rx.REG_POWER, 0b1100)] + pauses((9, 0.5), (10.5, 2)), 0.015, bits)
    got = [rx.parse(data) for _, data in transfers]
    raw, net = stream(got), stream(packets)
    assert find_rows(raw, bits) is not None and find_rows(net, bits) is not None
    for way in got, packets:
        said = usb_said(way)
        assert said[1] == 32 and said[2] == 0 and said[rx.ST_BOARD] == 0b101101001, bin(said[rx.ST_BOARD])
    assert got[0].seq == 0 and packets[-1].time - got[-1].time < 30 * 20 * 355
    at = (got[0].time - packets[0].time) // 20
    assert np.array_equal(net[at:at + len(raw)], raw)
    print(f"    {len(got)} packets by USB, {len(packets)} by network, each way with its own numbers; the same"
          f" {len(raw)} PDM periods, equal to the stimulus; the host stopped for 0.5 and 2 ms")


def test_usb_noise():
    """One packet in 50 is spoilt on the cable, either way, and the host goes on asking for registers."""
    bits, _ = stimulus(32, 0.0205, 4.8e6)
    asks = [usb_write(t, rx.REG_ULPI, 0) for t in np.arange(8, 18, 0.5)]
    transfers, _, _, count = usb_host("usbnoise", [(6.4e-3, "broken", 20), *USB_ON, *asks], 0.020, bits)
    got = [rx.parse(data) for _, data in transfers]
    n, _ = match_model(stream(got), bits, 0, 0)
    assert count["retries"] > 20 and count["twice"] > 5 and usb_said(got)[rx.ST_ULPI] & 0xff == 0x24
    print(f"    {count['retries']} tries again, {count['twice']} packets twice: {n} samples equal the model")


def test_usb_plug():
    """What goes wrong in use: a host that stops for too long, sleeps, goes without a word; the plug pulled in the
    middle and put in again."""
    bits, _ = stimulus(32, 0.0505, 4.8e6)
    power = BUILD / "run/usbplug/power"
    transfers, packets, _, count = usb_host("usbplug", [
        (1e-3, rx.REG_CTRL, 1), *USB_ON, *pauses((9, 5)),
        (18e-3, "asleep", 1), (26e-3, "asleep", 0),
        (30.03e-3, "vbus", 0), (34e-3, "vbus", 1), usb_write(41, rx.REG_POWER, 5), usb_write(41.1, 0, 1)],
        0.050, bits, power=power)
    good = []
    for ms, data in transfers:
        try:
            good.append((ms, rx.parse(data)))
        except (ValueError, struct.error):
            good.append((ms, None))
    bad = [ms for ms, p in good if p is None]
    parts = []
    for ms, p in good:
        if p and p.seq == 0:
            parts.append([])
        if p:
            parts[-1].append((ms, p))
    assert len(parts) == 3 and count["resets"] == 2 and len(bad) <= 2, (len(parts), count, bad)
    first = [p for _, p in parts[0]]
    jumps = [(a, b) for a, b in zip(first, first[1:]) if b.seq != a.seq + 1]
    assert len(jumps) == 1
    (a, b), = jumps
    lost = b.seq - a.seq - 1
    assert b.overflow and b.time - a.time == 400 * 22 * (lost + 1) and usb_said(first)[2] == lost
    print(f"    stopped for 5 ms: {lost} packets lost, all counted and told")
    model_of = lambda part: match_model(stream([p for _, p in part]), bits, 0, 0)[0]
    after = [x for x in parts[0] if x[1].seq >= b.seq]
    print(f"    the samples after it ({model_of(after)}), after sleep ({model_of(parts[1])}) and after the plug"
          f" ({model_of(parts[2])}) equal the model; transfers cut short: {len(bad)}")
    assert parts[1][0][0] > 26 and parts[2][0][0] > 41
    t, value = np.loadtxt(power).T
    assert value.astype(int).tolist() == [0x1840, 0x1040, 0x1840], [hex(int(v)) for v in value]
    assert 30 < t[1] / 1e6 < 32
    net = np.array([p.time for p in packets]) / CLK * 1e3
    assert net.min() < 2 and net.max() < 7, "the network streamed too"
    print(f"    network chip off at {t[0] / 1e6:.2f} ms, back at {t[1] / 1e6:.2f}, 0.03 to 0.7 after the plug was pulled;"
          " its stream stopped as USB's began")


def test_usb_test():
    """The counter by which cable and host are tried; then a host for full speed, which gets nothing."""
    transfers, _, _, count = usb_host("usbtest", [usb_write(6.5, rx.REG_USB_TEST, 1), usb_write(9.5, rx.REG_USB_TEST, 0)],
                                      0.011)
    words = np.frombuffer(b"".join(data for _, data in transfers), "<u4")
    assert (words == np.arange(len(words))).all() and len(words) % 4095 == 0
    ms = [t for t, _ in transfers]
    rate = 8e-3 * 16380 * (len(ms) - 1) / (ms[-1] - ms[0])
    assert rate > 300 and count["most"] >= 11
    print(f"    {len(words)} words count up, {rate:.0f} Mbit/s, at most {count['most']} packets in a microframe")
    transfers, _, _, count = usb_host("usbslow", [(1e-5, "hs", 0), usb_write(7, 0x40, 5)], 0.009)
    assert not transfers and count["resets"] == 1 and not count["highspeed"]


def test_usb_made():
    """rtl/usb_device.v is what usb/device.py makes. Needs the group `usb` of pyproject.toml."""
    python = GW.parent / ".venv/bin/python"
    said = subprocess.run([python, GW / "usb/device.py", "--check"], capture_output=True, text=True)
    assert not said.returncode, said.stderr[-2000:]
    print(f"    {said.stdout}", end="")


def test_scene():
    """One source of 40 kHz before the small board as it is drawn, through the gateware, and looked for with
    the positions that the host has for the channels: the way from hole to map is right."""
    f, true = 40e3, scene.direction(20, -12)
    parts = check_board.footprints("tile")
    mics = {}
    for ref, (x, y, pads) in parts.items():
        if re.fullmatch(r"MK\d+", ref):
            mics[2 * int(pads["1"][0][3:]) + (pads["2"][0] == "GND")] = (x - 150, 100 - y)
    drawn = np.array([mics[m] for m in range(32)]) * 1e-3
    n = np.arange(int(0.006 * 4.8e6))[:, None]
    t = (n + 0.5 * (np.arange(32) % 2)) / 4.8e6
    packets = simulate("scene", 32, sigma_delta(0.25 * np.sin(2 * np.pi * f * (t + drawn @ true / scene.C))),
                       [(20e-6, 0, 1)], 0.006, top="top_tile")
    pcm = stream(packets)[240:].astype(float)
    pcm = pcm[:len(pcm) // 6 * 6]                                  # whole periods of 40 kHz
    tone = np.exp(-2j * np.pi * f / 240e3 * np.arange(len(pcm))) @ pcm
    tone *= np.exp(-2j * np.pi * f * scene.HALF_PDM * (np.arange(32) % 2))
    u = np.linspace(-0.7, 0.7, 281)
    grid = np.stack(np.meshgrid(u, u), -1)
    level = np.abs(np.exp(-2j * np.pi * f / scene.C * (grid @ scene.positions(scene.layout(32), 32).T)) @ tone)
    found = grid[np.unravel_index(level.argmax(), level.shape)]
    beam = level.max() / np.abs(tone).sum()
    print(f"    source at {np.degrees(np.arcsin(true)).round(1)} deg, found at {np.degrees(np.arcsin(found)).round(1)},"
          f" {beam:.1%} of what 32 microphones can give")
    assert np.abs(found - true).max() < 0.006 and beam > 0.99


def test_boards():
    """The constraints against the boards as drawn (scripts/check_board.py); a wrong ball is noticed."""
    for board in check_board.MICS:
        assert not (wrong := check_board.differences(board)), wrong
        print(f"    {board}: pins, banks and microphones as drawn")
    for table in (pins.TILE_DATA, pins.TILE_CLOCK, pins.TILE_ULPI):
        table[0], table[1] = table[1], table[0]
        assert len(check_board.differences("tile")) == 2
        table[0], table[1] = table[1], table[0]


# the time stamp of a sound at the microphones, and the host's correction for it
TIMEBASE = r"""
#include <cstdio>
#include "timebase.h"
int main() {
    Timebase t;
    double array, host, stamp;
    int n;
    if (std::scanf("%d %lf", &n, &stamp) != 2) return 1;
    while (n-- && std::scanf("%lf %lf", &array, &host) == 2) t.add(array, host);
    std::printf("%.9f\n", t.host(stamp));
}
"""


def test_pulse(offset=100.0):
    """A pulse of sound at a known time, through the gateware, then the host's conversion."""
    fs, centre = 4.8e6, 6000.0                   # PDM periods: 1.25 ms
    t = np.arange(int(0.0022 * fs))[:, None] + 0.5 * (np.arange(64) % 2)
    bits = sigma_delta(0.5 * np.exp(-0.5 * ((t - centre) / 50) ** 2))
    packets = simulate("pulse", 64, bits, [(20e-6, 0, 1)], 0.0022)
    pcm = stream(packets).astype(float)
    ticks = packets[0].time + 400 * np.arange(len(pcm))
    sent = 20 * centre                           # tick at which the pulse's middle was at the mics
    near = np.abs(ticks - sent - 5000) < 15000
    pcm = pcm[:, ::2]                            # the even mics sample on the whole periods
    stamp = (pcm[near] * ticks[near, None]).sum(0) / pcm[near].sum(0)
    assert np.ptp(stamp) < 10 and pcm[near].max() > 10000, "no clean pulse"
    stamp = stamp.mean()
    print(f"    stamped {(stamp - sent) / CLK * 1e6:.3f} us after the sound")

    out = BUILD / "run/pulse"
    (out / "time.cpp").write_text(TIMEBASE)
    subprocess.run(["g++", "-std=c++17", "-I", GW.parent / "host/src/engine", out / "time.cpp",
                    "-o", out / "time"], check=True)
    # each packet arrives `offset` after its last sample was stamped, on the host's clock
    ends = [(p.time + 400 * len(p.data)) / CLK for p in packets]
    said = subprocess.run([out / "time"], input=f"{len(ends)} {stamp / CLK:.12f} "
                          + " ".join(f"{e:.9f} {e + offset:.9f}" for e in ends),
                          check=True, capture_output=True, text=True).stdout
    late = float(said) - (sent / CLK + offset)
    print(f"    the host's time of it is off by {late * 1e6:+.3f} us")
    assert abs(late) < 0.1e-6


def find_rows(got, bits):
    for lag in range(len(bits) - len(got)):
        if np.array_equal(got[:4], bits[lag:lag + 4]):
            return lag if np.array_equal(got, bits[lag:lag + len(got)]) else None


def test_sampling(rate, label):
    """Sweep the sampling point, raw data. A mic may read noise when sampled badly, but must never
    read its partner, and the default point must be exact.

    d is the whole round trip: FPGA output, clock buffer, traces and FPGA input."""
    n = 64
    fs = filters.RATES[rate]
    mic = dict(fast=dict(d=3, drive=18, valid=25, jitter=1),
               slow=dict(d=14, drive=35, valid=100, jitter=1))[label]
    bits = np.random.default_rng(3 + rate).integers(0, 2, (int(0.0016 * fs), n), np.uint8)
    results = {}
    for off in (0, 10, 12, 16, 19, 21, 22, 23, 26, 28, 63):
        writes = [(20e-6 + 3e-6 * g, 0x10 + g, off) for g in range(4)]
        writes.append((60e-6, 0, 3 | rate << 2))
        packets = simulate(f"s{rate}{label}{off}", n, bits, writes, 0.0011 if rate else 0.0009, **mic)
        assert packets[0].raw and packets[0].rate == rate
        results[off] = raw_score(packets, bits)
    print(f"    {fs / 1e6} MHz, {label} mics: offset(effective):wrong mics/partner-like")
    print("     ", " ".join(f"{o}({e}):{w}/{p}" for o, (e, w, p) in results.items()))
    top = 27 if rate else 23
    assert all(p == 0 for _, _, p in results.values()), "a mic read its partner"
    assert all(10 <= e <= top for e, _, _ in results.values()), "clamp"
    assert results[23][1] == 0, "default point is not clean"


def raw_score(packets, bits):
    """(effective offset, mics not equal to the stimulus, mics matching their partner instead)"""
    got = np.concatenate([p.data for p in packets])
    status = {p.status_addr: p.status_data for p in packets}
    # the lag with the most agreeing bits, all lags at once: a correlation of the bits as +-1
    size = 2 ** int(np.ceil(np.log2(len(bits) + len(got))))
    x, y = (np.fft.rfft(2.0 * v - 1, size, axis=0) for v in (got, bits))
    matches = np.fft.irfft((x.conj() * y).sum(axis=1), size)[:len(bits) - len(got)]
    lag = int(np.argmax(np.round(matches)))
    agree = (got == bits[lag:lag + len(got)]).mean(axis=0)
    seg = bits[lag:lag + len(got)]
    partner = (got == seg[:, np.arange(seg.shape[1]) ^ 1]).mean(axis=0)
    return status.get(16, -1), int((agree < 1).sum()), int((partner > 0.75).sum())


HOST_PRINT = """
#include <cstdio>
#include <cstdlib>
#include "array.h"
int main(int, char** v) {
    const Array a = load_array(v[1], atoi(v[2]));
    for (int i = 0; i < a.size(); i++) printf("%.6f %.6f\\n", a.x[i], a.y[i]);
}
"""


def test_channels():
    """Table, constraints and host agree on which microphone is which channel, for every build; no
    signal is in a bank of another voltage.

    The gateware's part, port i -> channels 2i (drives after the rising edge, SELECT = VDD) and
    2i + 1, is what the simulations check."""
    table, balls, _ = wiring.make()
    assert wiring.CSV.read_text() == table and wiring.WIRING.read_text() == balls, \
        "docs/array-208*.csv are not what scripts/wiring.py makes: run it"
    rows, p = wiring.read_positions()
    at = {(int(r[5]), int(r[6])): p[k] for k, r in enumerate(rows)}       # (line, select): mm
    assert sorted(at) == [(n, s) for n in range(104) for s in (0, 1)]
    wired = [r.split(",") for r in balls.splitlines() if r[0].isdigit()]
    line_of = {r[3]: int(r[0]) for r in wired}
    clock_of = {r[7]: int(r[1]) for r in wired}
    assert len(line_of) == 104 and len(clock_of) == 13 and not set(line_of) & set(clock_of)

    out = BUILD / "host"
    out.mkdir(parents=True, exist_ok=True)
    engine = GW.parent / "host/src/engine"
    (out / "print.cpp").write_text(HOST_PRINT)
    subprocess.run(["g++", "-std=c++17", "-I", engine, out / "print.cpp", engine / "array.cpp",
                    "-o", out / "print"], check=True)

    readme = (GW / "README.md").read_text()
    for board in ("array", "tile"):
        assert pins.bank_table(board) in readme, f"README's table is not what pins.py --table --board {board} prints"
    for board, ball, wrong in (("i5", "E2", "LVCMOS18"), ("array", "L16", "LVCMOS25")):
        try:
            pins.check(board, {"x": (ball, wrong, "")})
        except AssertionError:
            continue
        raise AssertionError(f"pins.py lets {wrong} onto {ball} of {board}")
    subprocess.run([sys.executable, "-B", GW / "scripts/pins.py", "--board", "i5"], check=True,
                   capture_output=True)

    for n in wiring.BUILDS:
        lpf = subprocess.run([sys.executable, "-B", GW / "scripts/pins.py", str(n)], check=True,
                             capture_output=True, text=True).stdout
        site = dict(re.findall(r'LOCATE COMP "(.+?)" SITE "(.+?)";', lpf))
        clocks = [site.pop(f"pdm_clk[{g}]") for g in range(13)]
        assert [clock_of[b] for b in clocks] == list(range(13)), "clock outputs and buffers"
        lines = [line_of[site[f"pdm_d[{i}]"]] for i in range(n // 2)]
        assert f"pdm_d[{n // 2}]" not in site
        # channel order of the stream, from the constraints and the table; the camera's x is mirrored
        want = np.array([at[line, select] for line in lines for select in (1, 0)])
        want = want * [-1e-3, 1e-3]
        printed = subprocess.run([out / "print", wiring.CSV, str(n)], check=True,
                                 capture_output=True, text=True).stdout
        host = np.array([line.split() for line in printed.splitlines()], float)
        for who, got in (("host/src/engine/array.cpp", host),
                         ("host/sim.py", scene.positions(wiring.CSV, n))):
            assert got.shape == want.shape and np.abs(got - want).max() < 1e-6, \
                f"{who} orders the {n} build's channels differently"
        print(f"    build {n}: {n} channels on {n // 2} ports agree in constraints, host and sim.py")


# name: ((N_MICS, top, MIC_START) to build, function, arguments)
def _case(func, n_mics, top="top", start=0, **kwargs):
    return (n_mics, top, start), func, dict(n_mics=n_mics, **kwargs)


TESTS = {
    "channels": (None, test_channels, {}),
    "pcm208": _case(test_pcm, 208, d=14, drive=35, valid=100, jitter=1),
    "pcm128": _case(test_pcm, 128, rate=1, gain=1, name="pcm128", dead=False),
    "pcm64": _case(test_pcm, 64, gain=1, name="pcm64", dead=False),
    "pcm100": _case(test_pcm, 100, name="pcm100"),       # the last group of lines is partial
    "i5pcm": ((32, "top_i5", 0), test_pcm, dict(n_mics=32, name="i5pcm", top="top_i5")),
    "i5raw": ((32, "top_i5", 0), test_raw, dict(n_mics=32, top="top_i5")),
    "boards": (None, test_boards, {}),
    "tilepcm": ((32, "top_tile", 0), test_pcm, dict(n_mics=32, name="tilepcm", top="top_tile")),
    "tileraw": ((32, "top_tile", 0), test_raw, dict(n_mics=32, top="top_tile")),
    "tile": ((32, "top_tile", 0), test_tile, {}),
    "scene": ((32, "top_tile", 0), test_scene, {}),
    "ulpi": ((0, "ulpi", 0), test_ulpi, {}),
    **{name: ((32, "top_tile", 0), func, {}) for name, func in (
        ("usb", test_usb), ("usbraw", test_usb_raw), ("usbnoise", test_usb_noise), ("usbplug", test_usb_plug),
        ("usbtest", test_usb_test))},
    "usbmade": (None, test_usb_made, {}),
    "raw32": _case(test_raw, 32),
    "raw100": _case(test_raw, 100),
    "raw128": _case(test_raw, 128),                      # the fullest link at 4.8 MHz
    "raw208": _case(test_raw, 208),
    "start": ((32, "top", 300), test_start, {}),
    "phy": ((208, "top", 0), test_phy, {}),
    "physcan": ((32, "top_i5", 0), test_physcan, {}),
    "pulse": ((64, "top", 0), test_pulse, {}),
    "alias480": ((208, "top", 0), test_alias, dict(rate=0)),
    "alias384": ((208, "top", 0), test_alias, dict(rate=1)),
    "clip": _case(test_clip, 64),
    **{f"sample{'480' if rate == 0 else '384'}{label}":
       ((64, "top", 0), test_sampling, dict(rate=rate, label=label))
       for rate in (0, 1) for label in ("fast", "slow")},
}


def run_test(name):
    _, func, kwargs = TESTS[name]
    out, t = io.StringIO(), time.monotonic()
    ok = True
    with contextlib.redirect_stdout(out), locked(BUILD / "run" / name):
        try:
            func(**kwargs)
        except Exception:
            ok = False
            print(traceback.format_exc())
    return ok, out.getvalue(), time.monotonic() - t


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("tests", nargs="*", help=" ".join(TESTS))
    ap.add_argument("-j", "--jobs", type=int, default=4)
    args = ap.parse_args()
    names = args.tests or list(TESTS)
    if unknown := set(names) - set(TESTS):
        ap.error(f"no such test: {' '.join(sorted(unknown))}")
    t = time.monotonic()
    with concurrent.futures.ProcessPoolExecutor(args.jobs) as pool:
        configs = dict.fromkeys(TESTS[n][0] for n in names if TESTS[n][0])
        if configs:
            list(pool.map(build, *zip(*configs)))
        print(f"built {len(configs)} simulators in {time.monotonic() - t:.0f} s", flush=True)
        jobs = {pool.submit(run_test, n): n for n in names}
        failed = []
        for job in concurrent.futures.as_completed(jobs):
            ok, text, seconds = job.result()
            print(f"{jobs[job]}: {'pass' if ok else 'FAIL'} ({seconds:.0f} s)\n{text}", end="", flush=True)
            if not ok:
                failed.append(jobs[job])
    print(f"{len(names) - len(failed)} of {len(names)} passed in {time.monotonic() - t:.0f} s"
          + (f"; FAILED: {' '.join(failed)}" if failed else ""))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
