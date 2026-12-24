// SPDX-License-Identifier: MIT
// What the camera keeps: settings, captures and clips. Power may go at any moment: files are either
// replaced whole (write, sync, rename) or appended to and synced every second.
#pragma once
#include <cstdint>
#include <map>
#include <string>
#include <vector>

using Pairs = std::map<std::string, std::string>;

// "key value" lines. A missing file reads as empty.
Pairs read_pairs(const std::string& path);
void write_pairs(const std::string& path, const Pairs& p);          // throws
void write_file(const std::string& path, const std::string& data);  // whole or not at all; throws
std::string read_file(const std::string& path, size_t most = SIZE_MAX);

// DIR/settings and DIR/captures/NNNN/: meta, and picture.jpg + map.bin (+ raw.wcr) for a picture,
// video.mjpeg + maps.bin + log for a clip.
class Store {
public:
    explicit Store(const std::string& dir);                  // makes it; drops what was half written
    Pairs settings() const { return read_pairs(dir + "/settings"); }
    void settings(const Pairs& p) const { write_pairs(dir + "/settings", p); }

    // A new picture appears complete or not at all. files: name -> content. Returns the id.
    std::string picture(const Pairs& meta, const Pairs& files);
    std::string new_clip(const Pairs& meta);                  // returns the id
    bool has(const std::string& id) const;
    std::string path(const std::string& id) const { return dir + "/captures/" + id; }
    std::vector<std::string> ids() const;                     // oldest first
    void erase(const std::string& id);
    void export_to(const std::string& id, const std::string& to) const;
    double free_mb() const;

private:
    std::string take_id();                                    // never one that was used before
    std::string dir;
    int next = 1;
};

// A clip being written.
class Clip {
public:
    Clip(const std::string& dir, double start);
    ~Clip();                                                  // syncs and closes
    void frame(double t, const std::string& jpeg);
    void map(double t, const std::string& floats);
    void line(const std::string& text);
    void sync(double now);                                    // once a second; throws if writing failed
    double start() const { return start_; }
private:
    void append(int fd, const std::string& data);
    int video, maps, log;
    size_t video_at = 0, maps_at = 0;
    double start_, synced;
    bool failed = false;
};
