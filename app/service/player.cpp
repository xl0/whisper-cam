// SPDX-License-Identifier: MIT
#include "player.h"
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <algorithm>
#include <cstdio>
#include <sstream>
#include <stdexcept>
#include "store.h"

Player::Player(const std::string& dir) {
    std::istringstream log(read_file(dir + "/log", 16 << 20));
    for (Track* t : {&frames, &maps, &sound}) t->fd = -1;
    frames.fd = open((dir + "/video.mjpeg").c_str(), O_RDONLY);
    maps.fd = open((dir + "/maps.bin").c_str(), O_RDONLY);
    sound.fd = open((dir + "/audio.pcm").c_str(), O_RDONLY);
    if (frames.fd < 0) throw std::runtime_error("no clip in " + dir);
    auto size = [](int fd) {
        struct stat s;
        return fd >= 0 && !fstat(fd, &s) ? size_t(s.st_size) : 0;
    };
    for (std::string line; std::getline(log, line);) {
        if (log.eof()) break;                           // cut off in the middle of a line
        std::istringstream in(line);
        std::string kind;
        Entry e{0, 0, 0, -1};
        if (!(in >> kind >> e.t >> e.at >> e.size)) continue;
        in >> e.threshold;
        if (!in) e.threshold = -1;
        Track* t = kind == "frame" ? &frames : kind == "map" ? &maps : kind == "audio" ? &sound : nullptr;
        // the power may have gone with the line written and its data not
        if (!t || e.size > (16u << 20) || e.at + e.size > size(t->fd)) continue;
        t->entries.push_back(e);
        length_ = std::max(length_, e.t);
    }
}
Player::~Player() {
    for (int fd : {frames.fd, maps.fd, sound.fd})
        if (fd >= 0) close(fd);
}

bool Player::read(int fd, const Entry& e, std::string& data) {
    data.resize(e.size);
    return pread(fd, data.data(), e.size, off_t(e.at)) == ssize_t(e.size);
}
bool Player::newest(Track& t, double pos, std::string& data) {
    if (t.entries.empty()) return false;
    auto after = std::upper_bound(t.entries.begin(), t.entries.end(), pos,
                                  [](double p, const Entry& e) { return p < e.t; });
    const size_t i = after == t.entries.begin() ? 0 : size_t(after - t.entries.begin()) - 1;
    if (i == t.given) return false;
    t.given = i;
    return read(t.fd, t.entries[i], data);
}
void Player::seek(double pos) {
    frames.given = maps.given = SIZE_MAX;
    next_sound = 0;
    while (next_sound < sound.entries.size() && sound.entries[next_sound].t < pos) next_sound++;
}
bool Player::frame(double pos, std::string& jpeg) { return newest(frames, pos, jpeg); }
bool Player::map(double pos, std::string& floats, double& threshold) {
    if (!newest(maps, pos, floats)) return false;
    threshold = maps.entries[maps.given].threshold;
    return true;
}
bool Player::audio(double upto, std::string& pcm, double& at) {
    if (next_sound >= sound.entries.size() || sound.entries[next_sound].t > upto) return false;
    at = sound.entries[next_sound].t;
    return read(sound.fd, sound.entries[next_sound++], pcm);
}
