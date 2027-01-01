// SPDX-License-Identifier: MIT
// A USB 2.0 host at the other end of the cable, for tb.cpp: it notices the device by its pull-up, resets
// it, answers its chirp, asks for its descriptors, configures it, and then fetches from the bulk endpoint 0x81
// as a fast PC does: at most 13 packets in a microframe, each after the other, tokens again at once after a NAK.
// What takes a real host milliseconds of waiting is shortened; the times the standard sets are checked.
// It ends the run when the device breaks a rule: no or late answer, wrong CRC, toggle, length or PID.
#pragma once
#include <cstring>
#include <deque>
#include <string>
#include "usb3320.h"

struct UsbHost : Usb3320Wire {
    // from the bench
    bool present = true;            // false: a cable that carries supply only
    bool hs = true;                 // answers the chirp
    bool polls = true;              // fetches sound
    double broken = 0;              // chance for each packet of being spoilt on the way
    bool asleep = false;            // suspend
    bool plugged = false;
    FILE *bulk = nullptr, *control = nullptr;   // transfers: u32 length, u32 time in us, bytes; and lines of text

    // counted
    long transfers = 0, bytes = 0, naks = 0, retries = 0, resets = 0, frames = 0, most = 0, stalls = 0, twice = 0;

    enum { OFF, SEEN, RESET, CHIRP, RUN, SUSPEND, RESUME } state = OFF;
    enum { PID_OUT = 0xE1, PID_IN = 0x69, PID_SOF = 0xA5, PID_SETUP = 0x2D, PID_PING = 0xB4,
           DATA0 = 0xC3, DATA1 = 0x4B, ACK = 0xD2, NAK = 0x5A, STALL = 0x1E };
    long now = 0, since = 0, chirped = 0, free_at = 0;
    int pairs = 0;

    struct Request { uint8_t setup[8]; };
    std::deque<Request> requests;   // control transfers to do
    bool busy = false;              // one runs
    int phase = 0;                  // 0 SETUP, 1 data in, 2 status, 3 PING before a status OUT
    uint8_t ctl_toggle = 1;
    std::vector<uint8_t> answer;
    int address = 0;
    bool configured = false;

    std::vector<uint8_t> transfer;  // bulk, so far
    uint8_t bulk_toggle = 0;
    int in_frame = 0, frame = 0;

    enum { NOTHING, HANDSHAKE, SOUND, CONTROL_IN } expect = NOTHING;
    bool lost = false;              // spoilt on purpose: no answer is right
    long deadline = 0;
    int tries = 0;
    std::deque<std::vector<uint8_t>> out;       // packets to come, with the gaps the standard asks for

    static void fail(const char* what) { fprintf(stderr, "USB host: %s\n", what); exit(1); }

    static uint16_t crc5(int v) {
        int c = 0x1F;
        for (int i = 0; i < 11; i++, v >>= 1) c = (v ^ c) & 1 ? c >> 1 ^ 0x14 : c >> 1;
        return ~c & 0x1F;
    }
    static uint16_t crc16(const uint8_t* p, size_t n) {
        int c = 0xFFFF;
        for (; n--; p++) {
            c ^= *p;
            for (int i = 0; i < 8; i++) c = c & 1 ? c >> 1 ^ 0xA001 : c >> 1;
        }
        return ~c;
    }

    void get(int type, int index, int length, int lang = 0) {
        ask(0x80, 6, type << 8 | index, lang, length);
    }
    void ask(int type, int request, int value, int index, int length) {
        requests.push_back({{uint8_t(type), uint8_t(request), uint8_t(value), uint8_t(value >> 8), uint8_t(index),
                             uint8_t(index >> 8), uint8_t(length), uint8_t(length >> 8)}});
    }
    void enumerate() {              // as Linux, Windows' questions after it
        get(1, 0, 64);
        ask(0, 5, 17, 0, 0);
        get(1, 0, 18), get(6, 0, 10), get(2, 0, 9), get(2, 0, 255), get(3, 0, 255), get(3, 2, 255, 0x409), get(3, 1, 255, 0x409);
        get(3, 0xEE, 18), get(7, 0, 9);
        ask(0xC0, 0x20, 0, 4, 16), ask(0xC0, 0x20, 0, 4, 40), ask(0xC1, 0x20, 0, 5, 10), ask(0xC1, 0x20, 0, 5, 1024);
        ask(0, 9, 1, 0, 0);
        ask(0x80, 0, 0, 0, 2), ask(0x80, 8, 0, 0, 1);
        ask(0x02, 1, 0, 0x81, 0);                       // CLEAR_FEATURE(ENDPOINT_HALT), as the host's program does
    }

    void go(int s) { state = decltype(state)(s), since = now; }

