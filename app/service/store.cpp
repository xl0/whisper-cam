// SPDX-License-Identifier: MIT
#include "store.h"
#include <fcntl.h>
#include <sys/statvfs.h>
#include <unistd.h>
#include <algorithm>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include "proto.h"

namespace fs = std::filesystem;

static void sync_path(const std::string& path) {
    const int fd = open(path.c_str(), O_RDONLY);
    if (fd < 0 || fsync(fd) != 0) {
        if (fd >= 0) close(fd);
        throw std::runtime_error("cannot sync " + path);
    }
    close(fd);
}
static void write_synced(const std::string& path, const std::string& data) {
    const int fd = open(path.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0644);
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
void write_file(const std::string& path, const std::string& data) {
    write_synced(path + ".tmp", data);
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
void write_pairs(const std::string& path, const Pairs& p) { write_file(path, lines(p)); }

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
std::string Store::picture(const Pairs& meta, const Pairs& files) {
    const std::string id = take_id(), tmp = path(id) + ".tmp";
    fs::create_directory(tmp);
    for (const auto& [name, data] : files) write_synced(tmp + "/" + name, data);
    write_synced(tmp + "/meta", lines(meta));
    sync_path(tmp);
    fs::rename(tmp, path(id));
    sync_path(dir + "/captures");
    return id;
}
std::string Store::new_clip(const Pairs& meta) {
    const std::string id = take_id();
    fs::create_directory(path(id));
    write_pairs(path(id) + "/meta", meta);
    sync_path(dir + "/captures");
    return id;
}
bool Store::has(const std::string& id) const { return is_id(id) && fs::exists(path(id) + "/meta"); }
std::vector<std::string> Store::ids() const {
    std::vector<std::string> v;
    for (const auto& e : fs::directory_iterator(dir + "/captures"))
        if (has(e.path().filename().string())) v.push_back(e.path().filename().string());
    std::sort(v.begin(), v.end(), [](const auto& a, const auto& b) { return std::stoi(a) < std::stoi(b); });
    return v;
}
void Store::erase(const std::string& id) {
    if (!has(id)) return;
    fs::remove_all(path(id));
    sync_path(dir + "/captures");
}
void Store::export_to(const std::string& id, const std::string& to) const {
    const std::string out = to + "/" + id, tmp = out + ".tmp";
    fs::remove_all(tmp);
    fs::copy(path(id), tmp, fs::copy_options::recursive);
    for (const auto& e : fs::directory_iterator(tmp)) sync_path(e.path().string());
    sync_path(tmp);
    fs::remove_all(out);
    fs::rename(tmp, out);
    sync_path(to);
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
Clip::Clip(const std::string& dir, double start)
    : video(append_file(dir + "/video.mjpeg")), maps(append_file(dir + "/maps.bin")),
      log(append_file(dir + "/log")), start_(start), synced(start) {
    sync_path(dir);
}
Clip::~Clip() {
    for (int fd : {video, maps, log}) {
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
void Clip::map(double t, const std::string& floats) {
    append(maps, floats);
    line("map " + fmt_time(t - start_) + " " + std::to_string(maps_at) + " " + std::to_string(floats.size()));
    maps_at += floats.size();
}
void Clip::line(const std::string& text) { append(log, text + "\n"); }
void Clip::sync(double now) {
    if (now - synced >= 1) {
        synced = now;
        for (int fd : {video, maps, log}) failed |= fdatasync(fd) != 0;    // the log after what it points to
    }
    if (failed) throw std::runtime_error("cannot write the clip");
}
