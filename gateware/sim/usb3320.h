// SPDX-License-Identifier: MIT
// A USB3320 as its bus sees it (DS00001792E, 5.5.4 and 6.1 to 6.3), for the testbenches: clock,
// start-up, register accesses, RX CMDs, and with noise > 0 chip and packets taking the bus at the worst
// moments. It ends the run when the FPGA breaks a rule: both driving, nobody driving, a command that is
// not one, STP out of turn. With a host (usb_host.h) packets go both ways; without, transmit commands are an error.
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>

struct Usb3320;
struct Usb3320Wire {                // what is at the other end of the cable
    virtual void clock(Usb3320&) = 0;                                        // at each rising edge, first
    virtual void sent(Usb3320&, const std::vector<uint8_t>& packet) = 0;     // by the board, PID first
};

struct Usb3320 {
    // from the bench
    double start_ns = 1e5;          // reset released to 60 MHz; the chip takes up to 3 ms
    double delay_ns = 3.5;          // clock to outputs: 1.0 to 3.5
    double noise = 0;               // chance per clock of taking the bus unasked
    int line = 0, vbus = 3;         // D- D+, VBUS state: a change sends an RX CMD

    // pins; bus: what the chip drives, -1 nothing
    int clk = 0, dir = 0, nxt = 0, bus = -1;
    std::vector<uint8_t> told;      // the RX CMDs sent
    long cut = 0, writes = 0, reads = 0;    // accesses broken off, finished

    struct Cycle { int dir, nxt, bus; };
    uint8_t regs[64];
    double next_ns = 1e18;
    int step_ = 0;                  // 0: the clock rises, 1: outputs change, 2: it falls
    bool on = false, ready = false;
    int wait = 0, was_dir = 1, last_dir = 1, sent = -1;
    Cycle out{1, 0, 0};
    std::vector<Cycle> queue;       // the chip's own cycles to come
    int stage = 0, command = 0, value = 0;
    bool late_stp = false;          // the bus was taken as the FPGA gave its STP
    Usb3320Wire* wire = nullptr;
    std::vector<uint8_t> arriving;  // a packet from the host, to be handed on now
    std::vector<uint8_t> sending;   // one from the FPGA, so far
    long clocks = 0, heard_at = -1000;          // the end of the last packet was on the bus then
    long slowest_answer = 0;        // clocks from there to the FPGA's transmit command; ULPI 1.1 allows 14
    int quiet = 0;                  // clocks until the lines are told again after sending
    double stuffing = 0.03;         // chance per byte of a clock without one
    std::mt19937 rng{7};

    static void fail(const char* what) { fprintf(stderr, "ULPI: %s\n", what); exit(1); }
    bool chance(double p) { return p > 0 && std::uniform_real_distribution<double>(0, 1)(rng) < p; }
    int state() const { return line | vbus << 2 | 0x40; }

    void defaults() {
        for (auto& r : regs) r = 0;
        regs[0] = 0x24, regs[1] = 0x04, regs[2] = 0x07, regs[4] = 0x41, regs[10] = 0x06, regs[13] = regs[16] = 0x1F;
    }
    // the read, write, set and clear addresses of one register
    static int base(int a) {
        return a < 4 ? a : a < 0x13 ? 4 + (a - 4) / 3 * 3 : a >= 0x16 && a < 0x19 ? 0x16 : a;
    }
    void store(int a, int v) {
        int b = base(a);
        if (a < 4) return;
        regs[b] = a == b ? v : a == b + 1 ? regs[b] | v : regs[b] & ~v;
    }

    void reset_pin(double ns, int level) {
        if (level && !on) {
            on = true, ready = false;
            defaults();
            dir = 1, nxt = 0, bus = 0, out = {1, 0, 0};
            heard_at = -1000, quiet = 0, arriving.clear();
            was_dir = last_dir = 1, stage = 0, wait = 20, sent = -1;
            queue.clear();
            step_ = 0, next_ns = ns + start_ns;
        } else if (!level && on) {
            on = false;
            clk = dir = nxt = 0, bus = -1, next_ns = 1e18;
        }
    }

    // the FPGA's side of the bus, looked at after every change
    void check(int en) const {
        if (on && bus >= 0 && en) fail("both drive the bus");
    }

    bool high_speed() const { return (regs[4] & 0x5F) == 0x40; }
    bool pull_up() const { return (regs[4] & 0x5F) == 0x45 && !(regs[10] & 6); }

