#!/usr/bin/env python3
# SPDX-License-Identifier: CERN-OHL-S-2.0
"""The USB device of the small board, made with LUNA (BSD-3-Clause), as Verilog: ../rtl/usb_device.v.

    uv sync --inexact --group usb                       # once, in the repository
    .venv/bin/python gateware/usb/device.py             # writes the Verilog anew
    .venv/bin/python gateware/usb/device.py --check     # says whether it agrees with this file

High speed, one vendor interface: endpoint 0x81, bulk, carries the stream packets; commands are vendor
requests. What a host sees and may ask: ../README.md, "USB device". The bus to the chip is not LUNA's but
../rtl/ulpi.v, for the sake of the I/O cells; between the two lies UTMI.
"""
import argparse
import copy
import difflib
import os
import sys
import warnings
from pathlib import Path

GW = Path(__file__).resolve().parent.parent
OUT = GW / "rtl/usb_device.v"
SUITE = GW.parent / ".local/tools/oss-cad-suite/bin"
os.environ["PATH"] = f"{SUITE}{os.pathsep}{os.environ['PATH']}"
os.environ["AMARANTH_USE_YOSYS"] = "system"          # the suite's: its version shapes the output

from amaranth import Cat, Elaboratable, Module, ResetInserter, Signal  # noqa: E402
from amaranth.back import verilog  # noqa: E402

warnings.filterwarnings("ignore", category=DeprecationWarning)
from luna.gateware.interface.utmi import UTMIInterface  # noqa: E402
from luna.gateware.usb.request.windows import (  # noqa: E402
    MicrosoftOS10DescriptorCollection, MicrosoftOS10RequestHandler)
from luna.gateware.usb.usb2 import USBSpeed  # noqa: E402
from luna.gateware.usb.usb2.device import USBDevice  # noqa: E402
from luna.gateware.usb.usb2.endpoints.stream import USBStreamInEndpoint  # noqa: E402
from luna.gateware.usb.usb2.packet import HandshakeExchangeInterface  # noqa: E402
from luna.gateware.usb.usb2.request import USBRequestHandler  # noqa: E402
from usb_protocol.emitters import DeviceDescriptorCollection  # noqa: E402
from usb_protocol.types import USBRequestRecipient, USBRequestType  # noqa: E402
from usb_protocol.types.descriptors.microsoft10 import RegistryTypes  # noqa: E402

# pid.codes' number for tests: not ours, and not to be given away with a product. The host looks for the
# same (host/src/engine/usb.cpp), and so does the udev rule.
VENDOR, PRODUCT = 0x1209, 0x0001
MAKER, NAME = "Whisper Cam", "Whisper Cam, small board, 32 microphones"
MILLIAMPERES = 500          # what the whole board may take with the network chip off: 0.26 to 0.40 A
ENDPOINT = 1                # IN: 0x81
REQUEST_WRITE = 0x01        # wValue to register wIndex
REQUEST_WINDOWS = 0x20
GUID = "{8ce4c9fb-5a1c-4b8e-9d6c-2f1d6a7e43b5}"      # by which a Windows program finds the interface


def descriptors():
    d = DeviceDescriptorCollection()
    with d.DeviceDescriptor() as x:
        x.idVendor, x.idProduct = VENDOR, PRODUCT
        x.bcdDevice = 0.01
        x.iManufacturer, x.iProduct = MAKER, NAME
        x.bNumConfigurations = 1
    with d.ConfigurationDescriptor() as c:
        c.bmAttributes = 0x80                        # fed by the bus, cannot wake the host
        c.bMaxPower = MILLIAMPERES // 2
        with c.InterfaceDescriptor() as i:
            i.bInterfaceNumber = 0
            i.bInterfaceClass = i.bInterfaceSubclass = i.bInterfaceProtocol = 0xFF
            with i.EndpointDescriptor() as e:
                e.bEndpointAddress = 0x80 | ENDPOINT
                e.wMaxPacketSize = 512
    # at the other speed: the same, though the endpoint then stays silent
    d.add_descriptor(bytes([10, 6, 0, 2, 0, 0, 0, 64, 1, 0]))
    # Windows, which takes its own WinUSB for a device that answers this (Microsoft OS 1.0 descriptors)
    d.add_descriptor(bytes([18, 3]) + "MSFT100".encode("utf-16-le") + bytes([REQUEST_WINDOWS, 0]), index=0xEE)
    return d


def windows_descriptors():
    d = MicrosoftOS10DescriptorCollection()
    with d.ExtendedCompatIDDescriptor() as x:
        with x.Function() as f:
            f.bFirstInterfaceNumber = 0
            f.compatibleID = "WINUSB"
    with d.ExtendedPropertiesDescriptor() as x:
        with x.Property() as p:
            p.dwPropertyDataType = RegistryTypes.REG_MULTI_SZ
            p.PropertyName = "DeviceInterfaceGUIDs"
            p.PropertyData = [GUID, ""]              # the empty one ends the list
    return d


