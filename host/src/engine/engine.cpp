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
#include "history.h"
#include "listen.h"
#include "packet.h"
#include "platform.h"
#include "timebase.h"
#ifdef WCAM_USB
#include "usb.h"
#endif

namespace {
constexpr size_t RING = 1 << 17;     // samples, 0.55 s
// Live windows end this far behind the newest sample, for packets still on their way: 4 ms.
constexpr uint64_t LATE = FS / 250;
constexpr size_t AUDIO_MOST = AUDIO_RATE / 2;    // unfetched samples held
constexpr double ARRAY_HZ = double(FS) * TICKS_PER_SAMPLE;
using Clock = std::chrono::steady_clock;
double seconds_now() { return std::chrono::duration<double>(Clock::now().time_since_epoch()).count(); }
}

#ifdef WCAM_USB
static std::unique_ptr<Receiver> open_usb() { return std::make_unique<Usb>(); }
#else
static std::unique_ptr<Receiver> open_usb() { fail("built without USB: libusb-1.0 and its headers were not there"); }
#endif

struct Network : Receiver {
    Udp udp;
    std::string fpga;
    Network(int port, const std::string& fpga) : udp(port, Udp::SPREAD), fpga(fpga) {}
    bool receive(Datagrams& d, int timeout_ms) override { return udp.receive(d, timeout_ms); }
    void stream(bool on) override {
        if (fpga.empty()) return;
        const uint8_t c[6] = {'W', 'C', 0, 0, on, 0};
        udp.send(fpga, CONTROL_PORT, c, sizeof c);
    }
};

struct Engine::Impl {
    Config cfg;
    Array  array;
    std::unique_ptr<Beamformer> beam;
    std::unique_ptr<Receiver> receiver;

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
    History  history;
    Timebase timebase;
    double   freeze_ago = 0;
    uint64_t freeze_request = 0;         // counts what calls for a new map of the frozen scene

    std::unique_ptr<Listener> listener;  // used by one thread; `heard` is its copy for others
    mutable std::mutex am;               // everything below
    std::condition_variable acv;
    Listen   wanted;
    uint64_t want = 0;                   // counts changes of `wanted`
    bool     listening = false;
    std::vector<float> queue;            // 48 kHz, not yet fetched
    double   queue_time = 0;             // host time of its first
    Heard    heard;
    // of the listening thread (unpaced: of audio())
    uint64_t audio_at = 0, have = 0;     // next block's first sample; the `want` applied
    bool     audio_running = false;
    std::vector<bool> audio_dead;

    std::atomic<bool> running{false};
    std::thread source, worker, sound;

    void ingest(const uint8_t* data, size_t size, double arrived);   // 0: not paced
    bool file_packet(double arrived);
    uint64_t keep() const { return uint64_t(double(settings.history) * FS); }   // under m
    std::vector<bool> dead_mics() const;                                        // under m
    void copy_ring(uint64_t start, size_t len, int16_t* out) const;
    void map(const int16_t* window, Settings s, const std::vector<bool>& dead, Result& r);
    void frozen_map(const Chunks& past, double ago, Result& r, std::vector<int16_t>& window) const;
    bool audio_block();                  // false: no samples for it yet
    void listen_loop();
    void receive_loop();
    void play_loop();
    void work_loop();
};

// One datagram: place its samples by their time, leaving zeros where packets are missing.
void Engine::Impl::ingest(const uint8_t* data, size_t size, double arrived) {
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
    const int32_t ahead = started ? int32_t(h.seq - top_seq) : 1;
    if (ahead > 1 && started) st.lost += ahead - 1;    // provisionally: a late packet takes it back
    else if (ahead <= 0 && st.lost) st.lost--;
    // first packet, the array restarted, or more than a second is missing: start over from here
    const bool anew = !started || int64_t(t - time0) < 0;      // time0 may have wrapped below 0
    if (anew || at > head + FS || at + RING / 2 < head) {
        if (anew) timebase = {};
        time0 = t - head * TICKS_PER_SAMPLE;
        at = head;
        started = true;
        top_seq = h.seq;
    } else if (ahead > 0)
        top_seq = h.seq;
    if (arrived > 0) timebase.add(double(t + uint64_t(h.records) * TICKS_PER_SAMPLE) / ARRAY_HZ, arrived);
    if (h.status_addr >= STATUS_BAD && h.status_addr < STATUS_BAD + 13)
        bad_words[h.status_addr - STATUS_BAD] = h.status_data;
    if (h.status_addr == 2) st.fpga_dropped = h.status_data;
    history.add(data, size, at, h.records, keep());
    lock.unlock();

    const uint64_t end = at + h.records;
    if (at > head)
        for (uint64_t i = head; i < at; i++) memset(&ring[(i % RING) * n], 0, 2 * n);
    const auto* samples = data + sizeof h;
    for (uint64_t i = at; i < end; i++) memcpy(&ring[(i % RING) * n], samples + (i - at) * 2 * n, 2 * n);
    if (end > head) head.store(end, std::memory_order_release);
}

