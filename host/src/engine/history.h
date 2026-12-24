// SPDX-License-Identifier: MIT
// The stream's packets as received, in memory: the ring of the past and the recording are lists of
// the same chunks. A chunk handed to a list is never written again, so it can be read (saved,
// reprocessed) without the lock that reception needs.
#pragma once
#include <deque>
#include <memory>
#include <vector>
#include "packet.h"

struct Chunk {
    std::vector<uint8_t>  bytes;   // packets back to back: a recording
    std::vector<uint64_t> at;      // of each: the index of its first sample
    uint64_t end = 0;              // one past the newest sample in it
};
using Chunks = std::deque<std::shared_ptr<const Chunk>>;

// Not thread safe: the engine's lock guards it.
class History {
public:
    // One packet, its first sample at `at`. keep: samples of the past to hold in `past`, 0 = none.
    void add(const uint8_t* data, size_t size, uint64_t at, uint64_t records, uint64_t keep) {
        if (!tape_left && (!keep || frozen)) return;
        if (!open) open = fresh();
        open->bytes.insert(open->bytes.end(), data, data + size);
        open->at.push_back(at);
        open->end = std::max(open->end, at + records);
        if ((tape_left && !--tape_left) || open->bytes.size() + MAX_PACKET > CHUNK) seal(keep);
    }
    void seal(uint64_t keep) {
        if (!open) return;
        if (taping) tape.push_back(open);
        if (!frozen) {
            if (keep) past.push_back(open);
            trim(keep);
        }
        taping = tape_left > 0;
        open.reset();
    }
    void trim(uint64_t keep) {
        if (!keep && !tape_left) open.reset();
        while (!past.empty() && (!keep || past.front()->end + keep < past.back()->end)) {
            // recycle it, unless the recording or a reader still has it
            if (past.front().use_count() == 1) spare = std::const_pointer_cast<Chunk>(past.front());
            past.pop_front();
        }
    }
    // The chunks of `past` that hold its last `samples`.
    Chunks last(uint64_t samples) const {
        size_t i = past.size();
        while (i && past[i - 1]->end + samples > past.back()->end) i--;
        return Chunks(past.begin() + i, past.end());
    }
    // Start a recording with the last `before` samples, then the next `packets`.
    void record(size_t packets, uint64_t before, uint64_t keep) {
        tape_left = 0;
        taping = false;
        seal(keep);
        tape = before ? last(before) : Chunks();
        tape_left = packets;
        taping = packets > 0;
    }

    Chunks past, tape;
    size_t tape_left = 0;          // packets the recording still waits for
    bool   frozen = false;         // `past` stands still

private:
    static constexpr size_t CHUNK = 4 << 20;      // 40 ms of 208 microphones
    std::shared_ptr<Chunk> fresh() {
        auto c = spare ? std::move(spare) : std::make_shared<Chunk>();
        c->bytes.clear();
        c->bytes.reserve(CHUNK);
        c->at.clear();
        c->end = 0;
        return c;
    }
    std::shared_ptr<Chunk> open, spare;
    bool taping = false;           // the open chunk belongs to the recording
};
