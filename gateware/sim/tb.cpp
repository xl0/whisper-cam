// SPDX-License-Identifier: MIT
// Drives the whole gateware: clocks, PDM microphones, control packets; records the frames sent.
//
//   sim BITS CONTROL OUT CYCLES [name=value ...]
//
// Built with -DTOP_I5 it drives top_i5, whose transmitter runs on the PHY's RXC; with -DTOP_TILE
// top_tile, with its USB3320, and with CLKOUT and RXC standing while the PHY is powered down.
//
// BITS     one record per PDM period, N_MICS/8 bytes, mic 0 in bit 0 of byte 0
// CONTROL  lines "cycle hexbytes": Ethernet frame with FCS to receive at that 96 MHz cycle;
//          lines "cycle @what=value": the PHY changes then: phy (its address, -1: none answers),
//          link (0, 1), speed (10, 100, 1000; RXC follows), idle (idle errors counted);
//          top_tile: vbus, car (0, 1: the plugs), line (0 to 3: D- D+ at the USB3320), uart (0, 1);
//          with a USB host (option usb): polls, asleep, hs (0, 1), broken (packets in 1000), and
//          write (register << 16 | value), a control write by USB
// OUT      per transmitted frame: u32 length, then the bytes after the SFD (FCS included)
// options  d=ns (clock out to data in, without the mic), drive=ns, valid=ns, jitter=ns,
//          edges=FILE (each PDM clock edge: ns, new level), led=FILE (the LED's changes: ns, on),
//          phy=ADDRESS at the start, power=FILE (writes to the PHY's register 0: ns, value),
//          dbg=FILE (changes of top_tile's DBG pins: ns, driven, level, two bits each),
//          usb=FILE (a USB host at the socket; bulk transfers: u32 length, u32 us, bytes),
//          usbctl=FILE (its control transfers: setup, ok or stall, what came back)
//
// Microphone model (SPH0655 datasheet, Table 7): the SELECT=VDD mic of a line (even index) drives
// after the rising clock edge, the SELECT=GND one (odd) after the falling edge. After an edge the
// line holds the partner's bit until `drive`, is undefined until `valid`, then holds this mic's bit.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <random>
#include <string>
#include <vector>
#include "Vtop.h"
#include "verilated.h"
#ifdef TOP_TILE
#include "usb_host.h"
#endif

static const int LINES = N_MICS / 2;

// The PHY's side of MDC and MDIO (IEEE 802.3 clause 22), answering as late as the RTL8211F may: its
// bits come 300 ns after the MDC edge that asks for them. The line has a pull-up.
struct Phy {
    int address = 1, link = 1, speed = 1000, idle = 0;
    bool dropped = false;                        // the link was down since register 1 was read
    uint16_t anar = 0x01E1, gbcr = 0x0200, other[32] = {};
    int ones = 0, i = -1;                        // preamble bits seen; bit of the frame, from ST
    uint32_t in = 0;
    uint16_t answer = 0;
    bool mine = false;
    int drive = -1, next = -1;                   // what we put on the line (-1: nothing), and next
    double next_at = 1e18, rose = -1e9, fell = -1e9, changed = -1e9;
    int mdc = 0, master = 1;
    FILE* power = nullptr;                       // see the option

    bool off() const { return other[0] >> 11 & 1; }

    static void fail(const char* what) { fprintf(stderr, "MDIO: %s\n", what); exit(1); }

    uint16_t read(int reg) {
        if (reg == 1) {
            bool up = link && !dropped && !off();
            dropped = false;
            return up ? 0x796D : 0x7949;
        }
        if (reg == 2) return 0x001C;
        if (reg == 3) return 0xC916;
        if (reg == 4) return anar;
        if (reg == 5) return !link ? 0 : speed == 10 ? 0x0061 : 0x45E1;
        if (reg == 9) return gbcr;
        if (reg == 10) {
            uint16_t v = link && speed == 1000 ? 0x3800 | idle : 0;
            idle = 0;
            return v;
        }
        return other[reg];
    }

    // the clock and the master's drive, `oe` with value `o`, at time `ns`; returns the line
    int step(double ns, int clock, int oe, int o) {
        if (ns >= next_at) drive = next, next_at = 1e18;
        int m = oe ? o : 1;
        if (m != master) {
            if (ns - rose < 10) fail("hold");
            master = m, changed = ns;
        }
        if (oe && drive >= 0) fail("both drive the line");
        int line = oe ? o : drive >= 0 ? drive : 1;
        if (clock && !mdc) {
            if (ns - fell < 32 || ns - rose < 80) fail("MDC too fast");
            if (ns - changed < 10) fail("setup");
            rose = ns;
            rising(ns, line);
        }
        if (!clock && mdc) {
            if (ns - rose < 32) fail("MDC too fast");
            fell = ns;
        }
        mdc = clock;
        return line;
    }

