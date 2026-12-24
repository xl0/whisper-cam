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
void write_pairs(const std::string& path, const Pairs& p, int mode = 0644);          // throws
void write_file(const std::string& path, const std::string& data, int mode = 0644);  // whole or not at all; throws
std::string read_file(const std::string& path, size_t most = SIZE_MAX);

// The owner's note phrases, DIR/phrases.txt: UTF-8, one a line; empty lines and lines from # are not
// phrases. No file: no phrases and no error. A file that cannot be used as it is gives none, and why.
constexpr size_t PHRASE_CHARS = 40, PHRASES_MOST = 32, PHRASE_FILE_MOST = 4096;
struct Phrases {
    std::vector<std::string> list;
    std::string error;
};
Phrases read_phrases(const std::string& path);

void sync_path(const std::string& path);          // a file's data, or a directory's entries; throws

// A capture on a drive is DIR/NAME/, NAME as "2026-12-24_061606_0001": when it was made, and its id.
// Ids start anew on every camera and clocks can be wrong, so a folder of that name is replaced only
// by the same capture (meta "uid"); anything else stays, and the new one is NAME_2, NAME_3...
// The files are gathered in export_tmp(), then export_place() gives them their name, which it returns.
std::string export_tmp(const std::string& capture, const std::string& to);
std::string export_place(const std::string& capture, const std::string& tmp, const std::string& to);   // throws

// The files a capture can have: what a client may ask for by name.
constexpr const char* CAPTURE_FILES[] = {"meta",     "picture.jpg", "report.jpg", "map.bin", "raw.wcr",
                                         "video.mjpeg", "maps.bin",    "audio.pcm",  "log"};
// The captures in a data directory, oldest first. Reads only.
std::vector<std::string> capture_ids(const std::string& dir);

// DIR/settings, DIR/phrases.txt, DIR/phone and DIR/captures/NNNN/: meta, and picture.jpg + map.bin
// (+ raw.wcr, report.jpg) for a picture, video.mjpeg + maps.bin + log (+ audio.pcm) for a clip.
class Store {
public:
    explicit Store(const std::string& dir);                  // makes it; drops what was half written
    Pairs settings() const { return read_pairs(dir + "/settings"); }
    void settings(const Pairs& p) const { write_pairs(dir + "/settings", p); }
    std::string phrases_path() const { return dir + "/phrases.txt"; }
    // "ssid" and "password" of the camera's Wi-Fi; readable by the owner alone.
    Pairs phone() const { return read_pairs(dir + "/phone"); }
    void phone(const Pairs& p) const { write_pairs(dir + "/phone", p, 0600); }

    // Both add "uid" to the meta: what tells this capture from any other, of any camera.
    // A new picture appears complete or not at all. files: name -> content. Returns the id.
    std::string picture(const Pairs& meta, const Pairs& files);
    std::string new_clip(const Pairs& meta);                  // returns the id
    bool has(const std::string& id) const;
    std::string path(const std::string& id) const { return dir + "/captures/" + id; }
    std::vector<std::string> ids() const;                     // oldest first
    void erase(const std::string& id);
    std::string export_to(const std::string& id, const std::string& to) const;   // returns NAME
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
    void map(double t, const std::string& floats, double threshold);
    void audio(double t, const std::string& pcm);             // 16 bit, 48 kHz, mono
    void line(const std::string& text);
    void sync(double now);                                    // once a second; throws if writing failed
    double start() const { return start_; }
private:
    void append(int fd, const std::string& data);
    std::string dir;
    int video, maps, log, sound = -1;                         // the sound file once there is sound
    size_t video_at = 0, maps_at = 0, sound_at = 0;
    double start_, synced;
    bool failed = false;
};
