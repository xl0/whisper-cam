// SPDX-License-Identifier: MIT
// What the engine needs from the operating system beyond standard C++. platform_linux.cpp.
#pragma once
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

// A batch of UDP datagrams, each up to `stride` bytes.
struct Datagrams {
    static constexpr int COUNT = 64;
    size_t stride;
    std::vector<uint8_t> data;
    std::vector<int>     size;      // of those received or to be sent
    int count = 0;
    bool restarted = false;         // the stream began anew with the first of these
    explicit Datagrams(size_t stride) : stride(stride), data(stride * COUNT), size(COUNT) {}
    uint8_t* at(int i) { return data.data() + i * stride; }
};

// Where the array's stream comes from, one packet to a datagram: the network (engine.cpp) or USB (usb.h).
struct Receiver {
    virtual ~Receiver() = default;
    virtual bool receive(Datagrams& d, int timeout_ms) = 0;    // false: nothing came
    virtual void stream(bool on) = 0;                          // repeated while nothing comes
};

// Bound to all interfaces. Several sockets on the one port multiply the kernel's buffering without
// raising net.core.rmem_max: the stream's packets are spread over them by sequence number (byte 8
// of the payload), so datagrams arrive slightly out of order.
class Udp {
public:
    static constexpr int SPREAD = 16;        // sockets for a receiver of the array's stream
    explicit Udp(int port, int sockets = 1); // port 0 = any
    ~Udp();
    int    port() const;
    size_t receive_buffer() const;           // what the kernel granted, all sockets
    // Fills d with what has arrived, a few from each socket in turn.
    bool   receive(Datagrams& d, int timeout_ms);
    void   send(const std::string& ip, int port, const void* data, size_t size);
    void   send_batch(const std::string& ip, int port, Datagrams& d);
    // Wait for one datagram and tell where it came from.
    bool   receive_from(std::vector<uint8_t>& data, std::string& ip, int& port, int timeout_ms);
private:
    std::vector<int> fds;
};

double thread_seconds();                           // CPU time of the calling thread
void name_thread(const char* name, bool urgent);   // urgent: raise its priority where allowed
