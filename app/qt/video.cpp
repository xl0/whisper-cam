// SPDX-License-Identifier: MIT
#include "video.h"
#include <fcntl.h>
#include <unistd.h>
#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <stdexcept>
#include <vector>
#include "player.h"
#include "report.h"
#include "store.h"

namespace fs = std::filesystem;

namespace {

constexpr int RATE = 48000, PER_FRAME = RATE / VIDEO_FPS;      // samples of sound
constexpr int QUALITY = 80;

[[noreturn]] void failed() {
    const bool full = errno == ENOSPC || errno == EDQUOT || errno == EFBIG;
    throw std::runtime_error(full ? "DRIVE FULL" : std::string("CANNOT WRITE: ") + std::strerror(errno));
}

// AVI 1.0 with an index: the sizes and counts in its headers are filled in at the end.
class Avi {
public:
    Avi(const std::string& path, int w, int h, int frames, bool sound) : f(std::fopen(path.c_str(), "wb")) {
        if (!f) failed();
        const uint32_t streams = sound ? 2 : 1;
        const size_t riff = list("RIFF", "AVI ");
        sizes.push_back(riff);
        const size_t hdrl = list("LIST", "hdrl");
        tag("avih"), u32(56);
        for (uint32_t v : {1000000 / VIDEO_FPS, 0, 0, 0x110 /* indexed, interleaved */, frames, 0, int(streams),
                           0, w, h, 0, 0, 0, 0})
            u32(v);
        size_t strl = list("LIST", "strl");
        tag("strh"), u32(56), tag("vids"), tag("MJPG");
        for (uint32_t v : {0, 0, 0, 1, VIDEO_FPS, 0, frames, 0, -1, 0}) u32(v);
        u16(0), u16(0), u16(w), u16(h);
        tag("strf"), u32(40), u32(40), u32(w), u32(h), u16(1), u16(24), tag("MJPG"), u32(w * h * 3);
        for (int i = 0; i < 4; i++) u32(0);
        close_list(strl);
        if (sound) {
            strl = list("LIST", "strl");
            tag("strh"), u32(56), tag("auds"), u32(0);
            for (uint32_t v : {0, 0, 0, 1, RATE, 0, frames * PER_FRAME, PER_FRAME * 2, -1, 2}) u32(v);
            u32(0), u32(0);
            tag("strf"), u32(16), u16(1), u16(1), u32(RATE), u32(RATE * 2), u16(2), u16(16);
            close_list(strl);
        }
        close_list(hdrl);
        movi = list("LIST", "movi");
    }
    ~Avi() {
        if (f) std::fclose(f);
    }
    void chunk(const char* id, const void* data, size_t n) {
        const long at = std::ftell(f);
        if (at < 0) failed();
        if (at + n > (1900u << 20)) throw std::runtime_error("CLIP TOO LARGE FOR AVI");
        index.push_back({id, uint32_t(at - long(movi) - 4), uint32_t(n)});
        tag(id), u32(uint32_t(n)), bytes(data, n);
        if (n & 1) bytes("", 1);
    }
    void finish() {
        close_list(movi);
        tag("idx1"), u32(uint32_t(16 * index.size()));
        for (const auto& e : index) tag(e.id), u32(0x10 /* key frame */), u32(e.at), u32(e.size);
        close_list(sizes.front());
        if (std::fflush(f) || fsync(fileno(f))) failed();
        const bool bad = std::fclose(f) != 0;
        f = nullptr;
        if (bad) failed();
    }

private:
    struct Entry { const char* id; uint32_t at, size; };
    void bytes(const void* p, size_t n) {
        if (std::fwrite(p, 1, n, f) != n) failed();
    }
    void tag(const char* four) { bytes(four, 4); }
    void u16(uint32_t v) {
        const unsigned char b[2] = {uint8_t(v), uint8_t(v >> 8)};
        bytes(b, 2);
    }
    void u32(uint32_t v) { u16(v), u16(v >> 16); }
    size_t list(const char* kind, const char* name) {           // returns where its size goes
        tag(kind);
        const size_t at = size_t(std::ftell(f));
        u32(0), tag(name);
        return at;
    }
    void close_list(size_t at) {
        const long end = std::ftell(f);
        if (end < 0 || std::fseek(f, long(at), SEEK_SET)) failed();
        u32(uint32_t(size_t(end) - at - 4));
        if (std::fseek(f, end, SEEK_SET)) failed();
    }
    std::FILE* f;
    size_t movi = 0;
    std::vector<size_t> sizes;
    std::vector<Entry> index;
};

std::string clock_of(double s) {
    char b[32];
    std::snprintf(b, sizeof b, "%d:%04.1f", int(s) / 60, s - int(s) / 60 * 60);
    return b;
}

}

