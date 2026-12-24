// SPDX-License-Identifier: MIT
// A clip read back: what its log says was there, up to a position. No clock and no output.
#pragma once
#include <cstdint>
#include <string>
#include <vector>
#include "store.h"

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
    // The sources at `pos`, if not given already: the selected id, then ID,UX,UY,DB,FOCUS,OUTSIDE,ECHO_OF
    // each, space separated. Clips of before they were logged have none.
    bool sources(double pos, std::string& words);
    Pairs changes(double pos) const;                     // settings changed during the clip, up to `pos`
    // The next piece of sound (16 bit, 48 kHz, mono) that begins before `upto`; its time.
    bool audio(double upto, std::string& pcm, double& at);
private:
    struct Entry {                                       // a piece of a file, or the words of a log line
        double t;
        size_t at = 0, size = 0;
        double threshold = -1;
        std::string words;
    };
    struct Track {
        std::vector<Entry> entries;
        int fd = -1;
        size_t given = SIZE_MAX;
    };
    static bool newest(Track& track, double pos, size_t& i);
    static bool read(int fd, const Entry& e, std::string& data);
    Track frames, maps, sound, heard;                    // heard: the sources; no file
    std::vector<Entry> sets;
    size_t next_sound = 0;
    double length_ = 0;
};
