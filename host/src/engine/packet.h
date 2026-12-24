// SPDX-License-Identifier: MIT
// The array's stream packet, version 1, as defined by gateware/README.md and rtl/packetizer.v.
// One UDP payload: this header (little-endian), then the records.
#pragma once
#include <cstring>
#include "common.h"

#pragma pack(push, 1)
struct PacketHeader {
    char     magic[2];      // "WC"
    uint8_t  version;       // 1
    uint8_t  format;        // 0 PCM int16, 1 raw PDM
    uint16_t channels;
    uint16_t records;       // PCM: samples of all channels
    uint32_t seq;           // a gap is lost packets
    uint16_t time[3];       // 96 MHz ticks of the first record
    uint16_t flags;         // bits 2:0 gain, 8 PDM at 3.84 MHz, 9 FPGA dropped packets before this
    uint16_t bad_count;
    uint16_t status_addr;   // one status word per packet, addresses 0..63 in turn
    uint16_t status_data;
};
#pragma pack(pop)
static_assert(sizeof(PacketHeader) == 26);

constexpr int MAX_PACKET = 1472;
constexpr int STATUS_BAD = 32;       // 13 words of bad-microphone bits from this address
constexpr int CONTROL_PORT = 5000;

inline uint64_t packet_time(const PacketHeader& h) {
    return uint64_t(h.time[0]) | uint64_t(h.time[1]) << 16 | uint64_t(h.time[2]) << 32;
}
inline void set_packet_time(PacketHeader& h, uint64_t t) {
    for (int i = 0; i < 3; i++) h.time[i] = uint16_t(t >> (16 * i));
}
// Payload bytes the header announces, or 0 if it is not a version 1 packet.
inline size_t packet_size(const PacketHeader& h) {
    if (h.magic[0] != 'W' || h.magic[1] != 'C' || h.version != 1 || h.format > 1) return 0;
    size_t record = h.format ? 2 * ((h.channels + 15) / 16) : 2 * h.channels;
    size_t n = sizeof(h) + record * h.records;
    return n <= MAX_PACKET ? n : 0;
}