bool Engine::Impl::file_packet(double arrived) {
    if (file_at + sizeof(PacketHeader) > file.size()) return false;
    PacketHeader h;
    memcpy(&h, &file[file_at], sizeof h);
    const size_t n = packet_size(h);
    if (!n || file_at + n > file.size()) fail("not a recording, or cut short: " + cfg.file);
    ingest(&file[file_at], n, arrived);
    file_at += n;
    return true;
}

void Engine::Impl::receive_loop() {
    name_thread("wcam-receive", true);
    Datagrams d(MAX_PACKET);
    receiver->stream(true);
    while (running) {
        if (!receiver->receive(d, 100)) { receiver->stream(true); continue; }
        const double arrived = seconds_now();
        if (d.restarted && started) {
            started = false;
            std::lock_guard<std::mutex> lock(m);
            st.restarts++;
        }
        for (int i = 0; i < d.count; i++) ingest(d.at(i), size_t(d.size[i]), arrived);
    }
    receiver->stream(false);
}

void Engine::Impl::play_loop() {         // a file at the array's own pace, over and over
    name_thread("wcam-play", false);
    auto t0 = Clock::now();
    uint64_t done = 0;
    while (running) {
        const uint64_t due = uint64_t(std::chrono::duration<double>(Clock::now() - t0).count() * FS);
        while (done < due && running) {
            const uint64_t before = head;
            const double at = seconds_now();
            if (!file_packet(at)) { file_at = 0; started = false; if (!file_packet(at)) fail("empty recording"); }
            done += head - before;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
}

std::vector<bool> Engine::Impl::dead_mics() const {
    std::vector<bool> dead(array.size());
    for (int c = 0; c < array.size(); c++) dead[c] = c < 208 && (bad_words[c / 16] >> (c % 16) & 1);
    return dead;
}

void Engine::Impl::copy_ring(uint64_t start, size_t len, int16_t* out) const {
    const size_t n = array.size();
    for (size_t i = 0; i < len;) {
        const size_t at = (start + i) % RING, part = std::min<size_t>(len - i, RING - at);
        memcpy(out + i * n, &ring[at * n], part * n * 2);
        i += part;
    }
}

// The maps and sources of one window at s.focus (>= 0), into r.
void Engine::Impl::map(const int16_t* window, Settings s, const std::vector<bool>& dead, Result& r) {
    beam->set(s);
    beam->process(window, dead, r);
    r.focus = s.focus;
}

// The window that ends `ago` seconds before the end of the frozen packets; gaps stay zero. Sets
// r.time and r.host_time to those of its first sample.
void Engine::Impl::frozen_map(const Chunks& past, double ago, Result& r, std::vector<int16_t>& window) const {
    const size_t n = array.size();
    uint64_t newest = 0;
    for (const auto& c : past) newest = std::max(newest, c->end);
    const uint64_t first = past.front()->at.front();
    const uint64_t back = uint64_t(std::max(ago, 0.0) * FS);
    // a whole window from what there is, ending where a packet ends
    uint64_t end = std::max(newest > back ? newest - back : 0, first + WINDOW), snapped = 0;
    auto each = [&](auto use) {
        for (const auto& c : past) {
            size_t pos = 0;
            for (uint64_t at : c->at) {
                PacketHeader h;
                memcpy(&h, &c->bytes[pos], sizeof h);
                use(at, h, &c->bytes[pos + sizeof h]);
                pos += packet_size(h);
            }
        }
    };
    each([&](uint64_t at, const PacketHeader& h, const uint8_t*) {
        if (at + h.records <= end) snapped = std::max(snapped, at + h.records);
    });
    if (snapped >= first + WINDOW) end = snapped;
    const uint64_t start = end > WINDOW ? end - WINDOW : 0;
    std::fill(window.begin(), window.end(), 0);
    each([&](uint64_t at, const PacketHeader& h, const uint8_t* samples) {
        const uint64_t lo = std::max(at, start), hi = std::min(at + h.records, start + WINDOW);
        if (lo >= hi) return;
        memcpy(&window[(lo - start) * n], samples + (lo - at) * 2 * n, (hi - lo) * 2 * n);
        if (at <= start) r.time = packet_time(h) + (start - at) * TICKS_PER_SAMPLE;
    });
}

void Engine::Impl::work_loop() {
    name_thread("wcam-beam", false);
    std::vector<int16_t> window(size_t(WINDOW) * array.size());
    uint64_t end = 0, number = 0, frozen_done = 0;
    Result r;
    std::deque<std::pair<std::vector<float>, std::vector<float>>> sweep;   // levels, functional
    size_t step = 0;
    float swept_lo = 0, swept_hi = 0;                                      // the band they are of
    std::vector<Slice> swept_without;
    while (running) {
        Settings s;
        std::vector<bool> dead;
        Chunks past;                     // not empty: a map of the frozen scene is due
        double ago = 0;
        bool reset;
        {
            std::unique_lock<std::mutex> lock(m);
            if (history.frozen) {
                if (frozen_done == freeze_request) {
                    cv.wait_for(lock, std::chrono::milliseconds(20));
                    continue;
                }
                frozen_done = freeze_request;
                past = history.past;
                ago = freeze_ago;
                if (cfg.realtime) end = 0;
                sweep.clear();
            }
        }
        const bool frozen = !past.empty();
        if (frozen) {
        } else if (cfg.realtime) {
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
                cv.wait(lock, [&] { return !running || taken == number || history.frozen; });
                if (history.frozen) continue;
            }
            if (!running) break;
            bool more = true;
            while (more && head < end + WINDOW) more = file_packet(0);
            if (!more) {
                std::lock_guard<std::mutex> lock(m);
                st.ended = true;
                cv.notify_all();
                break;
            }
            end += WINDOW;
        }
        if (frozen) frozen_map(past, ago, r, window);
        else {
            copy_ring(end - WINDOW, WINDOW, window.data());
            r.time = time0 + (end - WINDOW) * TICKS_PER_SAMPLE;
        }
        {
            std::lock_guard<std::mutex> lock(m);
            s = settings;
            reset = reset_check;
            reset_check = false;
            dead = dead_mics();
            r.host_time = timebase.known() ? timebase.host(double(r.time) / ARRAY_HZ) : 0;
        }
        r.frozen = frozen;
        const bool automatic = s.focus < 0;
        if (!automatic || s.band_lo != swept_lo || s.band_hi != swept_hi || !(s.exclude == swept_without)) sweep.clear();
        swept_lo = s.band_lo;
        swept_hi = s.band_hi;
        swept_without = s.exclude;
        if (frozen) s.learn = false;     // one moment, in which nothing turns
        if (reset) beam->reset_check();
        if (frozen) beam->forget();
        // live, the sweep's distances come one per map; a frozen window gets all of them at once
        const size_t passes = automatic && frozen ? std::size(SWEEP) : 1;
        double cpu = 0, gpu = 0, gpu_beam = 0, gmac = 0;
        for (size_t pass = 0; pass < passes; pass++) {
            if (automatic) s.focus = SWEEP[step++ % std::size(SWEEP)];
            map(window.data(), s, dead, r);
            cpu += r.cpu_s, gpu += r.gpu_s, gpu_beam += r.gpu_beam_s, gmac += r.gmac;
            if (automatic) {
                r.focus = -1;
                sweep.push_back({r.levels, r.functional});
                if (sweep.size() > std::size(SWEEP)) sweep.pop_front();
                for (const auto& [levels, functional] : sweep)
                    for (size_t i = 0; i < r.levels.size(); i++)
                        if (functional[i] > r.functional[i]) {
                            r.functional[i] = functional[i];
                            r.levels[i] = levels[i];
                        }
            }
        }
        r.cpu_s = cpu, r.gpu_s = gpu, r.gpu_beam_s = gpu_beam, r.gmac = gmac;
        std::vector<float> focus{s.focus};
        if (automatic) {
            focus.assign(std::begin(SWEEP), std::end(SWEEP));
            focus.insert(focus.begin(), 0);
        }
        const auto q0 = Clock::now();
        beam->find_sources(r, focus, window.data());
        r.cpu_s += std::chrono::duration<double>(Clock::now() - q0).count();
        r.number = ++number;
        if (frozen) sweep.clear();       // live maps start over
        {
            std::lock_guard<std::mutex> lock(m);
            latest = r;
        }
        cv.notify_all();
    }
}

bool Engine::Impl::audio_block() {
    const uint64_t h = head.load(std::memory_order_acquire), late = cfg.realtime ? LATE : 0;
    uint64_t dropped = 0;
    if (!audio_running) {
        audio_at = cfg.realtime && h > late + Listener::BLOCK ? h - late - Listener::BLOCK : 0;
        listener->reset();
        audio_running = true;
    } else if (cfg.realtime && h > audio_at + FS / 10) {       // fell behind: skip
        dropped = (h - late - Listener::BLOCK - audio_at) / Listener::STEP;
        audio_at = h - late - Listener::BLOCK;
        listener->reset();
    }
    if (h < audio_at + Listener::BLOCK + late) return false;
    Listen l;
    uint64_t version;
    {
        std::lock_guard<std::mutex> lock(am);
        l = wanted;
        version = want;
    }
    std::vector<bool> dead;
    {
        std::lock_guard<std::mutex> lock(m);
        dead = dead_mics();
        st.audio_dropped += dropped;
    }
    if (version != have || dead != audio_dead) {
        listener->set(l, dead);
        have = version;
        audio_dead = dead;
    }
    const size_t n = array.size();
    std::vector<int16_t> x(size_t(Listener::BEFORE + Listener::BLOCK) * n);
    const size_t before = std::min<uint64_t>(audio_at, Listener::BEFORE);    // zeros before sample 0
    copy_ring(audio_at - before, before + Listener::BLOCK, x.data() + (Listener::BEFORE - before) * n);
    std::vector<float> out;
    listener->process(x.data(), audio_at, out);
    double time = 0;
    {
        std::lock_guard<std::mutex> lock(m);
        const double t = (double(int64_t(time0.load())) + (double(audio_at) - Listener::DELAY) * TICKS_PER_SAMPLE) / ARRAY_HZ;
        if (timebase.known()) time = timebase.host(t);
    }
    audio_at += Listener::BLOCK;
    size_t over = 0;
    {
        std::lock_guard<std::mutex> lock(am);
        if (!listening) return true;
        queue_time = time - double(queue.size()) / AUDIO_RATE;
        queue.insert(queue.end(), out.begin(), out.end());
        if (queue.size() > AUDIO_MOST) {
            over = queue.size() - AUDIO_MOST;
            queue.erase(queue.begin(), queue.begin() + over);
            queue_time += double(over) / AUDIO_RATE;
        }
        heard = listener->heard();
    }
    acv.notify_all();
    if (over) {
        std::lock_guard<std::mutex> lock(m);
        st.audio_dropped += over;
    }
    return true;
}

void Engine::Impl::listen_loop() {
    name_thread("wcam-listen", false);
    while (running) {
        bool on;
        {
            std::lock_guard<std::mutex> lock(am);
            on = listening;
        }
        if (!on) audio_running = false;
        if (!on || !audio_block()) std::this_thread::sleep_for(std::chrono::milliseconds(on ? 1 : 10));
    }
}

Engine::Engine(const Config& c) : p(new Impl) {
    p->cfg = c;
    p->settings = c.settings;
    p->array = load_array(c.array_csv, c.mics);
    p->beam.reset(new Beamformer(p->array, c.settings, c.calibration));
    p->listener.reset(new Listener(p->array, c.calibration));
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
        if (c.usb) p->receiver = open_usb();
        else p->receiver.reset(new Network(c.port, c.fpga));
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
    if (p->receiver) p->source = guarded(&Impl::receive_loop);
    else if (p->cfg.realtime) p->source = guarded(&Impl::play_loop);
    p->worker = guarded(&Impl::work_loop);
    if (p->cfg.realtime) p->sound = guarded(&Impl::listen_loop);
}

void Engine::stop() {
    { std::lock_guard<std::mutex> lock(p->m); p->running = false; }
    p->cv.notify_all();
    if (p->source.joinable()) p->source.join();
    if (p->worker.joinable()) p->worker.join();
    if (p->sound.joinable()) p->sound.join();
}

void Engine::configure(const Settings& s) {
    std::lock_guard<std::mutex> lock(p->m);
    // what the check has collected belongs to the old band and focus
    if (s.check && (!p->settings.check || s.band_lo != p->settings.band_lo || s.focus != p->settings.focus))
        p->reset_check = true;
    p->settings = s;
    p->history.trim(p->keep());
    p->freeze_request++;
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
    s.frozen = p->history.frozen;
    const Chunks& past = p->history.past;
    if (!past.empty()) s.history = double(past.back()->end - past.front()->at.front()) / FS;
    return s;
}

void Engine::record(double seconds, double before) {
    std::lock_guard<std::mutex> lock(p->m);
    const int per_packet = (723 - 13) / p->array.size();
    p->history.record(size_t(seconds * FS / per_packet), uint64_t(before * FS), p->keep());
}

bool Engine::recording() const {
    std::lock_guard<std::mutex> lock(p->m);
    return p->history.tape_left > 0;
}

size_t Engine::save(const std::string& path) {
    Chunks tape;                             // written without the lock: reception goes on
    {
        std::lock_guard<std::mutex> lock(p->m);
        p->history.tape_left = 0;
        p->history.seal(p->keep());
        tape = p->history.tape;
    }
    std::ofstream f(path, std::ios::binary);
    size_t packets = 0;
    for (const auto& c : tape) {
        f.write(reinterpret_cast<const char*>(c->bytes.data()), std::streamsize(c->bytes.size()));
        packets += c->at.size();
    }
    f.flush();
    if (!f) fail("cannot write " + path);
    return packets;
}

void Engine::freeze(double ago) {
    std::lock_guard<std::mutex> lock(p->m);
    if (!p->history.frozen) p->history.seal(p->keep());
    const Chunks& past = p->history.past;
    if (past.empty() || past.back()->end - past.front()->at.front() < WINDOW)
        fail("nothing to freeze: set Settings::history and let it fill");
    p->history.frozen = true;
    p->freeze_ago = ago;
    p->freeze_request++;
    p->cv.notify_all();
}

void Engine::unfreeze() {
    std::lock_guard<std::mutex> lock(p->m);
    if (!p->history.frozen) return;
    p->history.trim(0);
    p->history.frozen = false;
}

void Engine::listen(const Listen& l) {
    std::lock_guard<std::mutex> lock(p->am);
    p->wanted = l;
    p->want++;
    p->listening = true;
}

void Engine::stop_listening() {
    std::lock_guard<std::mutex> lock(p->am);
    p->listening = false;
    p->queue.clear();
}

size_t Engine::audio(float* out, size_t max, int timeout_ms, double* host_time) {
    if (!p->cfg.realtime)
        while (true) {
            {
                std::lock_guard<std::mutex> lock(p->am);
                if (!p->listening || !p->queue.empty()) break;
            }
            if (p->audio_block()) continue;
            if (!p->file_packet(0)) {
                std::lock_guard<std::mutex> lock(p->m);
                p->st.ended = true;
                break;
            }
        }
    std::unique_lock<std::mutex> lock(p->am);
    p->acv.wait_for(lock, std::chrono::milliseconds(p->cfg.realtime ? timeout_ms : 0),
                    [&] { return !p->queue.empty(); });
    const size_t n = std::min(max, p->queue.size());
    if (host_time) *host_time = p->queue_time;
    std::copy(p->queue.begin(), p->queue.begin() + n, out);
    p->queue.erase(p->queue.begin(), p->queue.begin() + n);
    p->queue_time += double(n) / AUDIO_RATE;
    return n;
}

Heard Engine::heard() const {
    std::lock_guard<std::mutex> lock(p->am);
    return p->heard;
}

std::vector<std::string> Engine::devices() { return Vk::list(); }