    void token(int pid, int ep) {
        const int v = address | ep << 7, w = v | crc5(v) << 11;
        out.push_back({uint8_t(pid), uint8_t(w), uint8_t(w >> 8)});
    }
    void packet(int pid, const uint8_t* p, size_t n) {
        std::vector<uint8_t> d{uint8_t(pid)};
        d.insert(d.end(), p, p + n);
        const int c = crc16(p, n);
        d.push_back(c), d.push_back(c >> 8);
        out.push_back(d);
    }
    void await(int what, long clocks) { expect = decltype(expect)(what), deadline = now + clocks; }

    void clock(Usb3320& chip) override {
        now++;
        if (!plugged || !present) {
            if (state != OFF) go(OFF);
            configured = busy = false, requests.clear(), out.clear(), expect = NOTHING, transfer.clear();
            chip.line = plugged && chip.pull_up();
            return;
        }
        switch (state) {
        case OFF:
            chip.line = chip.pull_up();
            if (chip.line && now - since > 6000) resets++, chirped = 0, go(RESET);
            else if (!chip.line) since = now;
            return;
        case RESET:                                     // the device's chirp K is seen on the lines
            chip.line = chip.stage == 7 ? 2 : 0;
            if (!chirped && now - since > 7000 * 60) {
                if (hs) fail("no chirp within 7 ms");
            }
            if (chirped && now - chirped > 60) pairs = 0, go(CHIRP);
            return;
        case CHIRP:
            if (!hs) {                                  // a host or cable for full speed: no answer
                chip.line = 0;
                if (now - since > 170000) go(SEEN);
                return;
            }
            chip.line = now - since < 3000 ? 2 : 1;     // 50 us each
            if (now - since == 6000) {
                since = now;
                if (++pairs == 8) {
                    if (!chip.high_speed()) fail("the device does not know that the host is fast");
                    chip.line = 0, address = 0, bulk_toggle = 0, in_frame = 0, free_at = now + 9000;
                    configured = busy = false, requests.clear(), out.clear(), expect = NOTHING, transfer.clear();
                    enumerate();
                    go(RUN);
                }
            }
            return;
        case SEEN:                                      // at full speed: left alone
            chip.line = chip.pull_up();
            return;
        case SUSPEND:
            chip.line = chip.pull_up();
            if (!asleep) {
                if (!chip.pull_up()) fail("no pull-up in suspend");
                go(RESUME);
            }
            return;
        case RESUME:                                    // 20 ms in truth
            chip.line = now - since < 60000 ? 2 : 0;
            if (now - since > 60010) {
                if (!chip.high_speed()) fail("not back at high speed after suspend");
                free_at = now, go(RUN);
            }
            return;
        case RUN:
            break;
        }
        chip.line = 0;
        if (asleep && expect == NOTHING && out.empty()) { go(SUSPEND); return; }
        if (!chip.arriving.empty() || !chip.queue.empty() || chip.stage == 6 || chip.stage == 7) return;
        if (!out.empty()) {                             // the next packet of ours
            if (now < free_at) return;
            lost = chip.chance(broken);
            chip.arriving = out.front();
            out.pop_front();
            if (lost) chip.arriving.back() ^= 1 << chip.rng() % 8;
            free_at = now + chip.arriving.size() + 12 + chip.rng() % 8;     // SYNC, EOP, the gap
            if (expect != NOTHING) deadline = free_at + 92;                  // 736 bit times
            return;
        }
        if (expect != NOTHING) {
            if (now < deadline) return;
            if (!broken) fail("no answer");
            retries++;
            if (++tries > 50) fail("50 tries, and no good answer");
            expect = NOTHING, free_at = now + 20;
        }
        if (now < free_at) return;
        if (now - frame_at >= 7500) {                   // a microframe
            frame_at = now - frame_at > 15000 ? now : frame_at + 7500;
            most = std::max(most, long(in_frame));
            in_frame = 0, frames++;
            const int n = (frames >> 3) & 2047, w = n | crc5(n) << 11;
            out.push_back({PID_SOF, uint8_t(w), uint8_t(w >> 8)});
            return;
        }
        if (now - frame_at > 7500 - 600) return;        // no room for a whole one before the next
        const bool sound = configured && polls && in_frame < 13;
        if (!busy && !requests.empty()) {
            busy = true, phase = 0, answer.clear(), tries = 0;
        }
        if (busy && (!sound || (alternate = !alternate))) return control_step();
        if (sound) {
            token(PID_IN, 1);
            await(SOUND, 200);
        }
    }
    long frame_at = 0;
    bool alternate = false;
    bool dropped_ack = false;

    void control_step() {
        const uint8_t* s = requests.front().setup;
        const int length = s[6] | s[7] << 8;
        if (phase == 0) {
            token(PID_SETUP, 0);
            packet(DATA0, s, 8);
            ctl_toggle = 1;
            await(HANDSHAKE, 200);
        } else if (phase == 1 || (phase == 2 && !length)) {
            token(PID_IN, 0);
            await(CONTROL_IN, 200);
        } else if (phase == 3) {
            token(PID_PING, 0);
            await(HANDSHAKE, 200);
        } else {
            token(PID_OUT, 0);
            packet(DATA1, nullptr, 0);
            await(HANDSHAKE, 200);
        }
    }

