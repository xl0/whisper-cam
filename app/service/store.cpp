// SPDX-License-Identifier: MIT
#include "store.h"
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>
#include <algorithm>
#include <filesystem>
#include <fstream>
#include <random>
#include <sstream>
#include <stdexcept>
#include "proto.h"

namespace fs = std::filesystem;

static void write_synced(const std::string& path, const std::string& data, int mode = 0644) {
    const int fd = open(path.c_str(), O_WRONLY | O_CREAT | O_TRUNC, mode);
    bool ok = fd >= 0;
    for (size_t at = 0; ok && at < data.size();) {
        const ssize_t n = write(fd, data.data() + at, data.size() - at);
        ok = n > 0;
        if (ok) at += size_t(n);
    }
    ok = ok && fsync(fd) == 0;
    if (fd >= 0) close(fd);
    if (!ok) throw std::runtime_error("cannot write " + path);
}
void write_file(const std::string& path, const std::string& data, int mode) {
    write_synced(path + ".tmp", data, mode);
    fs::rename(path + ".tmp", path);
    sync_path(fs::path(path).parent_path().string());
}
std::string read_file(const std::string& path, size_t most) {
    std::ifstream f(path, std::ios::binary | std::ios::ate);
    if (!f) return "";
    std::string s(std::min(most, size_t(f.tellg())), 0);
    f.seekg(0);
    f.read(s.data(), std::streamsize(s.size()));
    return s;
}

// One message of the protocol per line: the same escaping.
Pairs read_pairs(const std::string& path) {
    std::string s = read_file(path);
    Pairs p;
    Msg m;
    while (decode(s, m))
        if (m.words.size() == 2) p[m.words[0]] = m.words[1];
    return p;
}
static std::string lines(const Pairs& p) {
    std::string s;
    for (const auto& [k, v] : p) s += encode({k, v});
    return s;
}
void write_pairs(const std::string& path, const Pairs& p, int mode) { write_file(path, lines(p), mode); }

static bool utf8(const std::string& s) {
    for (size_t i = 0; i < s.size();) {
        const unsigned char c = s[i];
        const int n = c < 0x80 ? 1 : c >= 0xc2 && c < 0xe0 ? 2 : (c & 0xf0) == 0xe0 ? 3 : c >= 0xf0 && c < 0xf5 ? 4 : 0;
        if (!n || i + n > s.size()) return false;
        for (int k = 1; k < n; k++)
            if ((s[i + k] & 0xc0) != 0x80) return false;
        i += size_t(n);
    }
    return true;
}

void sync_path(const std::string& path) {
    const int fd = open(path.c_str(), O_RDONLY);
    if (fd < 0 || fsync(fd) != 0) {
        if (fd >= 0) close(fd);
        throw std::runtime_error("cannot sync " + path);
    }
    close(fd);
}

Phrases read_phrases(const std::string& path) {
    struct stat st;
    if (stat(path.c_str(), &st)) return errno == ENOENT ? Phrases{} : Phrases{{}, "cannot be read"};
    if (!S_ISREG(st.st_mode)) return {{}, "not a file"};          // a pipe would hang the service
    if (size_t(st.st_size) > PHRASE_FILE_MOST) return {{}, "over " + std::to_string(PHRASE_FILE_MOST) + " bytes"};
    std::ifstream f(path, std::ios::binary);
    if (!f) return {{}, "cannot be read"};
    Phrases p;
    int number = 0;
    for (std::string line; std::getline(f, line);) {
        const std::string where = "line " + std::to_string(++number);
        if (number == 1 && line.rfind("\xef\xbb\xbf", 0) == 0) line.erase(0, 3);     // an editor's mark
        const size_t a = line.find_first_not_of(" \t\r"), b = line.find_last_not_of(" \t\r");
        if (a == std::string::npos || line[a] == '#') continue;
        line = line.substr(a, b - a + 1);
        if (!utf8(line)) return {{}, where + " is not UTF-8"};
        size_t chars = 0;
        for (unsigned char c : line) {
            if (c < ' ' || c == 0x7f) return {{}, where + " has a control character"};
            chars += (c & 0xc0) != 0x80;
        }
        if (chars > PHRASE_CHARS) return {{}, where + " is over " + std::to_string(PHRASE_CHARS) + " characters"};
        p.list.push_back(line);
    }
    if (f.bad()) return {{}, "cannot be read"};
    if (p.list.size() > PHRASES_MOST) return {{}, "over " + std::to_string(PHRASES_MOST) + " phrases"};
    if (p.list.empty()) return {{}, "no phrase in it"};
    return p;
}

static bool is_id(const std::string& id) {
    return id.size() >= 4 && id.find_first_not_of("0123456789") == std::string::npos;
}