    void rising(double ns, int bit) {
        if (i < 0) {
            if (bit) ones++;
            else if (ones >= 32) i = 0, in = 0, ones = 0, mine = false;
            else ones = 0;
            if (i < 0) return;
        }
        in = in << 1 | bit;
        if (i == 1 && (in & 3) != 1) fail("bad start of frame");
        if (i == 13) mine = address >= 0 && (int)(in >> 5 & 31) == address;
        bool reading = mine && (in >> (i - 2) & 1);      // OP 10
        if (i >= 14 && reading) {
            if (i == 14) answer = read(in >> 1 & 31);    // after TA1: 13 bits of ours so far
            next = i == 14 ? 0 : i < 31 ? answer >> (30 - i) & 1 : -1;
            next_at = ns + 300;
        }
        if (i == 31) {
            if (mine && (in >> 28 & 3) == 1) {           // a write
                int reg = in >> 18 & 31;
                uint16_t v = in;
                if (reg == 4) anar = v;
                else if (reg == 9) gbcr = v;
                else other[reg] = v;
                if (reg == 0) dropped = true;
                if (reg == 0 && power) fprintf(power, "%.1f %d\n", ns, v);
            }
            i = -1;
            return;
        }
        i++;
    }
};

template <class T> static void set_bit(T& port, int i, int v) {
    if constexpr (sizeof(T) <= 8) {
        port = v ? (port | (T(1) << i)) : (port & ~(T(1) << i));
    } else {
        uint32_t m = 1u << (i % 32);
        port[i / 32] = v ? (port[i / 32] | m) : (port[i / 32] & ~m);
    }
}

