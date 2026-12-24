// SPDX-License-Identifier: MIT
#include "engine.h"
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <deque>
#include <fstream>
#include <mutex>
#include <thread>
#include "beam.h"
#include "packet.h"
#include "platform.h"

namespace {
constexpr size_t RING = 1 << 17;     // samples, 0.55 s
// Live windows end this far behind the newest sample, for packets still on their way: 4 ms.
constexpr uint64_t LATE = FS / 250;
using Clock = std::chrono::steady_clock;
}

struct Engine::Impl {
    Config cfg;
    Array  array;
    std::unique_ptr<Beamformer> beam;
    std::unique_ptr<Udp> udp;

    std::vector<int16_t> ring;
    std::atomic<uint64_t> head{0};       // samples written, by index from the first packet
    std::atomic<uint64_t> time0{0};      // array time of sample 0
    bool     started = false;
    uint32_t top_seq = 0;                // the highest sequence number seen

    std::vector<uint8_t> file;           // a recording, whole
    size_t   file_at = 0;

    mutable std::mutex m;                // everything below
    std::condition_variable cv;
    Status   st;
    uint16_t bad_words[13] = {};
    Settings settings;
    bool     reset_check = false;
    Result   latest;
    uint64_t taken = 0;
    std::vector<uint8_t> tape;
    size_t   tape_left = 0, tape_packets = 0;

    std::atomic<bool> running{false};
    std::thread source, worker;

    void ingest(const uint8_t* data, size_t size);
    bool file_packet();
    void receive_loop();
    void play_loop();
    void work_loop();
};

// One datagram: place its samples by their time, leaving zeros where packets are missing.
void Engine::Impl::ingest(const uint8_t* data, size_t size) {
    PacketHeader h;
    const int n = array.size();
    bool good = size >= sizeof h;
    if (good) {
        memcpy(&h, data, sizeof h);
        good = packet_size(h) == size && h.format == 0 && h.channels == n;
    }
    std::unique_lock<std::mutex> lock(m);
    if (!good) { st.rejected++; return; }
    st.packets++;
    const uint64_t t = packet_time(h);
    uint64_t at = started ? (t - time0 + TICKS_PER_SAMPLE / 2) / TICKS_PER_SAMPLE : 0;
    // first packet, the array restarted, or more than a second is missing: start over from here
    if (!started || t < time0 || at > head + FS || at + RING / 2 < head) {
        time0 = t - head * TICKS_PER_SAMPLE;
        at = head;
        started = true;
        top_seq = h.seq;
    } else if (int32_t(h.seq - top_seq) > 0) {
        st.lost += h.seq - top_seq - 1;    // provisionally: a late packet takes it back
        top_seq = h.seq;
    } else if (st.lost)
        st.lost--;
    if (h.status_addr >= STATUS_BAD && h.status_addr < STATUS_BAD + 13)
        bad_words[h.status_addr - STATUS_BAD] = h.status_data;
    if (h.status_addr == 2) st.fpga_dropped = h.status_data;
    if (tape_left) {
        tape.insert(tape.end(), data, data + size);
        tape_left--;
        tape_packets++;
    }
    lock.unlock();

    const uint64_t end = at + h.records;
    if (at > head)
        for (uint64_t i = head; i < at; i++) memset(&ring[(i % RING) * n], 0, 2 * n);
    const auto* samples = data + sizeof h;
    for (uint64_t i = at; i < end; i++) memcpy(&ring[(i % RING) * n], samples + (i - at) * 2 * n, 2 * n);
    if (end > head) head.store(end, std::memory_order_release);
}

bool Engine::Impl::file_packet() {
    if (file_at + sizeof(PacketHeader) > file.size()) return false;
    PacketHeader h;
    memcpy(&h, &file[file_at], sizeof h);
    const size_t n = packet_size(h);
    if (!n || file_at + n > file.size()) fail("not a recording, or cut short: " + cfg.file);
    ingest(&file[file_at], n);
    file_at += n;
    return true;
}

void Engine::Impl::receive_loop() {
    name_thread("wcam-receive", true);
    Datagrams d(MAX_PACKET);
    auto control = [&](uint16_t value) {
        if (cfg.fpga.empty()) return;
        const uint8_t c[6] = {'W', 'C', 0, 0, uint8_t(value), uint8_t(value >> 8)};
        udp->send(cfg.fpga, CONTROL_PORT, c, sizeof c);
    };
    control(1);
    while (running) {
        if (!udp->receive(d, 100)) { control(1); continue; }
        for (int i = 0; i < d.count; i++) ingest(d.at(i), size_t(d.size[i]));
    }
    control(0);
}