Store::Store(const std::string& d) : dir(d) {
    fs::create_directories(dir + "/captures");
    for (const auto& e : fs::directory_iterator(dir + "/captures")) {
        const std::string name = e.path().filename().string();
        if (e.path().extension() == ".tmp") fs::remove_all(e.path());
        else if (is_id(name)) next = std::max(next, std::stoi(name) + 1);
    }
    next = std::max(next, std::atoi(read_file(dir + "/next").c_str()));
}
std::string Store::take_id() {
    char b[16];
    std::snprintf(b, sizeof b, "%04d", next++);
    write_file(dir + "/next", std::to_string(next));    // a deleted number must not come back: exports
    return b;
}
static std::string with_uid(Pairs meta) {
    std::random_device random;
    char b[24];
    std::snprintf(b, sizeof b, "%08x%08x", unsigned(random()), unsigned(random()));
    meta["uid"] = b;
    return lines(meta);
}
std::string Store::picture(const Pairs& meta, const Pairs& files) {
    const std::string id = take_id(), tmp = path(id) + ".tmp";
    fs::create_directory(tmp);
    for (const auto& [name, data] : files) write_synced(tmp + "/" + name, data);
    write_synced(tmp + "/meta", with_uid(meta));
    sync_path(tmp);
    fs::rename(tmp, path(id));
    sync_path(dir + "/captures");
    return id;
}
std::string Store::new_clip(const Pairs& meta) {
    const std::string id = take_id();
    fs::create_directory(path(id));
    write_file(path(id) + "/meta", with_uid(meta));
    sync_path(dir + "/captures");
    return id;
}
bool Store::has(const std::string& id) const { return is_id(id) && fs::exists(path(id) + "/meta"); }
std::vector<std::string> capture_ids(const std::string& dir) {
    std::vector<std::string> v;
    for (const auto& e : fs::directory_iterator(dir + "/captures")) {
        const std::string name = e.path().filename().string();
        if (is_id(name) && fs::exists(e.path() / "meta")) v.push_back(name);
    }
    std::sort(v.begin(), v.end(), [](const auto& a, const auto& b) { return std::stoi(a) < std::stoi(b); });
    return v;
}
std::vector<std::string> Store::ids() const { return capture_ids(dir); }
void Store::erase(const std::string& id) {
    if (!has(id)) return;
    fs::remove_all(path(id));
    sync_path(dir + "/captures");
}
// NAME of a capture: no colons, which FAT and exFAT do not take.
static std::string export_name(const std::string& capture) {
    Pairs meta = read_pairs(capture + "/meta");
    std::string name;
    for (char c : meta["when"])                     // "2026-12-24 06:16:06"
        if (std::isdigit(static_cast<unsigned char>(c)) || c == '-') name += c;
        else if (c == ' ') name += '_';
    return name + "_" + fs::path(capture).filename().string();
}
std::string export_tmp(const std::string& capture, const std::string& to) {
    return to + "/" + export_name(capture) + "." + read_pairs(capture + "/meta")["uid"] + ".tmp";
}
std::string export_place(const std::string& capture, const std::string& tmp, const std::string& to) {
    const std::string uid = read_pairs(capture + "/meta")["uid"], base = export_name(capture);
    sync_path(tmp);
    std::string name = base;
    for (int n = 2; fs::exists(fs::symlink_status(to + "/" + name)); n++) {
        // this capture, exported before: the new one takes its place
        if (!uid.empty() && read_pairs(to + "/" + name + "/meta")["uid"] == uid) {
            fs::remove_all(to + "/" + name);
            break;
        }
        name = base + "_" + std::to_string(n);
    }
    fs::rename(tmp, to + "/" + name);
    sync_path(to);
    return name;
}
std::string Store::export_to(const std::string& id, const std::string& to) const {
    const std::string tmp = export_tmp(path(id), to);
    fs::remove_all(tmp);
    fs::copy(path(id), tmp, fs::copy_options::recursive);
    for (const auto& e : fs::directory_iterator(tmp)) sync_path(e.path().string());
    return export_place(path(id), tmp, to);
}
double Store::free_mb() const {
    struct statvfs s;
    return statvfs(dir.c_str(), &s) ? 0 : double(s.f_bavail) * s.f_frsize / 1e6;
}

static int append_file(const std::string& path) {
    const int fd = open(path.c_str(), O_WRONLY | O_CREAT | O_APPEND, 0644);
    if (fd < 0) throw std::runtime_error("cannot write " + path);
    return fd;
}
Clip::Clip(const std::string& d, double start)
    : dir(d), video(append_file(dir + "/video.mjpeg")), maps(append_file(dir + "/maps.bin")),
      log(append_file(dir + "/log")), start_(start), synced(start) {
    sync_path(dir);
}
Clip::~Clip() {
    for (int fd : {video, maps, sound, log}) {
        if (fd < 0) continue;
        fdatasync(fd);
        close(fd);
    }
}
void Clip::append(int fd, const std::string& data) {
    if (write(fd, data.data(), data.size()) != ssize_t(data.size())) failed = true;
}
void Clip::frame(double t, const std::string& jpeg) {
    append(video, jpeg);
    line("frame " + fmt_time(t - start_) + " " + std::to_string(video_at) + " " + std::to_string(jpeg.size()));
    video_at += jpeg.size();
}
void Clip::map(double t, const std::string& floats, double threshold) {
    append(maps, floats);
    line("map " + fmt_time(t - start_) + " " + std::to_string(maps_at) + " " + std::to_string(floats.size()) + " " +
         fmt(threshold));
    maps_at += floats.size();
}
void Clip::audio(double t, const std::string& pcm) {
    if (sound < 0) sound = append_file(dir + "/audio.pcm");
    append(sound, pcm);
    line("audio " + fmt_time(t - start_) + " " + std::to_string(sound_at) + " " + std::to_string(pcm.size()));
    sound_at += pcm.size();
}
void Clip::line(const std::string& text) { append(log, text + "\n"); }
void Clip::sync(double now) {
    if (now - synced >= 1) {
        synced = now;
        for (int fd : {video, maps, sound, log})                 // the log after what it points to
            if (fd >= 0) failed |= fdatasync(fd) != 0;
    }
    if (failed) throw std::runtime_error("cannot write the clip");
}
