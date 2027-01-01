#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Receive the array's stream, and control the gateware. Needs numpy.

    whisper_rx.py [--fpga 192.168.77.255] [--seconds 5] [--raw] [--rate384] [--gain 0]
                  [--offset HC] [--save out.npy] [--mdio REG[=VALUE]] [--phy-address N]
                  [--write ADDRESS=VALUE ...]

Sends the control packets (the FPGA streams to whoever sent the last one), then receives, counts
lost packets and prints the levels, the bad-microphone list and the PHY's state. --mdio reads or
writes a register of the PHY instead. --write: control writes after the stream has begun, one after
the other; what the small board and its USB chip answered is printed at the end. Formats: ../README.md.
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
REG_MDIO_DATA, REG_MDIO, REG_PHY_ADDRESS = 0x30, 0x31, 0x32
REG_POWER, REG_USB, REG_ULPI, REG_USB_TEST = 0x40, 0x41, 0x42, 0x43      # the small board's
ST_PHY, ST_LOSSES, ST_ERRORS, ST_MDIO, ST_MDIO_DATA = range(48, 53)
ST_BOARD, ST_ULPI, ST_LINE, ST_CLOCK, ST_WAITED = range(56, 61)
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


def phy_text(status):
    """The PHY's words of the stream's status fields, {address: value}."""
    v = status.get(ST_PHY)
    if v is None:
        return "PHY: nothing heard of it"
    if not v & 1:
        return f"PHY: no answer on MDIO (address {v >> 8 & 31})"
    speed = ("10 Mbit/s", "100 Mbit/s", "1000 Mbit/s", "speed not negotiated")[v >> 2 & 3]
    link = f"{speed} {'full' if v & 16 else 'half'} duplex" if v & 2 else "no link"
    return (f"PHY {v >> 8 & 31}: {link}; link lost {status.get(ST_LOSSES, 0)} times, "
            f"{status.get(ST_ERRORS, 0)} idle errors")


def board_text(status):
    """The small board's own words."""
    v, chip = status.get(ST_BOARD, 0), status.get(ST_ULPI, 0)
    on = [name for i, name in enumerate(("Data plugged", "carrier feeds", "PHY told to be off", "USB chip on", None, "USB host there",
                                         "high speed", "suspended", "stream over USB")) if name and v >> i & 1]
    return (f"board: {', '.join(on) or 'nothing plugged'}; USB chip: {status.get(ST_CLOCK, 0) * 8 * CLOCK_HZ / 65536e6:.2f} MHz, "
            f"register 0x{chip >> 8 & 63:02x} {'written' if chip >> 15 else 'read'}: 0x{chip & 255:02x}")


def mdio(write, packet, reg, value=None):
    """Read, or with a value write, a register of the PHY through the gateware. write(address,
    value) sends a control packet; packet() returns the next stream packet, which must be coming.
    Returns what was read; raises if the PHY did not answer."""
    def status(addr, ok=lambda v: True):
        for _ in range(100_000):        # over a second of the fastest stream
            p = packet()
            if p.status_addr == addr and ok(p.status_data):
                return p.status_data
        raise TimeoutError(f"status {addr} did not come: control packet lost?")

    phy = status(ST_PHY) >> 8 & 31
    toggle = status(ST_MDIO) >> 13 & 1
    if value is not None:
        write(REG_MDIO_DATA, value)
    write(REG_MDIO, (value is not None) << 15 | phy << 8 | reg)
    echo = status(ST_MDIO, lambda v: v >> 13 & 1 != toggle)
    if value is None:
        if not echo >> 14 & 1:
            raise OSError(f"the PHY at {phy} did not answer")
        return status(ST_MDIO_DATA)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--fpga", default="192.168.77.255", help="where to send control (broadcast)")
    ap.add_argument("--seconds", type=float, default=5)
    ap.add_argument("--raw", action="store_true", help="raw PDM, at 4.8 MHz; 3.84 with --rate384 or above 128 mics")
    ap.add_argument("--rate384", action="store_true", help="PCM with the PDM clock at 3.84 MHz")
    ap.add_argument("--gain", type=int, default=0, choices=range(8), help="times 2**GAIN")
    ap.add_argument("--offset", type=int, help="sampling point of all groups, half clocks (5.2 ns)")
    ap.add_argument("--save", help="write the samples to this .npy file")
    ap.add_argument("--mdio", metavar="REG[=VALUE]", help="read or write a register of the PHY")
    ap.add_argument("--phy-address", type=int, help="where the gateware shall look for the PHY")
    ap.add_argument("--write", nargs="+", default=[], metavar="ADDRESS=VALUE", help="e.g. 0x41=3 0x42=0x96A5 0x42=0x1600")
    args = ap.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    # as much as the system allows; raise net.core.rmem_max if packets get lost
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 64 << 20)
    sock.bind(("", 0))
    sock.settimeout(1)

    def write(addr, value):
        sock.sendto(control_payload(addr, value), (args.fpga, CONTROL_PORT))

    if args.phy_address is not None:
        write(REG_PHY_ADDRESS, args.phy_address)
    if args.mdio:
        reg, _, value = args.mdio.partition("=")
        write(REG_CTRL, 1)          # the answer comes in the stream
        try:
            got = mdio(write, lambda: parse(sock.recv(1472)), int(reg, 0),
                       int(value, 0) if value else None)
        finally:
            write(REG_CTRL, 0)
        if got is not None:
            print(f"register {int(reg, 0)}: 0x{got:04x}")
        return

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
    for pair in args.write:
        time.sleep(0.01)            # the USB chip takes 3 ms to start
        write(*(int(x, 0) for x in pair.split("=")))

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
    print(phy_text(status))
    if data.shape[1] == 32:
        print(board_text(status))
    if not args.raw:
        level = 20 * np.log10(np.maximum(data.std(axis=0), 1e-3) / 32768)
        print(f"rms level, dBFS: median {np.median(level):.1f}, "
              f"min {level.min():.1f} (mic {level.argmin()}), max {level.max():.1f} (mic {level.argmax()})")
    if args.save:
        np.save(args.save, data)


if __name__ == "__main__":
    main()
