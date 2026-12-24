// SPDX-License-Identifier: MIT
#include "player.h"
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <algorithm>
#include <cstdio>
#include <sstream>
#include <stdexcept>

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
        Entry e{};
        if (!(in >> kind >> e.t)) continue;
        if (kind == "sources" || kind == "set") {
            std::getline(in >> std::ws, e.words);
            (kind == "set" ? sets : heard.entries).push_back(e);
            continue;
        }
        if (!(in >> e.at >> e.size)) continue;
        if (!(in >> e.threshold)) e.threshold = -1;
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
bool Player::newest(Track& t, double pos, size_t& i) {
    if (t.entries.empty()) return false;
    auto after = std::upper_bound(t.entries.begin(), t.entries.end(), pos,
                                  [](double p, const Entry& e) { return p < e.t; });
    i = after == t.entries.begin() ? 0 : size_t(after - t.entries.begin()) - 1;
    if (i == t.given) return false;
    t.given = i;
    return true;
}
void Player::seek(double pos) {
    frames.given = maps.given = heard.given = SIZE_MAX;
    next_sound = 0;
    while (next_sound < sound.entries.size() && sound.entries[next_sound].t < pos) next_sound++;
}
bool Player::frame(double pos, std::string& jpeg) {
    size_t i;
    return newest(frames, pos, i) && read(frames.fd, frames.entries[i], jpeg);
}
bool Player::map(double pos, std::string& floats, double& threshold) {
    size_t i;
    if (!newest(maps, pos, i)) return false;
    threshold = maps.entries[i].threshold;
    return read(maps.fd, maps.entries[i], floats);
}
bool Player::sources(double pos, std::string& words) {
    size_t i;
    if (!newest(heard, pos, i)) return false;
    words = heard.entries[i].words;
    return true;
}
Pairs Player::changes(double pos) const {
    Pairs p;
    std::string k, v;
    for (const Entry& e : sets)
        if (e.t <= pos && (std::istringstream(e.words) >> k >> v)) p[k] = v;
    return p;
}
bool Player::audio(double upto, std::string& pcm, double& at) {
    if (next_sound >= sound.entries.size() || sound.entries[next_sound].t > upto) return false;
    at = sound.entries[next_sound].t;
    return read(sound.fd, sound.entries[next_sound++], pcm);
}
