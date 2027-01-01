// SPDX-License-Identifier: MIT
#include "usb.h"
#include <libusb.h>
#include <algorithm>
#include <chrono>
#include <cstring>
#include <thread>
#include "common.h"
#include "packet.h"

namespace {
// pid.codes' number for tests, which others use too: the name decides. The same in gateware/usb/device.py and
// host/udev/60-whisper-cam.rules.
constexpr uint16_t VENDOR = 0x1209, PRODUCT = 0x0001;
constexpr const char* NAME = "Whisper Cam";
constexpr uint8_t ENDPOINT = 0x81, REQUEST_WRITE = 1;
constexpr uint16_t REG_CTRL = 0x00, REG_POWER = 0x40, REG_USB_TEST = 0x43;
constexpr uint16_t BY_USB = 5;        // REG_POWER: the stream over USB, the network chip off

double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
std::string said(int code) { return std::string(libusb_error_name(code)); }
}

Usb::Usb(size_t transfer) : size(transfer) {
    if (const int e = libusb_init(&context)) fail("libusb: " + said(e));
    try { open(true); }
    catch (...) { libusb_exit(context); throw; }
    for (int i = 0; i < TRANSFERS; i++) {
        buffers.emplace_back(size);
        transfers.push_back(libusb_alloc_transfer(0));
    }
}

Usb::~Usb() {
    close();
    for (auto* t : transfers) libusb_free_transfer(t);
    libusb_exit(context);
}

// Finds and takes the board. Not there: throws if it `must`, else says false.
bool Usb::open(bool must) {
    libusb_device** list = nullptr;
    const ssize_t n = libusb_get_device_list(context, &list);
    int refused = 0;
    for (ssize_t i = 0; i < n && !handle; i++) {
        libusb_device_descriptor d{};
        if (libusb_get_device_descriptor(list[i], &d) || d.idVendor != VENDOR || d.idProduct != PRODUCT) continue;
        libusb_device_handle* h = nullptr;
        if (const int e = libusb_open(list[i], &h)) { refused = e; continue; }
        unsigned char text[128] = {};
        libusb_get_string_descriptor_ascii(h, d.iProduct, text, sizeof text);
        if (strncmp(reinterpret_cast<char*>(text), NAME, strlen(NAME))) { libusb_close(h); continue; }
        handle = h;
        name = reinterpret_cast<char*>(text);
    }
    libusb_free_device_list(list, 1);
    // plugged in anew it takes a moment until udev has opened it to us
    if (!handle && must && refused == LIBUSB_ERROR_ACCESS)
        fail("the board is at USB, but this user may not open it: see host/udev/60-whisper-cam.rules");
    if (!handle && must)
        fail("no board at USB" + (refused ? ": " + said(refused) : std::string(": is its socket \"Data\" plugged in? See lsusb")));
    if (!handle) return false;
    if (const int speed = libusb_get_device_speed(libusb_get_device(handle)); speed < LIBUSB_SPEED_HIGH) {
        libusb_close(handle);
        handle = nullptr;
        fail("the board is connected at 12 Mbit/s, too slow for sound: try another cable or socket");
    }
    int e = libusb_claim_interface(handle, 0);
    if (!e) e = libusb_clear_halt(handle, ENDPOINT);        // both ends begin at DATA0
    if (e) {
        libusb_close(handle);
        handle = nullptr;
        if (must) fail(e == LIBUSB_ERROR_BUSY ? "another program has the board" : "cannot take the board: " + said(e));
        return false;
    }
    broken = false;
    return true;
}

void Usb::close() {
    if (!handle) return;
    land();
    libusb_release_interface(handle, 0);
    libusb_close(handle);
    handle = nullptr;
}

void Usb::land() {
    if (flying) for (auto* t : transfers) libusb_cancel_transfer(t);    // those not with the system say so, no harm
    for (const double until = now() + 2; flying && now() < until;) wait(100);
    done.clear();
}

void Usb::finished(libusb_transfer* t) {
    Usb& u = *static_cast<Usb*>(t->user_data);
    u.flying--;
    if (t->status == LIBUSB_TRANSFER_COMPLETED) u.done.push_back(t);
    else if (t->status != LIBUSB_TRANSFER_CANCELLED) u.broken = true;
}

void Usb::submit(libusb_transfer* t) {
    const size_t i = size_t(std::find(transfers.begin(), transfers.end(), t) - transfers.begin());
    libusb_fill_bulk_transfer(t, handle, ENDPOINT, buffers[i].data(), int(size), finished, this, 0);
    if (libusb_submit_transfer(t)) broken = true;
    else flying++;
}

