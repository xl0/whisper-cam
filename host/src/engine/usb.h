// SPDX-License-Identifier: MIT
// The small board at a USB socket: the same packets as by network, one to a bulk transfer, and control writes as
// vendor requests (gateware/README.md, "USB device"). By libusb 1.0; also the way on Android, where the descriptor of
// an opened device comes from the system.
#pragma once
#include <deque>
#include <memory>
#include "platform.h"

struct libusb_context;
struct libusb_device_handle;
struct libusb_transfer;

class Usb : public Receiver {
public:
    explicit Usb(size_t transfer = 1536);    // opens the board; throws and says why if it cannot
    ~Usb() override;
    // While the board is unplugged it says false, and looks for it three times a second. When it is there again
    // the stream is asked for anew, and the first datagrams carry `restarted`.
    bool receive(Datagrams& d, int timeout_ms) override;
    void stream(bool on) override;           // on: the board's network chip goes to sleep too
    void write(uint16_t address, uint16_t value);
    std::string describe() const;            // name, place, speed

    struct Count { double seconds = 0; uint64_t bytes = 0, wrong = 0; };
    Count count(double seconds);             // the board's counter instead of sound; needs transfers of 16384

private:
    enum { TRANSFERS = 256 };                // 23 ms of the stream wait in the system for us
    size_t size;
    libusb_context* context = nullptr;
    libusb_device_handle* handle = nullptr;
    std::vector<libusb_transfer*> transfers;
    std::vector<std::vector<uint8_t>> buffers;
    std::deque<libusb_transfer*> done;       // filled, in order
    int flying = 0;                          // with the system
    bool broken = false;                     // the device is gone, or a transfer failed
    bool wanted = false;                     // the stream is to run
    bool fresh = true, any = false;          // no good packet yet since the start; `last` is valid
    uint32_t last = 0;                       // sequence number
    double next_try = 0;
    std::string name;

    static void finished(libusb_transfer* t);
    bool open(bool must);
    void close();
    void land();                             // take back what is with the system
    void begin();
    void submit(libusb_transfer* t);
    void wait(int timeout_ms);
};
