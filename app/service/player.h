// SPDX-License-Identifier: MIT
// A clip read back: what its log says was there, up to a position. No clock and no output.
#pragma once
#include <cstdint>
#include <string>
#include <vector>

class Player {
public:
    explicit Player(const std::string& dir);              // throws if there is no log
    ~Player();
    Player(const Player&) = delete;
    double length() const { return length_; }             // s
    void seek(double pos);                                // what is at `pos` counts as not yet given
    // The newest picture and map (level, then sharpened) at `pos`, if not given already.
    bool frame(double pos, std::string& jpeg);
    bool map(double pos, std::string& floats, double& threshold);   // threshold < 0: not logged
    // The next piece of sound (16 bit, 48 kHz, mono) that begins before `upto`; its time.
    bool audio(double upto, std::string& pcm, double& at);
private:
    struct Entry { double t; size_t at, size; double threshold; };
    struct Track {
        std::vector<Entry> entries;
        int fd = -1;
        size_t given = SIZE_MAX;
    };
    static bool newest(Track& track, double pos, std::string& data);
    static bool read(int fd, const Entry& e, std::string& data);
    Track frames, maps, sound;
    size_t next_sound = 0;
    double length_ = 0;
};