void Engine::Impl::play_loop() {         // a file at the array's own pace, over and over
    name_thread("wcam-play", false);
    auto t0 = Clock::now();
    uint64_t done = 0;
    while (running) {
        const uint64_t due = uint64_t(std::chrono::duration<double>(Clock::now() - t0).count() * FS);
        while (done < due && running) {
            const uint64_t before = head;
            if (!file_packet()) { file_at = 0; started = false; if (!file_packet()) fail("empty recording"); }
            done += head - before;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
}

void Engine::Impl::work_loop() {
    name_thread("wcam-beam", false);
    const int n = array.size();
    std::vector<int16_t> window(size_t(WINDOW) * n);
    std::vector<bool> dead(n);
    uint64_t end = 0, number = 0;
    Result r;
    std::deque<std::pair<std::vector<float>, std::vector<float>>> sweep;   // levels, functional
    size_t step = 0;
    float swept_lo = 0, swept_hi = 0;                                      // the band they are of
    while (running) {
        Settings s;
        bool reset;
        if (cfg.realtime) {
            const uint64_t h = head.load(std::memory_order_acquire);
            if (h < end + WINDOW + LATE) {
                std::this_thread::sleep_for(std::chrono::milliseconds(2));
                continue;
            }
            if (end) {
                std::lock_guard<std::mutex> lock(m);
                st.skipped += (h - LATE - end) / WINDOW - 1;
            }
            end = h - LATE;
        } else {
            {
                std::unique_lock<std::mutex> lock(m);
                cv.wait(lock, [&] { return !running || taken == number; });
            }
            if (!running) break;
            bool more = true;
            while (more && head < end + WINDOW) more = file_packet();
            if (!more) {
                std::lock_guard<std::mutex> lock(m);
                st.ended = true;
                cv.notify_all();
                break;
            }
            end += WINDOW;
        }
        const uint64_t start = end - WINDOW;
        for (size_t i = 0; i < WINDOW;) {
            const size_t at = (start + i) % RING, len = std::min<size_t>(WINDOW - i, RING - at);
            memcpy(&window[i * n], &ring[at * n], len * n * 2);
            i += len;
        }
        {
            std::lock_guard<std::mutex> lock(m);
            s = settings;
            reset = reset_check;
            reset_check = false;
            for (int c = 0; c < n; c++) dead[c] = c < 208 && (bad_words[c / 16] >> (c % 16) & 1);
        }
        const bool automatic = s.focus < 0;
        if (!automatic || s.band_lo != swept_lo || s.band_hi != swept_hi) sweep.clear();
        swept_lo = s.band_lo;
        swept_hi = s.band_hi;
        if (automatic) s.focus = SWEEP[step++ % std::size(SWEEP)];
        beam->set(s);
        if (reset) beam->reset_check();
        r.time = time0 + start * TICKS_PER_SAMPLE;
        beam->process(window.data(), dead, r);
        r.focus = automatic ? -1 : s.focus;
        if (automatic) {
            sweep.push_back({r.levels, r.functional});
            if (sweep.size() > std::size(SWEEP)) sweep.pop_front();
            for (const auto& [levels, functional] : sweep)
                for (size_t i = 0; i < r.levels.size(); i++)
                    if (functional[i] > r.functional[i]) {
                        r.functional[i] = functional[i];
                        r.levels[i] = levels[i];
                    }
        }
        r.number = ++number;
        {
            std::lock_guard<std::mutex> lock(m);
            latest = r;
        }
        cv.notify_all();
    }
}

Engine::Engine(const Config& c) : p(new Impl) {
    p->cfg = c;
    p->settings = c.settings;
    p->array = load_array(c.array_csv, c.mics);
    p->beam.reset(new Beamformer(p->array, c.settings, c.calibration));
    p->ring.assign(RING * p->array.size(), 0);
    p->st.device = p->beam->device();
    p->st.fp16 = c.settings.fp16;
    p->st.channels = p->array.size();
    if (!c.file.empty()) {
        std::ifstream f(c.file, std::ios::binary | std::ios::ate);
        if (!f) fail("cannot open " + c.file);
        p->file.resize(size_t(f.tellg()));
        f.seekg(0);
        f.read(reinterpret_cast<char*>(p->file.data()), std::streamsize(p->file.size()));
    } else {
        if (!c.realtime) fail("only a file can be processed unpaced");
        p->udp.reset(new Udp(c.port, Udp::SPREAD));
    }
}

Engine::~Engine() { stop(); }

void Engine::start() {
    if (p->running.exchange(true)) return;
    auto guarded = [this](void (Impl::*loop)()) {
        return std::thread([this, loop] {
            try { (p.get()->*loop)(); }
            catch (const std::exception& e) {
                std::lock_guard<std::mutex> lock(p->m);
                p->st.error = e.what();
                p->running = false;
                p->cv.notify_all();
            }
        });
    };
    if (p->udp) p->source = guarded(&Impl::receive_loop);
    else if (p->cfg.realtime) p->source = guarded(&Impl::play_loop);
    p->worker = guarded(&Impl::work_loop);
}

void Engine::stop() {
    { std::lock_guard<std::mutex> lock(p->m); p->running = false; }
    p->cv.notify_all();
    if (p->source.joinable()) p->source.join();
    if (p->worker.joinable()) p->worker.join();
}

void Engine::configure(const Settings& s) {
    std::lock_guard<std::mutex> lock(p->m);
    // what the check has collected belongs to the old band and focus
    if (s.check && (!p->settings.check || s.band_lo != p->settings.band_lo || s.focus != p->settings.focus))
        p->reset_check = true;
    p->settings = s;
}

bool Engine::next(Result& out, int timeout_ms) {
    std::unique_lock<std::mutex> lock(p->m);
    p->cv.wait_for(lock, std::chrono::milliseconds(timeout_ms),
                   [&] { return p->latest.number > out.number || p->st.ended || !p->st.error.empty(); });
    if (p->latest.number <= out.number) return false;
    out = p->latest;
    p->taken = out.number;
    lock.unlock();
    p->cv.notify_all();
    return true;
}

Status Engine::status() const {
    std::lock_guard<std::mutex> lock(p->m);
    Status s = p->st;
    for (int c = 0; c < s.channels && c < 208; c++)
        if (p->bad_words[c / 16] >> (c % 16) & 1) s.bad.push_back(c);
    return s;
}

void Engine::record(double seconds) {
    std::lock_guard<std::mutex> lock(p->m);
    const int per_packet = (723 - 13) / p->array.size();
    p->tape.clear();
    p->tape_packets = 0;
    p->tape_left = size_t(seconds * FS / per_packet);
    p->tape.reserve(p->tape_left * (sizeof(PacketHeader) + 2 * size_t(p->array.size()) * per_packet));
}

bool Engine::recording() const {
    std::lock_guard<std::mutex> lock(p->m);
    return p->tape_left > 0;
}

size_t Engine::save(const std::string& path) {
    std::lock_guard<std::mutex> lock(p->m);
    std::ofstream f(path, std::ios::binary);
    f.write(reinterpret_cast<const char*>(p->tape.data()), std::streamsize(p->tape.size()));
    if (!f) fail("cannot write " + path);
    p->tape_left = 0;
    return p->tape_packets;
}

std::vector<std::string> Engine::devices() { return Vk::list(); }

std::vector<Peak> find_peaks(const Result& r, float range_db, int max) {
    const auto& map = r.functional;
    const int w = r.nx, h = r.ny;
    if (map.empty()) return {};
    auto db = [](float v) { return 10 * std::log10(std::max(v, 1e-20f)); };
    const float top = db(*std::max_element(map.begin(), map.end()));
    std::vector<std::pair<float, int>> found;          // level, point
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            const float v = map[y * w + x];
            if (!(v > 0) || db(v) < top - range_db) continue;
            bool peak = true;
            for (int j = std::max(y - 1, 0); j <= std::min(y + 1, h - 1); j++)
                for (int i = std::max(x - 1, 0); i <= std::min(x + 1, w - 1); i++)
                    if (map[j * w + i] > v) peak = false;
            if (peak) found.push_back({r.levels[y * w + x], y * w + x});
        }
    std::sort(found.rbegin(), found.rend());
    std::vector<Peak> out;
    for (auto& [level, i] : found) {
        const int x = i % w, y = i / w;
        auto vertex = [&](int step) {    // of the parabola through 3 samples, in dB
            float a = db(map[i - step]), b = db(map[i]), c = db(map[i + step]), q = a - 2 * b + c;
            return q < 0 ? std::clamp(0.5f * (a - c) / q, -0.5f, 0.5f) : 0.f;
        };
        const float fx = x + (x > 0 && x < w - 1 ? vertex(1) : 0), fy = y + (y > 0 && y < h - 1 ? vertex(w) : 0);
        Peak p{r.span_x * (2 * fx / (w - 1) - 1), r.span_y * (2 * fy / (h - 1) - 1), db(level), db(map[i]) - top};
        bool near = false;
        for (auto& q : out) near |= std::hypot(p.ux - q.ux, p.uy - q.uy) < 0.04f;
        if (near) continue;
        out.push_back(p);
        if (int(out.size()) == max) break;
    }
    return out;
}
