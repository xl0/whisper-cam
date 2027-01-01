// SPDX-License-Identifier: MIT
// rtl/ulpi.v alone against the USB3320's bus: random register accesses while the chip keeps taking the
// bus. Every read must give what the writes left, and every RX CMD must arrive, once and in order.
//
//   sim ACCESSES NOISE DELAY_NS
#include "Vtop.h"
#include "usb3320.h"
#include "verilated.h"

int main(int argc, char** argv) {
    if (argc != 4) return 2;
    Usb3320 chip;
    chip.start_ns = 100, chip.noise = atof(argv[2]), chip.delay_ns = atof(argv[3]);
    const long accesses = atol(argv[1]);
    std::mt19937 rng(3);
    Vtop top;
    top.rst = 1, top.start = 0, top.clk = 0, top.dir = 0, top.nxt = 0, top.data = 0;
    top.xcvr_select = 1, top.term_select = 0, top.op_mode = 0, top.tx_valid = 0, top.tx_data = 0;    // no device
    top.eval();
    chip.reset_pin(0, 1);
    uint8_t want[64] = {};
    chip.defaults();
    for (int i = 0; i < 64; i++) want[i] = chip.regs[i];
    want[10] = 0;                                    // by itself: the pull-downs off
    std::vector<uint8_t> heard;
    long done = 0, clocks = 0, since = 0, slowest = 0;
    bool busy = false;
    while (done < accesses || clocks < 2000 || since < 50) {
        const bool rise = chip.step_ == 0;
        if (rise) chip.line = chip.noise > 0 && rng() % 16 == 0 && done < accesses ? rng() & 3 : chip.line;
        chip.step(top.data__en, top.data__out, top.stp);
        if (done == accesses) chip.noise = 0;
        if (rise) {
            clocks++, since++;
            if (top.done) {
                const int a = top.addr, b = Usb3320::base(a);
                if (!busy) Usb3320::fail("done without an access");
                if (top.write) want[b] = a < 4 ? want[b] : a == b ? top.wdata : a == b + 1 ? want[b] | top.wdata : want[b] & ~top.wdata;
                else if (top.rdata != want[b]) Usb3320::fail("a read gave another value");
                busy = false, done++;
                slowest = std::max(slowest, since);
                since = 0;
            }
            if (top.rxcmd_new) heard.push_back(top.rxcmd);
            if (since > 5000 && busy) Usb3320::fail("an access hangs");
        }
        top.clk = chip.clk;                          // the inputs before this edge are still there
        top.eval();
        if (rise) {                                  // after it: what this bench's registers give
            top.rst = clocks < 3;
            top.start = 0;
            if (!busy && clocks > 60 && done < accesses && rng() % 3) {
                static const int all[] = {0, 1, 2, 4, 5, 6, 7, 10, 11, 12, 0x16, 0x17, 0x18, 0x16, 0x17, 0x18};
                top.start = 1, top.write = rng() & 1, top.addr = all[rng() % 16], top.wdata = rng();
                busy = true, since = 0;
            }
        }
        top.dir = chip.dir, top.nxt = chip.nxt;
        top.eval();
        const int en = top.data__en;
        const int other = chip.bus >= 0 ? chip.bus : rng() & 255;      // nobody: anything
        top.data = (other & ~en) | (top.data__out & en);
        top.eval();
        chip.check(top.data__en);
    }
    // while its PLL locks the chip drives zeros, which look like RX CMDs
    while (!heard.empty() && heard[0] == 0) heard.erase(heard.begin());
    if (heard != chip.told) {
        fprintf(stderr, "ULPI: %zu RX CMDs heard, %zu sent\n", heard.size(), chip.told.size());
        return 1;
    }
    for (int i = 0; i < 64; i++) if (chip.regs[i] != want[i]) Usb3320::fail("the chip's registers differ");
    printf("%ld accesses (%ld writes, %ld reads done by the chip, %ld broken off), %zu RX CMDs, slowest %ld clocks\n",
           done, chip.writes, chip.reads, chip.cut, heard.size(), slowest);
}