int main(int argc, char** argv) {
    if (argc < 5) return 2;
    std::ifstream bf(argv[1], std::ios::binary);
    std::vector<uint8_t> bits((std::istreambuf_iterator<char>(bf)), {});
    const size_t rec = (N_MICS + 7) / 8, periods = bits.size() / rec;

    std::vector<std::pair<long, std::vector<uint8_t>>> ctl;
    std::vector<std::pair<long, std::string>> events;
    std::ifstream cf(argv[2]);
    for (std::string hex; true;) {
        long at;
        if (!(cf >> at >> hex)) break;
        if (hex[0] == '@') {
            events.push_back({at, hex.substr(1)});
            continue;
        }
        std::vector<uint8_t> b;
        for (size_t i = 0; i + 1 < hex.size(); i += 2)
            b.push_back(std::stoi(hex.substr(i, 2), nullptr, 16));
        ctl.push_back({at, b});
    }
    FILE* out = fopen(argv[3], "wb");
    const long cycles = atol(argv[4]);
    double d = 6, drive = 26, valid = 80, jitter = 3;
    FILE* edges = nullptr;
    FILE* led = nullptr;
    FILE* dbg = nullptr;
    Phy phy;
#ifdef TOP_TILE
    Usb3320 usb;
    UsbHost host;
#endif
#ifdef TOP_I5
    phy.address = 0;
#endif
    for (int i = 5; i < argc; i++) {
        char* eq = strchr(argv[i], '=');
        std::string k(argv[i], eq);
        if (k == "edges") {
            edges = fopen(eq + 1, "w");
            continue;
        }
        if (k == "led") {
            led = fopen(eq + 1, "w");
            continue;
        }
        if (k == "power") {
            phy.power = fopen(eq + 1, "w");
            continue;
        }
        if (k == "dbg") {
            dbg = fopen(eq + 1, "w");
            continue;
        }
#ifdef TOP_TILE
        if (k == "usb" || k == "usbctl") {
            (k == "usb" ? host.bulk : host.control) = fopen(eq + 1, "wb");
            usb.wire = &host;
            continue;
        }
#endif
        double v = atof(eq + 1);
        if (k == "phy") {
            phy.address = v;
            continue;
        }
        (k == "d" ? d : k == "drive" ? drive : k == "valid" ? valid : jitter) = v;
    }

    std::mt19937 rng(1);
    std::uniform_real_distribution<double> spread(-jitter, jitter);
    std::vector<double> ld(LINES);
    for (auto& x : ld) x = d + spread(rng);

    Vtop top;
    // picoseconds; 96 MHz and 125 MHz, unrelated phases
    const double half_sys = 1e6 / 96 / 2, half_tx = 4000;
    double half_rx = 4000.04;
    double t_sys = half_sys, t_tx = 1300, t_rx = 2900;
    long cycle = 0;

    // PDM edges at the FPGA pin: time of the last rising and falling edge, periods seen
    double rise = -1e12, fall = -1e12;
    long n_rise = -1, n_fall = -1;
    int pdm_prev = 0;
    std::vector<int> held(LINES, 0);

    auto mic_bit = [&](long n, int mic) -> int {
        if (n < 0 || (size_t)n >= periods) return rng() & 1;
        return bits[n * rec + mic / 8] >> (mic % 8) & 1;
    };
    auto drive_data = [&](double now_ns) {
        for (int i = 0; i < LINES; i++) {
            // the latest edge whose mic has started to drive this line by now
            double tr = rise + ld[i] + drive, tf = fall + ld[i] + drive;
            bool r_on = now_ns >= tr, f_on = now_ns >= tf;
            int v = held[i];
            if (r_on && (!f_on || rise > fall))
                v = now_ns >= rise + ld[i] + valid ? mic_bit(n_rise, 2 * i) : (int)(rng() & 1);
            else if (f_on)
                v = now_ns >= fall + ld[i] + valid ? mic_bit(n_fall, 2 * i + 1) : (int)(rng() & 1);
            else
                v = held[i];
            set_bit(top.pdm_d, i, v);
        }
    };
    // what the line holds when an edge arrives: the value of whoever drove last
    auto latch_held = [&](bool rising) {
        for (int i = 0; i < LINES; i++)
            held[i] = rising ? mic_bit(n_fall, 2 * i + 1) : mic_bit(n_rise, 2 * i);
    };

    // transmit capture and receive drive
    std::vector<uint8_t> frame;
    bool in_frame = false;
    int tx_lo = 0, tx_en_lo = 0;
    size_t ctl_i = 0, rx_pos = 0;
    std::vector<uint8_t> rx_bytes;
    int rx_gap = 0, rx_cur = 0;
    bool rx_dv = false;

    // one TX byte per cycle of the transmit clock: low nibble while it is high, then the high one
    auto tx_edge = [&](int high) {
        if (high) {
            tx_lo = top.rgmii_txd;
            tx_en_lo = top.rgmii_tx_ctl;
        } else if (tx_en_lo) {
            if (!top.rgmii_tx_ctl) { fprintf(stderr, "TX_ERR set\n"); exit(1); }
            uint8_t b = tx_lo | top.rgmii_txd << 4;
            if (in_frame) frame.push_back(b);
            else if (b == 0xD5) in_frame = true;
            else if (b != 0x55) { fprintf(stderr, "bad preamble\n"); exit(1); }
        } else if (in_frame) {
            uint32_t n = frame.size();
            fwrite(&n, 4, 1, out);
            fwrite(frame.data(), 1, n, out);
            frame.clear();
            in_frame = false;
        }
    };

    top.clk_osc = 0;
#ifdef TOP_I5
    t_tx = 1e18;    // no transmit clock of its own
#else
    top.clk125 = 0;
#endif
    top.rgmii_rxc = 0;
    top.phy_mdio = 1;
#ifdef TOP_TILE
    int dbg_prev = -1;
    bool uart_same = true;
    long uart_since = 0;
    top.usb_vbus = top.car_on = 0;
    top.uart_rx = 1;
    top.ulpi_clk = top.ulpi_dir = top.ulpi_nxt = top.ulpi_d = 0;
    const auto usb_pins = [&] {
        top.ulpi_clk = usb.clk;
        top.eval();                                  // the clock first: the rest changes after it
        top.ulpi_dir = usb.dir, top.ulpi_nxt = usb.nxt;
        top.eval();
        const int en = top.ulpi_d__en;               // nobody: the FPGA's pull-downs
        top.ulpi_d = ((usb.bus >= 0 ? usb.bus : 0) & ~en) | (top.ulpi_d__out & en);
        top.eval();
        usb.check(top.ulpi_d__en);
    };
#endif
    top.eval();
    size_t event = 0;
    int led_prev = -1;
    while (cycle < cycles) {
#ifdef TOP_TILE
        if (usb.next_ns * 1000 <= std::min({t_sys, t_tx, t_rx})) {
            usb.step(top.ulpi_d__en, top.ulpi_d__out, top.ulpi_stp);
            usb_pins();
            continue;
        }
        if (phy.off() && t_sys > std::min(t_tx, t_rx)) {      // its clocks stand, in whatever state
            (t_tx <= t_rx ? t_tx : t_rx) += t_tx <= t_rx ? half_tx : half_rx;
            continue;
        }
#endif
        if (t_sys <= t_tx && t_sys <= t_rx) {
            drive_data(t_sys / 1000);
            top.eval();
            top.clk_osc = !top.clk_osc;
            top.eval();
            if (top.clk_osc) cycle++;
            for (; event < events.size() && cycle >= events[event].first; event++) {
                const std::string& e = events[event].second;
                const std::string what = e.substr(0, e.find('='));
                const int v = atoi(e.c_str() + what.size() + 1);
                if (what == "phy") phy.address = v;
                else if (what == "link") phy.dropped |= !v, phy.link = v;
                else if (what == "idle") phy.idle += v;
                else if (what == "speed") {
                    phy.speed = v;
                    half_rx = 4000.04 * 1000 / v;
                }
#ifdef TOP_TILE
                else if (what == "vbus") top.usb_vbus = host.plugged = v;
                else if (what == "polls") host.polls = v;
                else if (what == "asleep") host.asleep = v;
                else if (what == "hs") host.hs = v;
                else if (what == "broken") host.broken = v / 1000.;
                else if (what == "write") host.ask(0x40, 1, v & 0xffff, v >> 16, 0);
                else if (what == "car") top.car_on = v;
                else if (what == "line") usb.line = v;
                else if (what == "uart") top.uart_rx = v;
#endif
                else return 2;
            }
            top.phy_mdio = phy.step(t_sys / 1000, top.phy_mdc, top.phy_mdio__en, top.phy_mdio__out);
            top.eval();
#ifdef TOP_I5
            const int on = !top.led_n;
#else
            const int on = top.led;
#endif
            if (led && on != led_prev) fprintf(led, "%.1f %d\n", t_sys / 1000, on);
            led_prev = on;
#ifdef TOP_TILE
            const int pins = top.dbg__en << 2 | (top.dbg__out & top.dbg__en);
            if (dbg && pins != dbg_prev) fprintf(dbg, "%.1f %d %d\n", t_sys / 1000, pins >> 2, pins & 3);
            dbg_prev = pins;
            if (top.uart_tx != top.uart_rx && uart_same) uart_since = cycle;
            uart_same = top.uart_tx == top.uart_rx;
            if (!uart_same && cycle - uart_since > 4) { fprintf(stderr, "UART does not come back\n"); return 1; }
            if (usb.on != bool(top.ulpi_rst_n)) {
                usb.reset_pin(t_sys / 1000, top.ulpi_rst_n);
                usb_pins();
            }
            if (top.pdm_clk != 0 && top.pdm_clk != 3) { fprintf(stderr, "PDM clocks differ\n"); return 1; }
#endif
            int pdm = top.pdm_clk & 1;
            if (pdm != pdm_prev) {
                latch_held(pdm);
                if (edges) fprintf(edges, "%.1f %d\n", t_sys / 1000, pdm);
                if (pdm) { rise = t_sys / 1000; n_rise++; }
                else     { fall = t_sys / 1000; n_fall++; }
                pdm_prev = pdm;
            }
            t_sys += half_sys;
#ifndef TOP_I5
        } else if (t_tx <= t_rx) {
            top.clk125 = !top.clk125;
            top.eval();
            tx_edge(top.clk125);
            t_tx += half_tx;
#endif
        } else {
            // RGMII: low nibble and DV valid around the rising edge, high nibble around the falling
            if (!top.rgmii_rxc) {
                if (rx_pos == rx_bytes.size() && !rx_dv && rx_gap == 0 && ctl_i < ctl.size()
                    && cycle >= ctl[ctl_i].first) {
                    rx_bytes.assign(7, 0x55);
                    rx_bytes.push_back(0xD5);
                    rx_bytes.insert(rx_bytes.end(), ctl[ctl_i].second.begin(), ctl[ctl_i].second.end());
                    rx_pos = 0;
                    ctl_i++;
                }
                rx_dv = rx_pos < rx_bytes.size();
                if (rx_dv) rx_cur = rx_bytes[rx_pos++];
                else if (rx_gap > 0) rx_gap--;
                if (rx_dv) rx_gap = 12;
                top.rgmii_rxd = rx_dv ? rx_cur & 15 : 0;
            } else {
                top.rgmii_rxd = rx_dv ? rx_cur >> 4 : 0;
            }
            top.rgmii_rx_ctl = rx_dv;
            top.eval();
            top.rgmii_rxc = !top.rgmii_rxc;
            top.eval();
#ifdef TOP_I5
            tx_edge(top.rgmii_rxc);
#endif
            t_rx += half_rx;
        }
    }
    top.final();
    fclose(out);
    if (edges) fclose(edges);
    if (led) fclose(led);
    if (dbg) fclose(dbg);
    if (phy.power) fclose(phy.power);
#ifdef TOP_TILE
    if (host.bulk) fclose(host.bulk);
    if (host.control) fclose(host.control);
    if (usb.wire)
        printf("resets %ld frames %ld transfers %ld bytes %ld most %ld naks %ld retries %ld twice %ld stalls %ld"
               " slowest %ld highspeed %d\n", host.resets, host.frames, host.transfers, host.bytes, host.most, host.naks,
               host.retries, host.twice, host.stalls, usb.slowest_answer, usb.high_speed());
#endif
    return 0;
}