class RegisterWrites(USBRequestHandler):
    """Vendor request REQUEST_WRITE to the device, no data: wValue for register wIndex. It counts when the
    SETUP is in, not at the end: the handler must not depend on ACKs, which belong to the sound most of the time."""

    def __init__(self):
        super().__init__()
        self.strobe = Signal()

    def elaborate(self, platform):
        m = Module()
        i, setup = self.interface, self.interface.setup
        ours = ((setup.type == USBRequestType.VENDOR) & (setup.recipient == USBRequestRecipient.DEVICE)
                & (setup.request == REQUEST_WRITE) & ~setup.is_in_request & (setup.length == 0))
        m.d.comb += i.tx_data_pid.eq(1)
        with m.If(ours):
            m.d.comb += [i.claim.eq(1), self.strobe.eq(setup.received)]
            with m.If(i.status_requested):
                m.d.comb += self.send_zlp()
        return m


class OwnHandshakes(Elaboratable):
    """An endpoint that hears only ACKs to what it sent itself. LUNA passes every ACK on the bus to every
    endpoint: one for the sound would end a request that waits for its status, and one for another device
    behind the same hub would pass for ours."""

    def __init__(self, endpoint, number):
        self.endpoint, self.number = endpoint, number
        self.interface = copy.copy(endpoint.interface)           # the same signals but these:
        self.interface.handshakes_in = HandshakeExchangeInterface(is_detector=True)

    def elaborate(self, platform):
        m = Module()
        m.submodules.endpoint = self.endpoint
        heard, passed = self.interface.handshakes_in, self.endpoint.interface.handshakes_in
        token = self.interface.tokenizer
        m.d.comb += passed.ack.eq(heard.ack & token.is_in & (token.endpoint == self.number))
        return m


# LUNA names its parts by their class, or else by their place in memory, which differs each time
class Control(OwnHandshakes):
    pass


class Sound(OwnHandshakes):
    pass


class Device(Elaboratable):
    """All in the clock of the USB chip, 60 MHz (ports usb_clk, usb_rst)."""

    def __init__(self):
        self.utmi = UTMIInterface()
        self.bus_busy = Signal()          # a register of the chip is being written, or it sends
        self.connect = Signal()           # show the board to the host
        self.high_speed = Signal()
        self.configured = Signal()
        self.suspended = Signal()
        self.data = Signal(8)             # the stream; a packet of it is one transfer
        self.valid = Signal()
        self.last = Signal()
        self.ready = Signal()
        self.write = Signal()             # for one clock: a register is to be written
        self.write_addr = Signal(16)
        self.write_data = Signal(16)

    def ports(self):
        u = self.utmi
        return [u.rx_data, u.rx_valid, u.rx_active, u.line_state, u.tx_data, u.tx_valid, u.tx_ready,
                u.xcvr_select, u.term_select, u.op_mode, self.bus_busy, self.connect, self.high_speed,
                self.configured, self.suspended, self.data, self.valid, self.last, self.ready,
                self.write, self.write_addr, self.write_data]

    def elaborate(self, platform):
        m = Module()
        usb = USBDevice(bus=self.utmi)
        # LUNA takes plain UTMI for a full-speed chip of 12 MHz; this one is ULPI's at 60
        usb.bus_busy, usb.always_fs, usb.data_clock = self.bus_busy, False, 60e6
        m.submodules.usb = usb

        control = usb.add_standard_control_endpoint(descriptors())
        writes = RegisterWrites()
        control.add_request_handler(writes)
        control.add_request_handler(MicrosoftOS10RequestHandler(windows_descriptors(), request_code=REQUEST_WINDOWS))
        stream = USBStreamInEndpoint(endpoint_number=ENDPOINT, max_packet_size=512)
        # LUNA keeps old data and the DATA0/1 toggle over a bus reset; the host starts at DATA0
        begin = (stream.interface.active_config == 0) | control.interface.config_changed
        fresh = ResetInserter({"usb": begin})(stream)
        fresh.interface = stream.interface
        usb._endpoints = [Control(control, 0), Sound(fresh, ENDPOINT)]

        setup = writes.interface.setup
        fast = usb.speed == USBSpeed.HIGH
        m.d.comb += [
            usb.connect.eq(self.connect), self.high_speed.eq(fast), self.suspended.eq(usb.suspended),
            self.configured.eq(stream.interface.active_config != 0),
            stream.stream.payload.eq(self.data), stream.stream.last.eq(self.last),
            stream.stream.valid.eq(self.valid & fast), self.ready.eq(stream.stream.ready & fast),
            self.write.eq(writes.strobe), Cat(self.write_addr, self.write_data).eq(Cat(setup.index, setup.value)),
        ]
        return m


HEAD = """\
// SPDX-License-Identifier: CERN-OHL-S-2.0 AND BSD-3-Clause
// Made by ../usb/device.py: change that and run it, never this. Most of it is LUNA's (luna-usb),
// Copyright (c) 2020-2025 Great Scott Gadgets <info@greatscottgadgets.com>, BSD-3-Clause:
// ../usb/LICENSE-LUNA.
"""


def make():
    device = Device()
    text = verilog.convert(device, name="usb_device", ports=device.ports(), strip_internal_attrs=True)
    return HEAD + text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--check", action="store_true")
    if not ap.parse_args().check:
        OUT.write_text(make())
        return
    there = OUT.read_text() if OUT.exists() else ""
    if there != (new := make()):
        changes = list(difflib.unified_diff(there.splitlines(), new.splitlines(), lineterm="", n=0))
        sys.exit(f"{OUT.name} is not what device.py makes: {len(changes)} lines differ\n" + "\n".join(changes[:10]))
    print(f"{OUT.name} agrees with device.py")


if __name__ == "__main__":
    main()