void write_video(const std::string& dir, const std::string& file, const std::function<void(double)>& progress) {
    Player clip(dir);
    Pairs meta = read_pairs(dir + "/meta");
    const std::string id = fs::path(dir).filename().string();
    // a clip cut off by a lost battery has no length in its meta: up to the last that was logged
    const double length = meta.count("seconds") ? std::max(clip.length(), std::strtod(meta["seconds"].c_str(), nullptr))
                                                : clip.length() + 1.0 / VIDEO_FPS;
    const int frames = std::max(int(std::ceil(length * VIDEO_FPS - 1e-6)), 1);
    std::error_code none;
    const bool sound = fs::file_size(dir + "/audio.pcm", none) > 0 && !none;
    const std::string part = file + ".part";

    std::unique_ptr<Avi> avi;
    QImage camera, first;
    std::string jpeg, map, heard, threshold = meta["threshold"];
    std::vector<int16_t> samples;       // of the sound track, not yet written; from `written` on
    long written = 0;
    clip.seek(0);
    for (int k = 0; k < frames; k++) {
        const double t = double(k) / VIDEO_FPS;
        if (clip.frame(t, jpeg)) camera = decode_jpeg(jpeg);
        double logged = -1;
        if (clip.map(t, map, logged) && logged >= 0) {
            char b[32];
            std::snprintf(b, sizeof b, "%g", logged);
            threshold = b;
        }
        clip.sources(t, heard);
        Pairs now = meta;
        for (const auto& [key, value] : clip.changes(t)) now[key] = value;
        now["threshold"] = threshold;
        const size_t space = heard.find(' ');
        now["selected"] = heard.substr(0, space);
        now["sources"] = space == std::string::npos ? "" : heard.substr(space + 1);
        ui::Still still = ui::make_still(id, now, map);
        still.lines[0] = meta["when"] + "   +" + clock_of(t) + " / " + clock_of(length) + "   clip " + id;
        QImage image = draw_still(still, camera, VIDEO_WIDTH);
        if (!avi) {
            avi = std::make_unique<Avi>(part, image.width(), image.height(), frames, sound);
            first = image;
        } else if (image.size() != first.size())
            image = image.copy(0, 0, first.width(), first.height());

        if (sound) {
            std::string pcm;
            double at = 0;
            while (clip.audio(t + 1.0 / VIDEO_FPS + 0.05, pcm, at)) {
                // pieces follow one another; only a real gap (not listening for a while) is silence
                const long due = std::lround(at * RATE), have = written + long(samples.size());
                if (due > have + RATE / 20) samples.resize(samples.size() + size_t(due - have), 0);
                const size_t n = pcm.size() / 2, old = samples.size();
                samples.resize(old + n);
                std::memcpy(samples.data() + old, pcm.data(), n * 2);
            }
            if (samples.size() < PER_FRAME) samples.resize(PER_FRAME, 0);
            avi->chunk("01wb", samples.data(), PER_FRAME * 2);
            samples.erase(samples.begin(), samples.begin() + PER_FRAME);
            written += PER_FRAME;
        }
        const std::string out = encode_jpeg(image, QUALITY);
        if (out.empty()) throw std::runtime_error("CANNOT MAKE A PICTURE");
        avi->chunk("00dc", out.data(), out.size());
        progress(double(k + 1) / frames);
    }
    avi->finish();
    if (std::rename(part.c_str(), file.c_str())) failed();
}

int export_clip(const std::string& clip_dir, const std::string& to) {
    const fs::path from = fs::path(clip_dir);
    const std::string tmp = export_tmp(clip_dir, to);
    int told = -1;
    auto tell = [&](double done) {
        const int percent = int(done * 100);
        if (percent == told) return;
        told = percent;
        std::printf("progress %d\n", percent);
        std::fflush(stdout);
    };
    try {
        fs::remove_all(tmp);
        fs::create_directory(tmp);
        // the raw files as they are, by pieces: the drive may be slow and the screen shows how far
        uintmax_t total = 0, done = 0;
        for (const auto& e : fs::directory_iterator(from)) total += e.file_size();
        std::vector<char> piece(1 << 20);
        for (const auto& e : fs::directory_iterator(from)) {
            const std::string name = tmp + "/" + e.path().filename().string();
            const int in = open(e.path().c_str(), O_RDONLY);
            const int o = open(name.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0644);
            if (in < 0 || o < 0) failed();
            for (ssize_t n; (n = read(in, piece.data(), piece.size())) != 0;) {
                if (n < 0) failed();
                for (ssize_t at = 0, w; at < n; at += w)       // a part, when the room runs out: then why
                    if ((w = write(o, piece.data() + at, size_t(n - at))) < 0) failed();
                done += uintmax_t(n);
                tell(0.3 * double(done) / double(std::max(total, uintmax_t(1))));
                if (fdatasync(o)) failed();               // so that progress means on the drive
            }
            close(in);
            if (close(o)) failed();
        }
        write_video(clip_dir, tmp + "/clip.avi", [&](double f) { tell(0.3 + 0.7 * f); });
        std::printf("exported %s\n", export_place(clip_dir, tmp, to).c_str());
        return 0;
    } catch (const fs::filesystem_error& e) {
        std::printf("error %s\n", e.code() == std::errc::no_space_on_device ? "DRIVE FULL" : "CANNOT WRITE");
        std::fprintf(stderr, "%s\n", e.what());
    } catch (const std::exception& e) {
        std::printf("error %s\n", e.what());
    }
    std::error_code gone;
    fs::remove_all(tmp, gone);
    return 1;
}