    void take(bool packet) {        // the bus, for an RX CMD or a packet
        if (stage) cut++;
        stage = 0;
        if (!arriving.empty()) {
            if (!high_speed()) fail("a packet at high speed, and the chip is set to something else");
            queue.push_back({1, 1, -1});
            queue.push_back({1, 0, 0x5D});
            for (uint8_t b : arriving) {
                if (chance(stuffing)) queue.push_back({1, 0, 0x5D});
                queue.push_back({1, 1, b});
            }
            queue.push_back({1, 0, state()});
            sent = state();
            queue.push_back({0, 0, -1});
            heard_at = clocks + queue.size();
            arriving.clear();
            return;
        }
        queue.push_back({1, packet, -1});
        if (packet)
            for (int i = 2 + rng() % 6; i; i--) {
                bool data = rng() % 3;
                queue.push_back({1, data, data ? int(rng() & 255) : state() | 0x10});
                if (!data) told.push_back(state() | 0x10);
            }
        queue.push_back({1, 0, state()});
        told.push_back(sent = state());
        queue.push_back({0, 0, -1});
    }

    // to be called when the time has reached next_ns
    void step(int en, int data, int stp) {
        if (step_ == 0) {
            clk = 1;
            edge(en, data, stp);
            step_ = 1, next_ns += delay_ns;
        } else if (step_ == 1) {
            dir = out.dir, nxt = out.nxt, bus = out.bus;
            step_ = 2, next_ns += 1e3 / 120 - delay_ns;
        } else {
            clk = 0;
            step_ = 0, next_ns += 1e3 / 120;
        }
    }

    // a rising edge: judge the cycle that ends, decide on the next one
    void edge(int en, int data, int stp) {
        clocks++;
        if (wire) wire->clock(*this);
        const bool ours = dir || last_dir;            // the chip's cycle, or one of turning round
        if (!ours && en != 0xff) fail("nobody drives the bus");
        if (dir != last_dir && en) fail("the FPGA drives while the bus turns round");
        last_dir = dir;
        if (stp && stage != 4 && stage != 7 && !late_stp) fail("STP out of turn");
        late_stp = false;
        out = {0, 0, -1};
        if (wait) {                                   // the PLL locks
            out = {--wait != 0, 0, wait ? 0 : -1};
            return;
        }
        if (!queue.empty()) {
            out = queue.front();
            queue.erase(queue.begin());
            return;
        }
        if (ours) return;
        if (quiet) quiet--;
        const bool wants = (state() != sent && !quiet) || chance(noise) || !arriving.empty();
        const int kind = data >> 6;
        switch (stage) {
        case 0:
            if (data && (wire ? kind < 1 : kind < 2)) fail("not a command");
            if (wants) { stage = data != 0; take(chance(0.5) && noise > 0); break; }
            if (data) command = data, stage = kind == 1 ? 6 : 1;
            if (kind == 1 && clocks - heard_at < 100 && high_speed()) {
                slowest_answer = std::max(slowest_answer, clocks - heard_at);
                if (clocks - heard_at > 14) fail("the answer comes too late");
            }
            return;
        case 6:                                       // a packet to send; the command waits for its NXT
            if (data != command) fail("the command changed");
            if (wants) { take(false); break; }
            sending.clear();
            stage = 7;
            out = {0, 1, -1};
            return;
        case 7:
            if (stp) {
                if (data != ((regs[4] >> 3 & 3) == 2 ? 0xFF : 0)) fail("data beside STP");
                stage = 0, sent = -1, quiet = 6;
                wire->sent(*this, sending);
                return;
            }
            if (nxt && sending.empty()) {
                if (data != command) fail("the command changed");
                sending.push_back((command & 15) | (~command & 15) << 4);
            } else if (nxt)
                sending.push_back(data);
            // the chip's buffer fills while it sends SYNC; then it takes as many as leave, less the stuffed bits
            out = {0, sending.size() == 3 ? rng() % 4 == 0 : !chance(stuffing), -1};
            return;
        case 1:                                       // the command is there; NXT now or later
            if (data != command) fail("the command changed");
            if (wants) { take(chance(0.5) && noise > 0); break; }
            if (chance(noise)) return;
            stage = kind == 2 ? 2 : 5;
            out = {0, 1, -1};
            return;
        case 2:                                       // the FPGA has seen NXT, its data comes next
            if (data != command) fail("the command changed");
            if (wants) { take(chance(0.5) && noise > 0); break; }
            stage = 3;
            out = {0, 1, -1};
            return;
        case 3:
            if (wants) {                              // written or not: the document does not say
                if (rng() & 1) store(command & 63, data);
                late_stp = true;
                take(chance(0.5) && noise > 0);
                break;
            }
            value = data, stage = 4;
            return;
        case 4:
            if (!stp || data) fail("no STP after the data");
            store(command & 63, value);
            writes++, stage = 0;
            return;
        case 5:                                       // a read: a packet may come first, an RX CMD after it
            if (data != command) fail("the command changed");
            if (chance(noise)) { take(true); break; }
            stage = 0, reads++;
            out = {1, 0, -1};
            queue.push_back({1, 0, regs[base(command & 63)]});
            if (wants) {
                queue.push_back({1, 0, state()});
                told.push_back(sent = state());
            }
            queue.push_back({0, 0, -1});
            return;
        }
        out = queue.front();
        queue.erase(queue.begin());
    }
};
