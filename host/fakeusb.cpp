// SPDX-License-Identifier: MIT
// The small board at USB, pretended, for test.py: the functions of libusb that src/engine/usb.cpp calls, put before
// the real ones with LD_PRELOAD. A recording comes at its own pace out of a ring of 32 packets, as from the gateware:
// numbers from 0 at each start, one too many is dropped and counted, something is left over from the time before.
//
//   WCAM_FAKE_USB=FILE[,gap=T][,unplug=T][,plug=T][,slow=1][,refuse=1]      T: seconds after libusb_init
//
// gap: 24 packets are dropped at once. It ends the program if a transfer is handed in twice or not taken back.
#include <libusb.h>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <fstream>
#include <iterator>
#include <string>
#include <thread>
#include <vector>
#include "packet.h"

struct libusb_device { int refs = 0; };
struct libusb_device_handle { bool gone = false; };

static std::vector<uint8_t> file;
static std::vector<std::pair<size_t, size_t>> packets;
static double gap = 1e9, unplug = 1e9, plug = 1e9, origin, started, period;
static bool slow, refuse, gapped, leftover = true;
static libusb_device device;
static libusb_device_handle* opened;
static std::deque<libusb_transfer*> waiting, cancelled;
static uint16_t reg[256];
static uint64_t made, taken;            // packets the board has put into its ring or dropped, and looked at by the host
static uint16_t dropped, flag;

static double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count() - origin; }
static bool plugged() { return now() < unplug || now() >= plug; }
static void die(const char* what) { fprintf(stderr, "fake USB: %s\n", what); _Exit(3); }
static bool gone() {
    if (!plugged() && opened) {
        opened->gone = true;
        memset(reg, 0, sizeof reg);
    }
    return !opened || opened->gone;
}