void Usb::wait(int timeout_ms) {
    timeval tv{timeout_ms / 1000, timeout_ms % 1000 * 1000};
    libusb_handle_events_timeout_completed(context, &tv, nullptr);
}

void Usb::write(uint16_t address, uint16_t value) {
    if (!handle || broken) return;
    const int e = libusb_control_transfer(handle, LIBUSB_REQUEST_TYPE_VENDOR | LIBUSB_RECIPIENT_DEVICE, REQUEST_WRITE,
                                          value, address, nullptr, 0, 500);
    if (e == LIBUSB_ERROR_PIPE) fail("the board refuses a control write: other gateware?");
    if (e < 0) broken = true;
}

void Usb::begin() {
    write(REG_CTRL, 0);
    write(REG_POWER, BY_USB);
    fresh = true, any = false;
    if (!flying) for (auto* t : transfers) if (!broken) submit(t);
    write(REG_CTRL, 1);
}

void Usb::stream(bool on) {
    if (on && !wanted) {
        wanted = true;
        begin();
    } else if (on) {                            // no sound for a while: say it again
        write(REG_POWER, BY_USB);
        write(REG_CTRL, 1);
    } else {
        wanted = false;
        write(REG_CTRL, 0);
        write(REG_POWER, 0);
    }
}

bool Usb::receive(Datagrams& d, int timeout_ms) {
    d.count = 0;
    d.restarted = false;
    if (broken) close();
    if (!handle) {
        if (now() < next_try || !open(false)) {
            if (now() >= next_try) next_try = now() + 0.3;
            std::this_thread::sleep_for(std::chrono::milliseconds(std::min(timeout_ms, 100)));
            return false;
        }
        if (wanted) begin();
    }
    for (const double until = now() + 1e-3 * timeout_ms; done.empty() && !broken;) {
        const int left = int(1e3 * (until - now()));
        if (left <= 0) return false;
        wait(left);
    }
    while (d.count < Datagrams::COUNT && !done.empty()) {
        libusb_transfer* t = done.front();
        const size_t n = size_t(t->actual_length);
        PacketHeader h;
        bool good = n >= sizeof h && n <= d.stride;
        if (good) {
            memcpy(&h, t->buffer, sizeof h);
            good = packet_size(h) == n;
        }
        // nothing overtakes on this way: a number that does not grow is a new beginning (after a sleep of the host)
        const bool again = good && (fresh || (any && int32_t(h.seq - last) <= 0));
        if (again && d.count) break;
        if (again) d.restarted = true, fresh = false;
        if (good) last = h.seq, any = true;
        // before the first good one: what was left over in the board from the time before
        if (!fresh) {
            d.size[d.count] = int(std::min(n, d.stride));
            memcpy(d.at(d.count), t->buffer, size_t(d.size[d.count]));
            d.count++;
        }
        done.pop_front();
        if (!broken) submit(t);
    }
    return d.count > 0;
}

std::string Usb::describe() const {
    if (!handle) return "unplugged";
    libusb_device* d = libusb_get_device(handle);
    const int speed = libusb_get_device_speed(d);
    return name + ", bus " + std::to_string(libusb_get_bus_number(d)) + " device " +
           std::to_string(libusb_get_device_address(d)) + (speed == LIBUSB_SPEED_HIGH ? ", 480 Mbit/s" : ", speed unknown");
}

Usb::Count Usb::count(double seconds) {
    Count c;
    write(REG_CTRL, 0);
    for (auto* t : transfers) if (!broken) submit(t);
    write(REG_USB_TEST, 1);
    double from = 0;
    bool first = true;                          // may be left over from before
    uint32_t next = 0;
    for (const double give_up = now() + seconds + 2; !broken && now() < give_up && c.seconds < seconds;) {
        wait(100);
        for (; !done.empty(); done.pop_front()) {
            libusb_transfer* t = done.front();
            const size_t words = size_t(t->actual_length) / 4;
            if (!first) {
                if (t->actual_length != 4095 * 4) c.wrong++;
                for (size_t i = 0; i < words; i++) {
                    uint32_t v;
                    memcpy(&v, t->buffer + 4 * i, 4);
                    if (v != next) c.wrong++;
                    next = (v + 1) & 0x3fffffff;
                }
                c.bytes += size_t(t->actual_length);
                c.seconds = now() - from;
            } else if (words == 4095) {
                memcpy(&next, t->buffer + 4 * 4094, 4);
                next++;
                first = false;
                from = now();
            }
            if (!broken) submit(t);
        }
    }
    write(REG_USB_TEST, 0);
    land();
    if (broken) fail("the board went away");
    if (!c.bytes) fail("the counter does not come");
    return c;
}
