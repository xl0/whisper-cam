#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Receive the array's stream, and control the gateware. Needs numpy.

    whisper_rx.py [--fpga 192.168.77.255] [--seconds 5] [--raw] [--rate384] [--gain 0]
                  [--offset HC] [--save out.npy]

Sends the control packets (the FPGA streams to whoever sent the last one), then receives, counts
lost packets and prints the levels and the bad-microphone list. Formats: ../README.md.
"""
import argparse
import socket
import struct
import time
from dataclasses import dataclass

import numpy as np

CONTROL_PORT = 5000
HEADER = struct.Struct("<2sBBHHIIHHHHH")
REG_CTRL, REG_CLEAR, REG_OFFSET = 0x00, 0x01, 0x10
CLOCK_HZ = 96e6


@dataclass
class Packet:
    raw: bool
    channels: int
    seq: int
    time: int          # 96 MHz ticks
    gain: int
    rate: int          # 0: PDM 4.8 MHz, 1: 3.84 MHz
    overflow: bool     # packets were dropped before this one
    bad: int           # number of bad microphones
    status_addr: int
    status_data: int
    data: np.ndarray   # (records, channels): int16 samples, or 0/1 PDM bits if raw


def control_payload(addr, value):
    return struct.pack("<2sHH", b"WC", addr, value)


def parse(payload):
    magic, version, fmt, channels, records, seq, t_lo, t_hi, flags, bad, addr, value = \
        HEADER.unpack_from(payload)
    if magic != b"WC" or version != 1:
        raise ValueError("not a version 1 stream packet")
    body = payload[HEADER.size:]
    if fmt == 1:
        rows = np.frombuffer(body, np.uint8).reshape(records, -1)
        data = np.unpackbits(rows, axis=1, bitorder="little")[:, :channels]
    else:
        data = np.frombuffer(body, "<i2").reshape(records, channels)
    return Packet(fmt == 1, channels, seq, t_lo | t_hi << 32, flags & 7, flags >> 8 & 1,
                  bool(flags >> 9 & 1), bad, addr, value, data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--fpga", default="192.168.77.255", help="where to send control (broadcast)")
    ap.add_argument("--seconds", type=float, default=5)
    ap.add_argument("--raw", action="store_true", help="raw PDM, at 4.8 MHz; 3.84 with --rate384 or above 128 mics")
    ap.add_argument("--rate384", action="store_true", help="PCM with the PDM clock at 3.84 MHz")
    ap.add_argument("--gain", type=int, default=0, choices=range(8), help="times 2**GAIN")
    ap.add_argument("--offset", type=int, help="sampling point of all groups, half clocks (5.2 ns)")
    ap.add_argument("--save", help="write the samples to this .npy file")
    args = ap.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    # as much as the system allows; raise net.core.rmem_max if packets get lost
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 64 << 20)
    sock.bind(("", 0))
    sock.settimeout(1)

    def write(addr, value):
        sock.sendto(control_payload(addr, value), (args.fpga, CONTROL_PORT))

    # receive into one buffer; parsing waits until the end so that it cannot cause losses. It is
    # allocated before the stream starts: clearing this much memory takes long enough to overflow.
    size = 1472
    buf = bytearray(int(args.seconds * 85000 + 1000) * size)

    if args.offset is not None:
        for group in range(13):
            write(REG_OFFSET + group, args.offset)
    ctrl = 1 | args.raw << 1 | args.rate384 << 2 | args.gain << 4
    write(REG_CTRL, 0)
    write(REG_CTRL, ctrl)

    view, lengths, end = memoryview(buf), [], time.monotonic() + args.seconds
    try:
        while time.monotonic() < end and (len(lengths) + 1) * size <= len(buf):
            lengths.append(sock.recv_into(view[len(lengths) * size:], size))
    except TimeoutError:
        print("the stream stopped" if lengths else "no packets")
    finally:
        write(REG_CTRL, 0)
    if not lengths:
        return

    packets = [parse(bytes(view[i * size:i * size + n])) for i, n in enumerate(lengths)]
    packets = [p for p in packets if p.raw == args.raw]
    lost = sum((b.seq - a.seq - 1) & 0xffffffff for a, b in zip(packets, packets[1:]))
    data = np.concatenate([p.data for p in packets])
    status = {p.status_addr: p.status_data for p in packets}
    bad = [16 * w + b for w in range(13) for b in range(16) if status.get(32 + w, 0) >> b & 1]
    print(f"{len(packets)} packets, {lost} lost, {status.get(2, 0)} dropped in the FPGA")
    print(f"{len(data)} records of {data.shape[1]} channels")
    print(f"sampling points in use: {[status[16 + g] for g in range(13) if status.get(16 + g)]}")
    print(f"bad microphones: {bad or 'none'}")
    if not args.raw:
        level = 20 * np.log10(np.maximum(data.std(axis=0), 1e-3) / 32768)
        print(f"rms level, dBFS: median {np.median(level):.1f}, "
              f"min {level.min():.1f} (mic {level.argmin()}), max {level.max():.1f} (mic {level.argmax()})")
    if args.save:
        np.save(args.save, data)


if __name__ == "__main__":
    main()