extern "C" {
int libusb_init(libusb_context**) {
    origin = now();
    std::string s = getenv("WCAM_FAKE_USB");
    for (size_t at = 0, n = 0; at <= s.size(); n++) {
        const size_t end = std::min(s.find(',', at), s.size());
        const std::string w = s.substr(at, end - at), key = w.substr(0, w.find('='));
        at = end + 1;
        if (!n) {
            std::ifstream f(w, std::ios::binary);
            file.assign(std::istreambuf_iterator<char>(f), {});
            continue;
        }
        const double v = atof(w.c_str() + key.size() + 1);
        if (key == "gap") gap = v;
        else if (key == "unplug") unplug = v;
        else if (key == "plug") plug = v;
        else if (key == "slow") slow = v;
        else if (key == "refuse") refuse = v;
        else die("no such option");
    }
    for (size_t at = 0; at < file.size();) {
        PacketHeader h;
        memcpy(&h, &file[at], sizeof h);
        packets.push_back({at, packet_size(h)});
        period = double(h.records) / 240000;
        at += packet_size(h);
    }
    if (packets.empty()) die("no recording");
    return 0;
}
void libusb_exit(libusb_context*) { if (opened || !waiting.empty()) die("not closed"); }

ssize_t libusb_get_device_list(libusb_context*, libusb_device*** list) {
    static libusb_device* one[2];
    one[0] = plugged() ? &device : nullptr;
    *list = one;
    return plugged();
}
void libusb_free_device_list(libusb_device**, int) {}
int libusb_get_device_descriptor(libusb_device*, libusb_device_descriptor* d) {
    *d = {};
    d->idVendor = 0x1209, d->idProduct = 1, d->iProduct = 2;
    return 0;
}
int libusb_open(libusb_device*, libusb_device_handle** h) {
    if (refuse) return LIBUSB_ERROR_ACCESS;
    if (opened) die("opened twice");
    *h = opened = new libusb_device_handle;
    return 0;
}
void libusb_close(libusb_device_handle* h) {
    if (!waiting.empty() || !cancelled.empty()) die("closed with transfers under way");
    delete h;
    opened = nullptr;
}
libusb_device* libusb_get_device(libusb_device_handle*) { return &device; }
int libusb_get_device_speed(libusb_device*) { return slow ? LIBUSB_SPEED_FULL : LIBUSB_SPEED_HIGH; }
uint8_t libusb_get_bus_number(libusb_device*) { return 1; }
uint8_t libusb_get_device_address(libusb_device*) { return 7; }
int libusb_get_string_descriptor_ascii(libusb_device_handle*, uint8_t, unsigned char* text, int n) {
    return snprintf(reinterpret_cast<char*>(text), size_t(n), "Whisper Cam, pretended");
}
int libusb_claim_interface(libusb_device_handle*, int) { return gone() ? LIBUSB_ERROR_NO_DEVICE : 0; }
int libusb_release_interface(libusb_device_handle*, int) { return 0; }
int libusb_clear_halt(libusb_device_handle*, unsigned char) { return gone() ? LIBUSB_ERROR_NO_DEVICE : 0; }
const char* libusb_error_name(int) { return "fake error"; }

int libusb_control_transfer(libusb_device_handle*, uint8_t type, uint8_t request, uint16_t value, uint16_t index,
                            unsigned char*, uint16_t length, unsigned) {
    if (gone()) return LIBUSB_ERROR_NO_DEVICE;
    if (type != 0x40 || request != 1 || length || index > 255) return LIBUSB_ERROR_PIPE;
    if (!index && (value & 1) && !(reg[0] & 1)) {
        started = now(), made = taken = 0, dropped = flag = 0;
        if ((reg[0x40] & 5) != 5) die("the network chip stays on");
    }
    reg[index] = value;
    return 0;
}

libusb_transfer* libusb_alloc_transfer(int) { return static_cast<libusb_transfer*>(calloc(1, sizeof(libusb_transfer))); }
void libusb_free_transfer(libusb_transfer* t) { free(t); }
int libusb_submit_transfer(libusb_transfer* t) {
    if (gone()) return LIBUSB_ERROR_NO_DEVICE;
    if (std::find(waiting.begin(), waiting.end(), t) != waiting.end()) die("a transfer handed in twice");
    if (t->length % 512) die("the length is not a multiple of 512");
    waiting.push_back(t);
    return 0;
}
int libusb_cancel_transfer(libusb_transfer* t) {
    const auto i = std::find(waiting.begin(), waiting.end(), t);
    if (i == waiting.end()) return LIBUSB_ERROR_NOT_FOUND;
    waiting.erase(i);
    cancelled.push_back(t);
    return 0;
}

static void finish(libusb_transfer* t, libusb_transfer_status status, int n) {
    t->status = status, t->actual_length = n;
    t->callback(t);
}

int libusb_handle_events_timeout_completed(libusb_context*, timeval* tv, int*) {
    const double until = now() + double(tv->tv_sec) + 1e-6 * double(tv->tv_usec);
    bool any = false;
    do {
        while (!cancelled.empty()) {
            auto* t = cancelled.front();
            cancelled.pop_front();
            finish(t, LIBUSB_TRANSFER_CANCELLED, 0), any = true;
        }
        if (gone()) while (!waiting.empty()) {
            auto* t = waiting.front();
            waiting.pop_front();
            finish(t, LIBUSB_TRANSFER_NO_DEVICE, 0), any = true;
        }
        const size_t room = waiting.size();     // what the callbacks hand in counts next time
        for (size_t i = 0; i < room && !waiting.empty() && (reg[0] & 1); i++) {
            auto* t = waiting.front();
            if (leftover) {                     // the tail of an old packet
                leftover = false;
                waiting.pop_front();
                memset(t->buffer, 0x55, 922);
                finish(t, LIBUSB_TRANSFER_COMPLETED, 922), any = true;
                continue;
            }
            made = uint64_t((now() - started) / period);
            const uint64_t most = 32 + waiting.size();      // in the board, and in the system
            uint64_t lose = made > taken + most ? made - taken - most : 0;
            if (now() > gap && !gapped) lose += 24, gapped = true;
            taken += lose, dropped = uint16_t(dropped + lose), flag = lose ? 0x200 : flag;
            if (taken >= made) break;
            const auto [at, n] = packets[taken % packets.size()];
            PacketHeader h;
            memcpy(&h, &file[at], sizeof h);
            h.seq = uint32_t(taken);
            set_packet_time(h, uint64_t((started + double(taken) * period) * 240000 + 0.5) * 400);
            h.flags |= flag;
            if (h.status_addr == 2) h.status_data = dropped;
            taken++, flag = 0;
            waiting.pop_front();
            memcpy(t->buffer, &h, sizeof h);
            memcpy(t->buffer + sizeof h, &file[at + sizeof h], n - sizeof h);
            finish(t, LIBUSB_TRANSFER_COMPLETED, int(n)), any = true;
        }
        if (!any) std::this_thread::sleep_for(std::chrono::microseconds(500));
    } while (!any && now() < until);
    return 0;
}
}