    void finish(const char* how) {
        const uint8_t* s = requests.front().setup;
        if (!strcmp(how, "ok")) {
            if (s[0] == 0 && s[1] == 5) address = s[2];
            if (s[0] == 0 && s[1] == 9) configured = s[2] != 0, bulk_toggle = 0, transfer.clear();
            if (s[0] == 2 && s[1] == 1 && s[4] == 0x81) bulk_toggle = 0;
        } else
            stalls++;
        if (control) {
            for (int i = 0; i < 8; i++) fprintf(control, "%02x", s[i]);
            fprintf(control, " %s ", how);
            for (uint8_t b : answer) fprintf(control, "%02x", b);
            fprintf(control, "\n");
        }
        requests.pop_front();
        busy = false;
        free_at = now + 200;
    }

    void handshake() {
        if (!dropped_ack) out.push_front({ACK});
        free_at = now + 12 + 8;
        dropped_ack = false;
    }

    void sent(Usb3320& chip, const std::vector<uint8_t>& p) override {
        if (state == RESET) {                           // the chirp
            const long us = p.size() / 60;
            if (us < 1000 || us > 7000) fail("the chirp is not 1 to 7 ms long");
            for (size_t i = 1; i < p.size(); i++) if (p[i]) fail("the chirp is no K");
            chirped = now;
            return;
        }
        if (state != RUN) return;
        if (expect == NOTHING) fail("the device speaks unasked");
        if (lost) fail("an answer to a spoilt packet");
        const int pid = p[0];
        const bool data = pid == DATA0 || pid == DATA1;
        const int what = expect;
        expect = NOTHING;
        free_at = now + 12 + chip.rng() % 10;
        if (data) {
            if (p.size() < 3) fail("a data packet without CRC");
            if (crc16(p.data() + 1, p.size() - 3) != (p[p.size() - 2] | p[p.size() - 1] << 8)) fail("wrong CRC16");
            if (chip.chance(broken)) {                  // spoilt on the way: no ACK
                retries++;
                expect = NOTHING, free_at = now + 100;
                return;
            }
        } else if (p.size() != 1)
            fail("a handshake with something behind it");
        if (what == HANDSHAKE) {
            if (pid == STALL) return finish("stall");
            if (pid == NAK) { naks++; return; }
            if (pid != ACK) fail("no handshake");
            const uint8_t* s = requests.front().setup;
            if (phase == 0) phase = s[6] | s[7] ? 1 : 2;
            else if (phase == 3) phase = 2;
            else finish("ok");
        } else if (what == CONTROL_IN) {
            if (pid == NAK) { naks++; return; }
            if (pid == STALL) return finish("stall");
            if (!data) fail("neither data nor handshake");
            const uint8_t* s = requests.front().setup;
            const int length = s[6] | s[7] << 8;
            if (phase == 2) {
                if (pid != DATA1 || p.size() != 3) fail("the status is not an empty DATA1");
                handshake();
                return finish("ok");
            }
            dropped_ack = chip.chance(broken);
            const bool again = pid != (ctl_toggle ? DATA1 : DATA0);
            if (!again && !dropped_ack) {
                ctl_toggle ^= 1;
                if (p.size() > 67) fail("more than 64 bytes");
                answer.insert(answer.end(), p.begin() + 1, p.end() - 2);
                if (int(answer.size()) > length) fail("more than was asked for");
                if (p.size() < 67 || int(answer.size()) == length) phase = chip.rng() & 1 ? 3 : 2;
            }
            handshake();
        } else {                                        // the sound
            if (pid == NAK) { naks++, free_at = now + 60; return; }
            if (pid == STALL) fail("the sound stalls");
            if (!data) fail("neither data nor handshake");
            if (p.size() > 515) fail("more than 512 bytes");
            in_frame++;
            // an ACK that gets lost: the data counts here, and comes once more
            dropped_ack = chip.chance(broken);
            if (pid != (bulk_toggle ? DATA1 : DATA0)) {
                if (!broken) fail("wrong toggle");
                twice++;
                handshake();
                return;
            }
            bulk_toggle ^= 1;
            tries = 0;
            transfer.insert(transfer.end(), p.begin() + 1, p.end() - 2);
            bytes += p.size() - 3;
            handshake();
            if (p.size() < 515) {
                const uint32_t head[2] = {uint32_t(transfer.size()), uint32_t(chip.next_ns / 1e3)};
                if (bulk) fwrite(head, 4, 2, bulk), fwrite(transfer.data(), 1, transfer.size(), bulk);
                transfers++;
                transfer.clear();
            }
        }
    }
};
