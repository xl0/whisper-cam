// SPDX-License-Identifier: MIT
#include "ui.h"
#include "qr.h"
#include <algorithm>
#include <cmath>

namespace ui {

namespace {

// The codes of docs/controls-board.md 4: side keys F13..F22, bottom Shift+F13..F17, knobs
// Ctrl+F13..F18, trigger Ctrl+F19, F20; the stick is the arrows, its select key Enter.
struct KeyInfo { const char* name; Code code; };
constexpr int F13 = 183;             // KEY_F13; F14.. follow
constexpr KeyInfo KEYS[NKEYS] = {
    {"L1", {F13}}, {"L2", {F13 + 1}}, {"L3", {F13 + 2}}, {"L4", {F13 + 3}}, {"L5", {F13 + 4}},
    {"R1", {F13 + 5}}, {"R2", {F13 + 6}}, {"R3", {F13 + 7}}, {"R4", {F13 + 8}}, {"R5", {F13 + 9}},
    {"B1", {F13, true}}, {"B2", {F13 + 1, true}}, {"B3", {F13 + 2, true}}, {"B4", {F13 + 3, true}},
    {"B5", {F13 + 4, true}},
    {"KL-", {F13, false, true}}, {"KL+", {F13 + 1, false, true}}, {"KL", {F13 + 2, false, true}},
    {"KR-", {F13 + 3, false, true}}, {"KR+", {F13 + 4, false, true}}, {"KR", {F13 + 5, false, true}},
    {"T1", {F13 + 6, false, true}}, {"T2", {F13 + 7, false, true}},
    {"TU", {103}}, {"TD", {108}}, {"TL", {105}}, {"TR", {106}}, {"TP", {28}},
};

struct Scene { const char* name; double lo, hi; };
// The bands are placeholders until tried on real leaks and discharges.
constexpr Scene SCENES[] = {
    {"FULL", 2000, 100000}, {"LEAK", 20000, 30000}, {"DISCHARGE", 30000, 50000}, {"MACHINE", 5000, 20000},
};
constexpr double LOWEST = 2000, HIGHEST = 100000;
constexpr double WIDTHS[] = {2000, 5000, 10000, 20000, 40000, HIGHEST - LOWEST};

const std::vector<std::string>& focus_steps() {
    static const std::vector<std::string> s = {"auto", "0.3", "0.4", "0.5", "0.7", "1", "1.5", "2", "3", "5", "0"};
    return s;
}
std::vector<std::string> numbers(int from, int to, int step) {
    std::vector<std::string> v;
    for (int i = from; i <= to; i += step) v.push_back(std::to_string(i));
    return v;
}
struct Choice { const char* key; const char* title; std::vector<std::string> values; };
const std::vector<Choice>& choices() {
    static const std::vector<Choice> c = [] {
        std::vector<std::string> floor = numbers(-100, -20, 2);
        floor.insert(floor.begin(), "off");
        return std::vector<Choice>{
            {"hand", "HAND ON THE GRIP", {"right", "left"}},
            {"map", "MAP", {"sharp", "level"}},
            {"view", "OVERLAY", {"0", "1", "2"}},
            {"range", "MAP RANGE", numbers(3, 30, 1)},
            {"floor", "MIN LEVEL", floor},
            {"focus", "FOCUS", focus_steps()},
            {"volume", "VOLUME", numbers(0, 10, 1)},
            {"raw", "RAW AUDIO WITH CAPTURE", {"off", "on"}},
            {"check", "MICROPHONE SELF-CHECK", {"off", "on"}},
            {"bright", "BRIGHTNESS", numbers(20, 100, 20)},
            {"phone", "PHONE ACCESS", {"off", "on"}},
        };
    }();
    return c;
}
const Choice& choice(const std::string& key) {
    for (const auto& c : choices())
        if (key == c.key) return c;
    std::abort();
}

const char* const PHRASES[] = {"leak", "at flange", "at thread", "at valve", "at hose", "discharge",
                               "bearing noise", "tag fitted", "checked, ok"};
const std::string LETTERS = "abcdefghijklmnopqrstuvwxyz0123456789-.,/#";

std::string value_text(const std::string& key, const std::string& v) {
    if (key == "focus") return v == "auto" ? "AUTO" : v == "0" ? "FAR" : v + " m";
    if (key == "range") return v + " dB";
    if (key == "floor") return v == "off" ? "OFF" : v + " dB";
    if (key == "view") return v == "0" ? "ALL" : v == "1" ? "MARKS" : "PICTURE";
    if (key == "bright") return v + " %";
    std::string s = v;
    std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) { return char(std::toupper(c)); });
    return s;
}
std::string khz(double hz) {
    char b[24];
    std::snprintf(b, sizeof b, hz < 10000 ? "%.1f" : "%.0f", hz / 1000);
    return b;
}
std::string clock_text(double seconds) {
    const int s = int(seconds);
    char b[24];
    std::snprintf(b, sizeof b, "%d:%02d", s / 60, s % 60);
    return b;
}
std::string band_text(double lo, double hi) {
    return hi - lo >= HIGHEST - LOWEST ? "BAND FULL" : "BAND " + khz(lo) + "-" + khz(hi) + " kHz";
}
bool parse_source(const std::string& word, Source& s) {      // id,ux,uy,level,focus,doubt,outside,echo_of
    int outside = 0;
    if (std::sscanf(word.c_str(), "%d,%f,%f,%f,%f,%f,%d,%d", &s.id, &s.ux, &s.uy, &s.level_db, &s.focus, &s.doubt,
                    &outside, &s.echo_of) != 8)
        return false;
    s.outside = outside;
    return true;
}
// The distance of a source (app/README.md, "sources"): itself where 1/distance is known to a third,
// else what it is at least, if that is a metre or more, else nothing.
std::string distance_text(const Source& x) {
    const float w = x.focus > 0 ? 1 / x.focus : 0;
    if (w > 0 && 3 * x.doubt <= w) return "  ~" + fmt(x.focus < 10 ? x.focus : std::round(x.focus), 2) + " m";
    const float least = std::floor(1 / (w + x.doubt));
    return least >= 1 ? "  >" + fmt(least) + " m" : "";
}
// A source as it is marked on the picture.
Marker marker(const Source& x, bool selected) {
    std::string text = fmt(std::round(x.level_db)) + " dB";
    text += distance_text(x);
    if (x.outside) text = "OUT " + text;
    if (x.echo_of >= 0) text += "  ECHO?";
    Marker k{x.id, x.ux, x.uy, text, selected, x.echo_of >= 0, x.outside};
    k.in = project(k.ux, k.uy, k.x, k.y);
    const int edge = selected ? 36 : 28;                          // room for the ring and the number
    k.x = std::clamp(k.x, float(PICTURE.x + edge), float(PICTURE.x + PICTURE.w - edge));
    k.y = std::clamp(k.y, float(PICTURE.y + edge), float(PICTURE.y + PICTURE.h - edge));
    return k;
}
// A code as large as whole pixels a module allow, in the middle of its box.
QrPanel code_panel(const std::string& title, const std::string& text, Rect box, std::vector<std::string> lines) {
    QrPanel p{title, box, {}, std::move(lines)};
    const Qr qr = qr_encode(text);
    if (!qr.size) return p;
    const int m = box.w / (qr.size + 8), side = m * (qr.size + 8);        // 4 modules of quiet zone
    p.light = {box.x + (box.w - side) / 2, box.y + (box.h - side) / 2, side, side};
    for (int y = 0; y < qr.size; y++)
        for (int x = 0, from = 0; x <= qr.size; x++) {
            if (x < qr.size && qr.dark[y * qr.size + x]) continue;
            if (x > from) p.dark.push_back({p.light.x + (4 + from) * m, p.light.y + (4 + y) * m, (x - from) * m, m});
            from = x + 1;
        }
    return p;
}
// In a "WIFI:" code, the characters that part its fields are escaped.
std::string wifi_word(const std::string& s) {
    std::string o;
    for (char c : s) {
        if (std::strchr("\\;,:\"", c)) o += '\\';
        o += c;
    }
    return o;
}
std::vector<float> floats(const std::string& blob) {
    std::vector<float> v(blob.size() / sizeof(float));
    if (!v.empty()) std::memcpy(v.data(), blob.data(), v.size() * sizeof(float));
    return v;
}
Grid grid(const Msg& msg, size_t at) {       // nx ny span_x span_y threshold at words[at]; levels, sharp
    Grid g;
    g.nx = int(msg.num(at)), g.ny = int(msg.num(at + 1));
    g.span_x = float(msg.num(at + 2)), g.span_y = float(msg.num(at + 3));
    g.threshold = float(msg.num(at + 4));
    const std::vector<float> v = floats(msg.blob);
    const size_t n = size_t(g.nx) * g.ny;
    if (v.size() != 2 * n) return Grid();
    g.levels.assign(v.begin(), v.begin() + n);
    g.sharp.assign(v.begin() + n, v.end());
    return g;
}

}

const char* key_name(Key k) { return KEYS[k].name; }
int key_from_name(const std::string& name) {
    for (int k = 0; k < NKEYS; k++)
        if (name == KEYS[k].name) return k;
    return -1;
}
Code key_code(Key k) { return KEYS[k].code; }
int key_from_code(Code c) {
    for (int k = 0; k < NKEYS; k++) {
        const Code& x = KEYS[k].code;
        if (c.evdev == x.evdev && c.shift == x.shift && c.ctrl == x.ctrl) return k;
    }
    return -1;
}
const char* page_name(Page p) {
    constexpr const char* n[] = {"LIVE", "SETUP", "GALLERY", "DELETE?", "NOTE"};
    return n[int(p)];
}

// L: the free hand's column, what is done. R: what is looked at. B: pages, band, and the way back (B3).
const std::vector<Bind>& bindings(Page p) {
    using A = Act;
    static const std::vector<Bind> live = {
        {L1, A::freeze, "FREEZE"}, {L2, A::capture, "CAPTURE"}, {L3, A::note, "NOTE"}, {L4, A::rec, "REC"},
        {L5, A::listen, "LISTEN"},
        {R1, A::scene, "SCENE"}, {R2, A::focus, "FOCUS"}, {R3, A::floor, "MIN LEVEL"},
        {R4, A::volume, "VOLUME"}, {R5, A::view, "OVERLAY"},
        {B1, A::gallery, "GALLERY"}, {B2, A::narrow, "NARROW"}, {B3, A::live, "LIVE"}, {B4, A::widen, "WIDEN"},
        {B5, A::setup, "SETUP"},
        {KL_CCW, A::band_down, "band -"}, {KL_CW, A::band_up, "band +"},
        {KL_PUSH, A::band_width, "centre/width; hold: full", A::band_full},
        {KR_CCW, A::value_down, "value -"}, {KR_CW, A::value_up, "value +"}, {KR_PUSH, A::value_reset, "reset"},
        {T1, A::freeze, "freeze", A::capture}, {T2, A::capture, "capture"},
        {TU, A::widen, "wider", A::none, true}, {TD, A::narrow, "narrower", A::none, true},
        {TL, A::source_prev, "source left"}, {TR, A::source_next, "source right"}, {TP, A::listen, "listen"},
    };
    static const std::vector<Bind> setup = {
        {B3, A::live, "LIVE"},
        {KL_CCW, A::row_up, "row up"}, {KL_CW, A::row_down, "row down"}, {KL_PUSH, A::change_up, "next value"},
        {KR_CCW, A::change_down, "value -"}, {KR_CW, A::change_up, "value +"}, {KR_PUSH, A::value_reset, "default"},
        {T1, A::leave, "live"},
        {TU, A::row_up, "row up", A::none, true}, {TD, A::row_down, "row down", A::none, true},
        {TL, A::change_down, "value -", A::none, true}, {TR, A::change_up, "value +", A::none, true},
        {TP, A::change_up, "next value"},
    };
    static const std::vector<Bind> gallery = {
        {L1, A::play, "PLAY"}, {L3, A::note, "NOTE"}, {R1, A::export_item, "EXPORT"}, {R4, A::del, "DELETE"},
        {B3, A::live, "LIVE"},
        {TL, A::step_back, "1 s back", A::none, true}, {TR, A::step_on, "1 s on", A::none, true},
        {KL_CCW, A::item_prev, "older"}, {KL_CW, A::item_next, "newer"}, {KL_PUSH, A::note, "note"},
        {KR_CCW, A::value_down, "range -"}, {KR_CW, A::value_up, "range +"}, {KR_PUSH, A::value_reset, "reset"},
        {T1, A::leave, "live"},
        {TU, A::item_prev, "older", A::none, true}, {TD, A::item_next, "newer", A::none, true},
        {TP, A::item_ok, "note; a clip: play, pause"},
    };
    static const std::vector<Bind> confirm = {
        {R3, A::confirm_del, "YES, DELETE"}, {B3, A::keep, "KEEP"},
        {TL, A::keep, "keep"}, {T1, A::leave, "live"},
    };
    static const std::vector<Bind> note = {
        {L1, A::spell, "SPELL"}, {L2, A::erase, "DELETE CHAR", A::none, true}, {L3, A::done, "DONE"},
        {L4, A::space, "SPACE"}, {B3, A::cancel, "CANCEL"},
        {KL_CCW, A::wheel_prev, "previous"}, {KL_CW, A::wheel_next, "next"}, {KL_PUSH, A::add, "add"},
        {KR_PUSH, A::done, "done"},
        {T1, A::done, "done, live"},
        {TU, A::wheel_prev, "previous", A::none, true}, {TD, A::wheel_next, "next", A::none, true},
        {TL, A::erase, "delete", A::none, true}, {TR, A::space, "space"}, {TP, A::add, "add"},
    };
    switch (p) {
    case Page::live: return live;
    case Page::setup: return setup;
    case Page::gallery: return gallery;
    case Page::confirm: return confirm;
    default: return note;
    }
}

Rect soft_rect(Key k) {
    constexpr int SIDE_Y[5] = {103, 251, 400, 549, 697}, BOTTOM_X[5] = {194, 417, 640, 863, 1086};
    if (k >= B1) return {BOTTOM_X[k - B1] - 100, HINTS.y + HINTS.h + 4, 200, HEIGHT - HINTS.y - HINTS.h - 4};
    return {k >= R1 ? PICTURE.x + PICTURE.w : 0, SIDE_Y[k % 5] - 48, 150, 96};
}
Rect knob_rect(int column) { return {column ? WIDTH - 94 : 0, 750, 94, 50}; }
Rect row_rect(Page p, int i) {
    if (p == Page::setup) return {PICTURE.x + 100, 116 + 42 * i, PICTURE.w - 200, 40};
    if (p == Page::note) return {WIDTH / 2 - 300, 154 + 40 * i, 600, 38};
    return {PICTURE.x, SPECTRUM.y + 21 + 26 * i, PICTURE.w, 25};           // gallery: under the clip's bar
}

// A pinhole camera on the array's axis: no lens model, no parallax yet.
static float focal() { return PICTURE.w / 2 / std::tan(HFOV_DEG / 2 * 3.14159265f / 180); }
bool project(float ux, float uy, float& x, float& y) {
    const float uz = std::sqrt(std::max(1 - ux * ux - uy * uy, 1e-4f));
    x = PICTURE.x + PICTURE.w / 2.f + focal() * ux / uz;
    y = PICTURE.y + PICTURE.h / 2.f - focal() * uy / uz;
    return x >= PICTURE.x && x < PICTURE.x + PICTURE.w && y >= PICTURE.y && y < PICTURE.y + PICTURE.h;
}
void unproject(float x, float y, float& ux, float& uy) {
    const float a = (x - PICTURE.x - PICTURE.w / 2.f) / focal(), b = (PICTURE.y + PICTURE.h / 2.f - y) / focal();
    const float n = std::sqrt(1 + a * a + b * b);
    ux = a / n, uy = b / n;
}

std::vector<uint8_t> map_image(const Screen& s, const Model& m, int w, int h) {
    const bool live = s.page == Page::live;
    const Grid& g = live ? m.map : m.preview_map;
    if (!s.map || g.nx < 2 || g.ny < 2) return {};
    const std::vector<float>& map = m.settings.at("map") == "level" ? g.levels : g.sharp;
    auto db = [](float x) { return 10 * std::log10(x + 1e-20f); };
    float top = db(*std::max_element(map.begin(), map.end()));
    if (live)
        for (const auto& x : m.sources)
            if (x.outside) top = std::max(top, x.level_db);
    const float low = top - s.range_db;
    std::vector<uint8_t> rgba(size_t(w) * h * 4, 0);
    for (int j = 0; j < h; j++)
        for (int i = 0; i < w; i++) {
            float ux, uy;
            unproject(PICTURE.x + (i + 0.5f) * PICTURE.w / w, PICTURE.y + (j + 0.5f) * PICTURE.h / h, ux, uy);
            const float fx = (ux / g.span_x + 1) / 2 * (g.nx - 1), fy = (uy / g.span_y + 1) / 2 * (g.ny - 1);
            if (!(fx >= 0 && fy >= 0 && fx <= g.nx - 1 && fy <= g.ny - 1)) continue;
            const int x0 = std::min(int(fx), g.nx - 2), y0 = std::min(int(fy), g.ny - 2);
            const float a = fx - x0, b = fy - y0;
            auto at = [&](const std::vector<float>& v) {
                const float* p = &v[size_t(y0) * g.nx + x0];
                return (p[0] * (1 - a) + p[1] * a) * (1 - b) + (p[g.nx] * (1 - a) + p[g.nx + 1] * a) * b;
            };
            const float level = at(g.levels), v = db(at(map));
            if (v <= low || level <= g.threshold || db(level) < s.floor_db) continue;
            constexpr float STOPS[5][3] = {{16, 48, 160}, {0, 176, 208}, {240, 224, 32}, {240, 48, 16}, {255, 255, 255}};
            const float t = std::clamp((v - low) / s.range_db, 0.f, 1.f) * 4;
            const int k = std::min(int(t), 3);
            uint8_t* px = &rgba[(size_t(j) * w + i) * 4];
            for (int c = 0; c < 3; c++) px[c] = uint8_t(STOPS[k][c] + (STOPS[k + 1][c] - STOPS[k][c]) * (t - k));
            px[3] = uint8_t(std::min((v - low) / 3, 1.f) * 180);
        }
    return rgba;
}

Key Ui::mirrored(Key k) const {
    if (setting_text("hand") != "left") return k;
    if (k <= L5) return Key(k + 5);
    if (k <= R5) return Key(k - 5);
    if (k >= KL_CCW && k <= KL_PUSH) return Key(k + 3);
    if (k >= KR_CCW && k <= KR_PUSH) return Key(k - 3);
    return k;
}
const Bind* Ui::bound(Key k) const {
    const Key logical = mirrored(k);
    for (const auto& b : bindings(page_))
        if (b.k == logical) return &b;
    return nullptr;
}
bool Ui::enabled(Act a) const {
    switch (a) {
    case Act::note: return page_ == Page::live ? !last_saved.empty() : !m.items.empty();
    case Act::del: case Act::export_item: case Act::item_prev: case Act::item_next: return !m.items.empty();
    case Act::none: return false;
    case Act::widen: return setting("band_hi") - setting("band_lo") < HIGHEST - LOWEST;
    case Act::narrow: return setting("band_hi") - setting("band_lo") > WIDTHS[0];
    case Act::live: return page_ != Page::live || frozen;       // dark while there is nothing to leave
    // only the service can do these: without one the label must not promise them
    case Act::freeze: case Act::capture: case Act::rec: case Act::listen: case Act::done: return !m.state.empty();
    case Act::play: case Act::step_back: case Act::step_on:
        return current_item() && current_item()->id == m.clip && m.clip_len > 0;
    default: return true;
    }
}

void Ui::key(Key k, bool down, double t) {
    now = t;
    auto it = held.find(k);
    if (down) {
        if (it != held.end()) return;            // the keyboard's own repeat
        send({"click", fmt_time(t)});            // keys click in ultrasound: the service holds the map
        const Bind* b = bound(k);
        held[k] = {b, t, t + REPEAT_AFTER, false};
        if (k == T2) {                           // the second stage: the moment is the first's
            auto first = held.find(T1);
            if (first != held.end()) {
                if (first->second.done) return;
                first->second.done = true;
                if (b && enabled(b->act)) act(b->act, first->second.since);
                return;
            }
        }
        if (b && b->held == Act::none && enabled(b->act)) {
            held[k].done = true;
            act(b->act, t);
        }
    } else {
        if (it == held.end()) return;
        send({"click", fmt_time(t)});
        const Down d = it->second;
        held.erase(it);
        if (d.bind && d.bind->held != Act::none && !d.done && enabled(d.bind->act)) act(d.bind->act, d.since);
    }
}

void Ui::tick(double t) {
    now = t;
    for (auto& [k, d] : held) {
        if (!d.bind) continue;
        if (d.bind->held != Act::none && !d.done && t - d.since >= LONG_PRESS) {
            d.done = true;
            act(d.bind->held, d.since);
        } else if (d.bind->repeats && t >= d.next && d.bind == bound(Key(k))) {
            d.next = t + REPEAT_EVERY;
            act(d.bind->act, t);
        }
    }
    if (knob != Act::none && t > knob_until) knob = Act::none;
    if (!still_id.empty() && t - still_since > 10) {          // the capture has gone, or the service is stuck
        still_id.clear();
        still_files.clear();
        fetch_still();
    }
}

double Ui::setting(const std::string& key) const { return std::strtod(setting_text(key).c_str(), nullptr); }
void Ui::set(const std::string& key, const std::string& value) {
    if (m.settings[key] == value) return;
    m.settings[key] = value;
    send({"set", key, value});
}
void Ui::band(double lo, double hi) {
    const double w = std::min(hi - lo, HIGHEST - LOWEST);
    lo = std::clamp(lo, LOWEST, HIGHEST - w);
    set("band_lo", fmt(std::round(lo / 100) * 100));
    set("band_hi", fmt(std::round((lo + w) / 100) * 100));
}
static std::string step(const std::vector<std::string>& v, const std::string& now, int dir, bool wrap) {
    int i = int(std::find(v.begin(), v.end(), now) - v.begin());
    const int n = int(v.size());
    if (i == n) i = 0;
    i = wrap ? (i + dir + n) % n : std::clamp(i + dir, 0, n - 1);
    return v[i];
}
void Ui::turn(int dir) {
    const char* key = knob == Act::focus ? "focus" : knob == Act::floor ? "floor"
                    : knob == Act::volume ? "volume" : "range";
    set(key, step(choice(key).values, setting_text(key), dir, false));
    knob_until = now + KNOB_BORROWED;
}
void Ui::change_row(int dir) {
    const Choice& c = choices()[row];
    set(c.key, step(c.values, setting_text(c.key), dir, true));
}
void Ui::select() {
    int best = 0;
    bool there = false;
    const Source* loudest = nullptr;
    for (const auto& s : m.sources) {
        there |= s.id == chosen;
        if (!loudest || (loudest->outside && !s.outside) || (loudest->outside == s.outside && s.level_db > loudest->level_db))
            loudest = &s;
    }
    if (!there) chosen = 0;
    best = chosen ? chosen : loudest ? loudest->id : 0;
    if (best == selected_) return;
    selected_ = best;
    m.beam.db.clear();                               // it is of the last one
    send({"select", std::to_string(best)});
}
const Item* Ui::current_item() const {
    return m.items.empty() ? nullptr : &m.items[std::clamp(item, 0, int(m.items.size()) - 1)];
}
void Ui::play(double pos, bool run) {
    if (!current_item()) return;
    m.clip_pos = std::clamp(pos, 0.0, m.clip_len);      // ahead of the service's answer: a held key counts on
    m.clip_run = run;
    send({"play", current_item()->id, fmt(m.clip_pos), run ? "1" : "0"});
}
void Ui::show_item() {
    looking = false;
    m.still.clear();
    m.clip.clear();
    m.clip_len = 0;
    m.clip_sources.clear();
    if (item < int(m.items.size())) send({"show", m.items[item].id});
}
void Ui::note_add() {
    if (spelling)
        entry += LETTERS[wheel];
    else
        entry += (entry.empty() || entry.back() == ' ' ? "" : " ") + phrases()[wheel % phrases().size()];
}
bool Ui::exporting() const {          // the capture at hand is on its way to the drive
    const auto it = m.state.find("export");
    return current_item() && it != m.state.end() && it->second.rfind(current_item()->id + ":", 0) == 0;
}
const std::vector<std::string>& Ui::phrases() const {
    static const std::vector<std::string> built_in(std::begin(PHRASES), std::end(PHRASES));
    return m.phrases.empty() ? built_in : m.phrases;
}
void Ui::go(Page p) {
    const Page from = page_;
    if (from == Page::gallery && p != from && !m.clip.empty()) {       // nothing plays on unseen
        send({"play", "", "0", "0"});
        m.clip_run = false;
    }
    page_ = p;
    knob = Act::none;
    width_mode = false;
    if (p == Page::gallery && from != Page::confirm && from != Page::note) {
        item = 1 << 30;                     // the newest, once the list is here
        send({"items"});
    }
}

void Ui::act(Act a, double pressed) {
    const double t = now;
    const double lo = setting("band_lo"), hi = setting("band_hi"), mid = (lo + hi) / 2, width = hi - lo;
    switch (a) {
    case Act::freeze:
        frozen = !frozen;
        if (frozen) send({"freeze", fmt_time(pressed)});
        else send({"unfreeze"});
        break;
    case Act::capture: send({"capture", fmt_time(pressed)}); break;
    case Act::note: {
        if (page_ == Page::gallery) {
            item = std::min(item, int(m.items.size()) - 1);
            note_id = m.items[item].id;
            entry = m.items[item].note;
        } else {
            note_id = last_saved;
            entry.clear();
            for (const auto& i : m.items)
                if (i.id == note_id) entry = i.note;
        }
        note_from = page_;
        spelling = false;
        wheel = 0;
        go(Page::note);
        break;
    }
    case Act::rec:
        recording = !recording;
        send({"rec", recording ? "1" : "0"});
        break;
    case Act::listen:
        listening = !listening;
        send({"audio", listening ? "1" : "0"});
        break;
    case Act::gallery: go(Page::gallery); break;
    case Act::setup: row = 0; go(Page::setup); break;
    case Act::leave: go(Page::live); break;
    case Act::live:
        if (page_ != Page::live) go(Page::live);
        else act(Act::freeze, pressed);                      // on the live page: out of a frozen picture
        break;
    case Act::scene: {
        size_t next = 0;
        for (size_t i = 0; i < std::size(SCENES); i++)
            if (lo == SCENES[i].lo && hi == SCENES[i].hi) next = (i + 1) % std::size(SCENES);
        band(SCENES[next].lo, SCENES[next].hi);
        break;
    }
    case Act::focus: case Act::floor: case Act::volume:
        knob = knob == a ? Act::none : a;
        knob_until = t + KNOB_BORROWED;
        break;
    case Act::view: set("view", step(choice("view").values, setting_text("view"), 1, true)); break;
    case Act::band_down: case Act::band_up: {
        const int dir = a == Act::band_up ? 1 : -1;
        if (width_mode) act(dir > 0 ? Act::widen : Act::narrow, pressed);
        else if (width >= HIGHEST - LOWEST) band(20000, 40000);       // full: make a window first
        else {
            const double c = mid * std::pow(2.0, dir / 6.0);
            band(c - width / 2, c + width / 2);
        }
        break;
    }
    case Act::band_width: width_mode = !width_mode; break;
    case Act::band_full: width_mode = false; band(LOWEST, HIGHEST); break;
    case Act::narrow: case Act::widen: {
        double w = width, centre = mid;
        if (a == Act::widen) {
            for (double x : WIDTHS)
                if (x > width + 1) { w = x; break; }
        } else {
            for (double x : WIDTHS)
                if (x < width - 1) w = x;
            // onto the sound: the middle of what lies within 10 dB of the strongest bin in the band, of the
            // selected source (or of the array)
            const Spectrum& s = m.beam.db.empty() ? m.all : m.beam;
            auto in_band = [&](size_t i) { const double f = s.bin0 + i * s.bin; return f >= lo && f <= hi; };
            size_t peak = s.db.size();
            for (size_t i = 0; i < s.db.size(); i++)
                if (in_band(i) && (peak == s.db.size() || s.db[i] > s.db[peak])) peak = i;
            if (peak < s.db.size()) {
                size_t a = peak, b = peak;
                while (a > 0 && in_band(a - 1) && s.db[a - 1] > s.db[peak] - 10) a--;
                while (b + 1 < s.db.size() && in_band(b + 1) && s.db[b + 1] > s.db[peak] - 10) b++;
                centre = s.bin0 + (a + b) / 2.0 * s.bin;
            }
            centre = std::clamp(centre, lo + w / 2, std::max(lo + w / 2, hi - w / 2));
        }
        if (w != width) band(centre - w / 2, centre + w / 2);
        break;
    }
    case Act::value_down: case Act::value_up:
        looking |= page_ == Page::gallery;
        turn(a == Act::value_up ? 1 : -1);
        break;
    case Act::value_reset: {
        const char* key = page_ == Page::setup ? choices()[row].key
                        : knob == Act::focus ? "focus" : knob == Act::floor ? "floor"
                        : knob == Act::volume ? "volume" : "range";
        set(key, default_settings().at(key));
        knob = Act::none;
        looking = false;
        break;
    }
    case Act::source_prev: case Act::source_next: {
        if (m.sources.empty()) break;
        std::vector<Source> s = m.sources;                  // left to right, as they are seen
        std::sort(s.begin(), s.end(), [](const Source& x, const Source& y) { return x.ux < y.ux; });
        int i = 0;
        for (size_t j = 0; j < s.size(); j++)
            if (s[j].id == selected_) i = int(j);
        chosen = s[(i + (a == Act::source_next ? 1 : s.size() - 1)) % s.size()].id;
        select();
        break;
    }
    case Act::row_up: row = std::max(row - 1, 0); break;
    case Act::row_down: row = std::min(row + 1, int(choices().size()) - 1); break;
    case Act::change_down: change_row(-1); break;
    case Act::change_up: change_row(1); break;
    case Act::item_prev: case Act::item_next: {
        const int to = std::clamp(item + (a == Act::item_next ? 1 : -1), 0, int(m.items.size()) - 1);
        if (to != item) item = to, show_item();
        break;
    }
    case Act::del: go(Page::confirm); break;
    case Act::confirm_del:
        if (item < int(m.items.size())) send({"delete", m.items[item].id});
        if (item < int(m.items.size()) && m.items[item].id == last_saved) last_saved.clear();
        go(Page::gallery);
        send({"items"});
        break;
    case Act::keep: go(Page::gallery); break;
    case Act::export_item:
        if (exporting()) send({"export_stop"});
        else if (current_item()) send({"export", current_item()->id});
        break;
    case Act::spell: spelling = !spelling; wheel = 0; break;
    case Act::erase:                                        // a whole UTF-8 character
        while (!entry.empty() && (entry.back() & 0xc0) == 0x80) entry.pop_back();
        if (!entry.empty()) entry.pop_back();
        break;
    case Act::play:
        if (m.clip_run) play(m.clip_pos, false);
        else play(m.clip_pos >= m.clip_len - 0.05 ? 0 : m.clip_pos, true);
        break;
    case Act::step_back: play(m.clip_pos - 1, m.clip_run); break;
    case Act::step_on: play(m.clip_pos + 1, m.clip_run); break;
    case Act::item_ok:
        if (enabled(Act::play)) act(Act::play, pressed);
        else if (enabled(Act::note)) act(Act::note, pressed);
        break;
    case Act::space: entry += ' '; break;
    case Act::done: {
        send({"note", note_id, entry});
        for (auto& i : m.items)
            if (i.id == note_id) i.note = entry;
        const bool trigger = held.count(T1);
        go(trigger ? Page::live : note_from);
        break;
    }
    case Act::cancel: go(note_from); break;
    case Act::wheel_prev: case Act::wheel_next: {
        const int n = spelling ? int(LETTERS.size()) : int(phrases().size());
        wheel = (wheel % n + (a == Act::wheel_next ? 1 : n - 1)) % n;
        break;
    }
    case Act::add: note_add(); break;
    default: break;
    }
}

void Ui::message(const Msg& msg, double t) {
    now = t;
    const std::string& v = msg.verb();
    if (v == "set") {
        if (m.settings.count(msg.str(1))) m.settings[msg.str(1)] = msg.str(2);
    } else if (v == "state") {
        m.state.clear();
        for (size_t i = 1; i < msg.words.size(); i++) {
            const size_t eq = msg.words[i].find('=');
            if (eq != std::string::npos) m.state[msg.words[i].substr(0, eq)] = msg.words[i].substr(eq + 1);
        }
        m.state_time = t;
        frozen = m.state["frozen"] == "1";
        recording = m.state.count("rec") && m.state["rec"] != "-1";
        listening = m.state["audio"] == "1";
    } else if (v == "map") {                        // number time frozen nx ny span_x span_y threshold
        m.map = grid(msg, 4);
        m.map_serial++;
        // how far the newest frame is ahead of the middle of this map's 40 ms
        if (msg.str(3) != "1" && !frames.empty())
            lag += 0.3 * (std::clamp(frames.back().first - msg.num(2) - 0.02, 0.0, 0.3) - lag);
    } else if (v == "sources") {                    // then id,ux,uy,level,focus,doubt,outside,echo_of each
        m.sources.clear();
        for (size_t i = 1; i < msg.words.size(); i++) {
            Source s{};
            if (parse_source(msg.words[i], s)) m.sources.push_back(s);
        }
        select();
    } else if (v == "spectrum") {                   // all|beam bin0 bin, dB as floats
        Spectrum& s = msg.str(1) == "beam" ? m.beam : m.all;
        s.bin0 = float(msg.num(2)), s.bin = float(msg.num(3));
        s.db = floats(msg.blob);
    } else if (v == "frame") {
        const double at = msg.num(1);
        frames.emplace_back(at, msg.blob);
        while (frames.front().first < at - 0.5 || frames.front().first > at) frames.pop_front();
        pick_frame();
    } else if (v == "items") {
        m.items.clear();
    } else if (v == "item") {                       // id kind when note
        m.items.push_back({msg.str(1), msg.str(2), msg.str(3), msg.str(4)});
    } else if (v == "itemsend") {
        item = std::clamp(item, 0, std::max(int(m.items.size()) - 1, 0));
        if (page_ == Page::gallery) {
            m.preview.clear();
            m.preview_id.clear();
            m.preview_map = Grid();
            m.preview_serial++, m.preview_map_serial++;
            show_item();
        }
    } else if (v == "preview") {
        m.preview_id = msg.str(1);
        m.preview = msg.blob;
        m.preview_serial++;
    } else if (v == "previewstill") {                // empty: it is still to be made
        if (msg.str(1) != m.preview_id) return;
        m.still = msg.blob;
        m.preview_serial++;
        if (msg.blob.empty()) want_still(msg.str(1));
    } else if (v == "changed") {                     // a capture's note
        if (msg.str(1) == m.preview_id && !m.still.empty()) m.still.clear(), m.preview_serial++;
        want_still(msg.str(1));
    } else if (v == "file") {
        if (msg.str(1) == still_id) still_files[msg.str(2)] = msg.blob;
    } else if (v == "playing") {                     // id position length running
        m.clip = msg.str(1);
        m.clip_pos = msg.num(2), m.clip_len = msg.num(3);
        m.clip_run = msg.str(4) == "1";
    } else if (v == "previewsources") {
        if (msg.str(1) != m.clip && !m.clip.empty()) return;
        m.clip_selected = int(msg.num(2));
        m.clip_sources.clear();
        for (size_t i = 3; i < msg.words.size(); i++) {
            Source s{};
            if (parse_source(msg.words[i], s)) m.clip_sources.push_back(s);
        }
    } else if (v == "phone") {                       // ssid password page; no words: it is off
        m.phone = {msg.str(1), msg.str(2), msg.str(3)};
    } else if (v == "phrases") {
        m.phrases.assign(msg.words.begin() + 1, msg.words.end());
    } else if (v == "previewmap") {                 // id nx ny span_x span_y threshold
        m.preview_map = grid(msg, 2);
        m.preview_map_serial++;
    } else if (v == "hello") {                      // a service, perhaps after a restart: it knows nothing
        if (page_ == Page::gallery) send({"items"});
    } else if (v == "saved") {
        last_saved = msg.str(1);
        want_still(last_saved);                     // a clip's meta will say that it has none
        notice = {"SAVED " + last_saved, Level::advisory};
        notice_until = t + 3;
    } else if (v == "msg") {                        // level text
        notice = {msg.str(2), msg.str(1) == "warning" ? Level::warning
                              : msg.str(1) == "caution" ? Level::caution : Level::advisory};
        notice_until = t + 4;
    }
}

void Ui::pick_frame() {
    size_t best = frames.size() - 1;
    if (!frozen && frames.size() > 1) {
        // `lag` as a count of frames, changed only when it is well off: else every other frame would be
        // shown twice and its neighbour dropped where the lag is half way between two counts
        const double period = (frames.back().first - frames.front().first) / (frames.size() - 1);
        const double want = period > 0 ? lag / period : 0;
        if (std::abs(want - behind) > 0.75) behind = int(std::lround(want));
        best -= std::min(size_t(behind), best);
    }
    if (m.frame == frames[best].second) return;
    m.frame = frames[best].second;
    m.frame_serial++;
}

void Ui::disconnected() {
    const Model old = std::move(m);
    m = Model();
    m.settings = old.settings;
    m.frame_serial = old.frame_serial + 1, m.preview_serial = old.preview_serial + 1;
    m.map_serial = old.map_serial + 1, m.preview_map_serial = old.preview_map_serial + 1;
    out.clear();
    frames.clear();
    selected_ = chosen = 0;
    frozen = recording = listening = false;
    lag = 0;
    behind = 0;
    notice_until = 0;
    last_saved.clear();
    stills.clear();
    still_id.clear();
    still_files.clear();
    looking = false;
    if (page_ == Page::confirm) page_ = Page::gallery;      // of a list that is gone
}

void Ui::want_still(const std::string& id) {
    if (std::find(stills.begin(), stills.end(), id) == stills.end()) stills.push_back(id);
    fetch_still();
}
void Ui::fetch_still() {
    if (!still_id.empty() || stills.empty()) return;
    still_id = stills.front();
    stills.pop_front();
    still_files.clear();
    still_since = now;
    for (const char* name : {"meta", "picture.jpg", "map.bin"}) send({"get", still_id, name});
}

Still make_still(const std::string& id, std::map<std::string, std::string> meta, const std::string& map) {
    Still out;
    out.id = id;
    out.note = meta["note"];
    for (const char* k : {"map", "range", "floor", "band_lo", "band_hi", "focus"})
        if (meta.count(k)) out.model.settings[k] = meta[k];
    Msg grid_words{"", meta["nx"], meta["ny"], meta["span_x"], meta["span_y"], meta["threshold"]};
    grid_words.blob = map;
    out.model.map = grid(grid_words, 1);
    Screen& s = out.screen;
    s.page = Page::live;
    s.map = true;
    s.range_db = float(std::strtod(out.model.settings["range"].c_str(), nullptr));
    if (out.model.settings["floor"] != "off") s.floor_db = float(std::strtod(out.model.settings["floor"].c_str(), nullptr));
    const std::string& words = meta["sources"];
    for (size_t a = 0; a < words.size();) {
        const size_t b = std::min(words.find(' ', a), words.size());
        Source x{};
        if (parse_source(words.substr(a, b - a), x)) {
            out.model.sources.push_back(x);
            s.markers.push_back(marker(x, std::to_string(x.id) == meta["selected"]));
        }
        a = b + 1;
    }
    auto setting = [&](const char* k) { return out.model.settings[k]; };
    std::string how = band_text(std::strtod(setting("band_lo").c_str(), nullptr), std::strtod(setting("band_hi").c_str(), nullptr)) +
                      "   FOCUS " + value_text("focus", setting("focus")) + "   RANGE " + setting("range") + " dB";
    if (setting("floor") != "off") how += "   MIN " + setting("floor") + " dB";
    out.lines = {meta["when"] + "   capture " + id, how + "   levels dB (rel.)"};
    if (!out.note.empty()) out.lines.push_back(out.note);
    return out;
}

bool Ui::take_still(Still& out) {
    if (still_files.size() < 3) return false;
    std::map<std::string, std::string> meta;
    std::string text = still_files["meta"];
    for (Msg line; decode(text, line);)
        if (line.words.size() == 2) meta[line.words[0]] = line.words[1];
    if (meta["kind"] != "picture") {
        still_id.clear(), still_files.clear();
        fetch_still();
        return false;
    }
    out = make_still(still_id, std::move(meta), still_files["map.bin"]);
    out.picture = std::move(still_files["picture.jpg"]);
    still_files.clear();                 // taken; still_id stays until it is done
    return true;
}

void Ui::still_done(const Still& s, const std::string& jpeg) {
    if (s.id != still_id) return;            // given up on, or the link was lost
    if (!jpeg.empty()) {
        Msg msg{"annotate", s.id, s.note};
        msg.blob = jpeg;
        send(std::move(msg));
        if (s.id == m.preview_id) m.still = jpeg, m.preview_serial++;
    }
    still_id.clear();
    fetch_still();
}

std::vector<Msg> Ui::take() {
    std::vector<Msg> o;
    o.swap(out);
    return o;
}

Screen Ui::screen(double t) const {
    Screen s;
    s.page = page_;
    auto state = [&](const char* k) {
        auto it = m.state.find(k);
        return it == m.state.end() ? std::string() : it->second;
    };
    const double lo = setting("band_lo"), hi = setting("band_hi");
    s.band_lo = float(lo), s.band_hi = float(hi);
    s.range_db = float(setting("range"));
    if (setting_text("floor") != "off") s.floor_db = float(setting("floor"));
    const std::string rec_time = recording ? clock_text(std::max(std::strtod(state("rec").c_str(), nullptr), 0.0)) : "";
    const char* scene = "CUSTOM";
    for (const auto& c : SCENES)
        if (lo == c.lo && hi == c.hi) scene = c.name;

    for (const auto& b : bindings(page_)) {
        const Key k = mirrored(b.k);             // the table is logical; where is it mounted?
        if (k >= SOFT_KEYS || !enabled(b.act)) continue;
        Label l{b.label, "", false};
        switch (b.act) {
        case Act::freeze: l.lit = frozen; if (frozen) l.value = "FROZEN"; break;
        case Act::rec: l.lit = recording; l.value = rec_time; break;
        case Act::listen: l.lit = listening; l.value = listening ? "ON" : "OFF"; break;
        case Act::scene: l.value = scene; break;
        case Act::focus: l.value = value_text("focus", setting_text("focus")); l.lit = knob == b.act; break;
        case Act::floor: l.value = value_text("floor", setting_text("floor")); l.lit = knob == b.act; break;
        case Act::volume: l.value = setting_text("volume"); l.lit = knob == b.act; break;
        case Act::view: l.value = value_text("view", setting_text("view")); break;
        case Act::note: if (page_ == Page::live) l.value = last_saved; break;
        case Act::spell: l.text = spelling ? "PHRASES" : "SPELL"; break;
        case Act::export_item: l.text = exporting() ? "STOP EXPORT" : l.text; break;
        case Act::play: l.text = m.clip_run ? "PAUSE" : "PLAY"; l.lit = m.clip_run; break;
        default: break;
        }
        s.soft[k] = l;
    }

    const int left = setting_text("hand") == "left";      // which side the free hand's knob is on
    Label &kl = s.knob[left], &kr = s.knob[!left];
    switch (page_) {
    case Page::live: {
        kl = {width_mode ? "WIDTH" : "CENTRE",
              hi - lo >= HIGHEST - LOWEST ? "FULL" : khz(width_mode ? hi - lo : (lo + hi) / 2) + " kHz", width_mode};
        const char* key = knob == Act::focus ? "focus" : knob == Act::floor ? "floor"
                        : knob == Act::volume ? "volume" : "range";
        const char* name = knob == Act::focus ? "FOCUS" : knob == Act::floor ? "MIN"
                         : knob == Act::volume ? "VOLUME" : "RANGE";
        kr = {name, value_text(key, setting_text(key)), knob != Act::none};
        break;
    }
    case Page::setup: kl = {"ROW", "", false}; kr = {"CHANGE", "", false}; break;
    case Page::gallery:
        kl = {"CHOOSE", "", false};
        kr = {"RANGE", value_text("range", setting_text("range")), looking};
        break;
    case Page::note: kl = {spelling ? "LETTER" : "PHRASE", "+ ADD", false}; kr = {"PUSH", "DONE", false}; break;
    default: break;
    }

    for (const auto& [k, d] : held)
        if (d.bind && k <= KR_PUSH) (k < SOFT_KEYS ? s.soft[k] : s.knob[k > KL_PUSH]).down = true;

    // the bar: what must always be in sight; the battery last
    s.status.push_back({page_ != Page::live ? page_name(page_) : frozen ? "FROZEN" : "LIVE",
                        frozen && page_ == Page::live ? Level::advisory : Level::plain});
    s.status.push_back({band_text(lo, hi)});
    s.status.push_back({"FOCUS " + value_text("focus", setting_text("focus"))});
    s.status.push_back({"RANGE " + setting_text("range") + " dB"});
    if (s.floor_db > -999) s.status.push_back({"MIN " + setting_text("floor") + " dB"});
    if (recording) s.status.push_back({"REC " + rec_time, Level::advisory});
    if (listening) s.status.push_back({"LISTEN"});
    // What the service no longer vouches for is not shown: a stale map reads as a live one.
    const bool served = !m.state.empty() && t - m.state_time <= 2;
    const std::string exported = served ? state("export") : "";
    if (!exported.empty())
        s.status.push_back({"EXPORT " + exported.substr(exported.find(':') + 1) + " %", Level::advisory});
    const bool sound = served && state("nomap") != "1";
    const std::string batt = served ? state("batt") : "";
    const int percent = batt.empty() ? -1 : std::atoi(batt.c_str());
    std::string power = percent < 0 ? "BATT --" : "BATT " + std::to_string(percent) + " %";
    if (served && state("usb") == "1") power = percent < 0 ? "USB" : power + " USB";
    else if (served && !state("batt_min").empty()) power += " " + state("batt_min") + " min";
    s.status.push_back({power, percent < 0 ? Level::plain : percent <= 5 ? Level::warning
                               : percent <= 15 ? Level::caution : Level::plain});

    // alerts: nothing unless something needs attention
    auto alert = [&](Level l, const std::string& text) { s.alerts.push_back({text, l}); };
    if (!served) alert(Level::warning, "NO SERVICE");
    else {
        const double disk = std::strtod(state("disk").c_str(), nullptr);
        if (!state("error").empty()) alert(Level::warning, "ENGINE STOPPED: " + state("error"));
        if (state("nomap") == "1") {                 // and why, if the service's network port can tell
            const std::string link = state("link");
            alert(Level::warning, link == "missing"            ? "NO SOUND: NO ARRAY PORT FOUND"
                                  : link == "off"              ? "NO SOUND: ARRAY PORT IS OFF"
                                  : link == "down"             ? "NO SOUND: NO LINK TO ARRAY, CHECK CABLE"
                                  : link.rfind("slow:", 0) == 0 ? "NO SOUND: ARRAY LINK ONLY " + link.substr(5) + " MBIT/S"
                                  : link == "silent"           ? "NO SOUND: LINK OK, NO DATA FROM ARRAY"
                                                               : "NO SOUND DATA");
        }
        const std::string halt = state("halt"), warn = "," + state("power_warn") + ",";
        auto warned = [&](const char* w) { return warn.find("," + std::string(w) + ",") != std::string::npos; };
        if (!halt.empty()) {             // the power goes whatever is done here: say when, and why
            const std::string why = halt == "low" ? "BATTERY EMPTY" : halt == "hot" ? "BATTERY TOO HOT"
                                    : halt == "weak" ? "BATTERY TOO WEAK" : halt == "ntc" ? "NO BATTERY THERMISTOR" : "";
            alert(Level::warning, (why.empty() ? "" : why + " - ") + "SHUTTING DOWN, " + state("halt_left") + " s");
        }
        const bool usb = state("usb") == "1";        // then the pack is not what runs us
        if (!usb && percent >= 0 && percent <= 5) alert(Level::warning, "BATTERY " + batt + " % - CHANGE NOW");
        else if (!usb && ((percent >= 0 && percent <= 15) || warned("low"))) alert(Level::caution, "BATTERY LOW");
        if (warned("hot")) alert(Level::caution, "BATTERY HOT " + state("pack_temp") + " C");
        if (warned("weak")) alert(Level::caution, "BATTERY WEAK");
        if (disk < 100) alert(Level::warning, "STORAGE FULL");
        else if (disk < 1000) alert(Level::caution, "STORAGE LOW");
        if (state("camera") == "0") alert(Level::caution, "NO CAMERA");
        if (state("lost") != "0" && !state("lost").empty()) alert(Level::caution, "SOUND DATA LOST");
        if (std::atoi(state("bad").c_str()) > 0) alert(Level::caution, state("bad") + " MICROPHONES OFF");
        if (!state("phrases").empty()) alert(Level::caution, "PHRASE FILE NOT USED: " + state("phrases"));
    }
    if (t < notice_until) s.alerts.push_back(notice);
    for (const auto& x : m.sources)
        if (x.id == selected_ && page_ == Page::live) {
            if (x.echo_of >= 0) alert(Level::advisory, "POSSIBLE REFLECTION");
            if (x.outside) alert(Level::advisory, "SOURCE OUT OF VIEW");
        }
    std::stable_sort(s.alerts.begin(), s.alerts.end(), [](const Text& a, const Text& b) { return a.level > b.level; });

    const int view = int(setting("view"));
    if (page_ == Page::live) {
        s.picture = true;
        // the alert says why
        s.blank = !served || state("camera") == "0" ? "NO PICTURE" : m.frame.empty() ? "WAITING FOR THE CAMERA" : "";
        s.map = view == 0 && sound;
        s.spectrum = view == 0 && sound;
        s.spectrum_of = m.beam.db.empty() ? "all sound" : "selected source";
        std::vector<Source> by_id = sound ? m.sources : std::vector<Source>();   // the list keeps its order
        std::sort(by_id.begin(), by_id.end(), [](const Source& x, const Source& y) { return x.id < y.id; });
        for (const auto& x : by_id) {
            const bool sel = x.id == selected_;
            const Marker k = marker(x, sel);
            if (view < 2) s.markers.push_back(k);
            if (view == 0) s.list.push_back((sel ? "> " : "  ") + std::to_string(x.id) + "  " + k.text);
        }
        s.hints = "TRIGGER freeze, full or hold: capture\nSTICK <> source   ^v band width   SELECT listen";
    } else if (page_ == Page::setup) {
        s.title = "SETUP";
        for (size_t i = 0; i < choices().size(); i++)
            s.rows.push_back({choices()[i].title, value_text(choices()[i].key, setting_text(choices()[i].key)),
                              int(i) == row});
        s.hints = "STICK ^v row   <> change\nTRIGGER live";
        if (std::string(choices()[row].key) == "phone" && setting_text("phone") == "on" && !m.phone.ssid.empty()) {
            s.title = "PHONE ACCESS: ON";                   // the codes take the list's place
            s.rows.clear();
            const std::string join = "WIFI:T:WPA;S:" + wifi_word(m.phone.ssid) + ";P:" + wifi_word(m.phone.password) + ";;";
            s.codes = {code_panel("1  JOIN THE CAMERA'S WI-FI", join, CODE_BOX[0], {m.phone.ssid, m.phone.password}),
                       code_panel("2  OPEN THE PAGE", m.phone.page, CODE_BOX[1], {m.phone.page})};
            s.hints = "STICK ^ back   <> off\nTRIGGER live";
        }
    } else if (page_ == Page::gallery || page_ == Page::confirm) {
        s.picture = true;
        const Item* shown = current_item();
        const bool clip = shown && shown->kind == "clip";
        if (clip && shown->id == m.clip && view < 2)
            for (const auto& x : m.clip_sources) s.markers.push_back(marker(x, x.id == m.clip_selected));
        s.still = shown && !clip && !looking && shown->id == m.preview_id && !m.still.empty();
        s.map = view < 2 && !s.still;
        if (m.preview.empty() && !s.still) s.blank = "NO PICTURE";
        if (clip && shown->id == m.clip && m.clip_len > 0) {
            s.clip_pos = m.clip_pos, s.clip_len = m.clip_len;
            s.clip_time = clock_text(m.clip_pos) + " / " + clock_text(m.clip_len);
        }
        const int n = int(m.items.size()), at = std::min(item, n - 1);
        s.title = !n ? (served ? "NOTHING CAPTURED" : "GALLERY") : "CAPTURE " + std::to_string(at + 1) + " OF " + std::to_string(n);
        if (page_ == Page::confirm && n) s.title = "DELETE " + m.items[at].id + "?";
        const int first = std::clamp(at - 1, 0, std::max(n - 3, 0));      // three lines, the chosen one among them
        for (int i = first; i < std::min(n, first + 3); i++)
            s.rows.push_back({m.items[i].id + "  " + m.items[i].kind + "  " + m.items[i].when, m.items[i].note,
                              i == at});
        s.hints = page_ == Page::confirm ? "STICK < keep\nTRIGGER live"
                  : clip ? "STICK ^v choose   <> 1 s   SELECT play, pause\nTRIGGER live"
                         : "STICK ^v choose   SELECT note\nTRIGGER live";
    } else {
        s.title = "NOTE ON " + note_id;
        s.entry = entry + "_";
        const int n = spelling ? int(LETTERS.size()) : int(phrases().size());
        const int show = std::min(n, spelling ? 9 : 7);          // a short list is not shown twice
        for (int d = -(show / 2); d < show - show / 2; d++) {
            const int i = ((wheel + d) % n + n) % n;
            s.rows.push_back({spelling ? std::string(1, LETTERS[i]) : phrases()[i], "", d == 0});
        }
        s.hints = "STICK ^v choose   SELECT add   < delete   > space\nTRIGGER done";
    }
    return s;
}

std::string describe(const Screen& s) {
    std::string o = std::string("page ") + page_name(s.page) + "\n";
    auto line = [&](const std::string& x) { o += x + "\n"; };
    constexpr const char* LEVEL[] = {"", " [advisory]", " [caution]", " [warning]"};
    for (const auto& x : s.status) line("status " + x.text + LEVEL[int(x.level)]);
    for (const auto& x : s.alerts) line("alert " + x.text + LEVEL[int(x.level)]);
    for (int k = 0; k < 12; k++)
        if (!s.soft[k].text.empty())
            line(std::string("key ") + key_name(Key(k)) + " " + s.soft[k].text +
                 (s.soft[k].value.empty() ? "" : " = " + s.soft[k].value) + (s.soft[k].lit ? " *" : ""));
    for (int i = 0; i < 2; i++)
        if (!s.knob[i].text.empty() || !s.knob[i].value.empty())
            line(std::string("knob ") + (i ? "KR " : "KL ") + s.knob[i].text + " = " + s.knob[i].value);
    if (!s.title.empty()) line("title " + s.title);
    if (s.page == Page::note) line("entry " + s.entry);
    if (!s.clip_time.empty()) line("clip " + s.clip_time);
    for (const auto& r : s.rows) line(std::string(r.cursor ? "row> " : "row  ") + r.text + (r.value.empty() ? "" : " : " + r.value));
    for (const auto& m : s.markers) line("marker " + std::to_string(m.id) + (m.selected ? " selected " : " ") + m.text);
    for (const auto& x : s.list) line("list " + x);
    for (const auto& c : s.codes) {
        line("code " + c.title);
        for (const auto& x : c.lines) line("code text " + x);
    }
    return o;
}

void Ui::touch(int x, int y, double t) {
    now = t;
    auto in = [&](Rect r) { return x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h; };
    for (int k = 0; k < SOFT_KEYS; k++)
        if (in(soft_rect(Key(k)))) {
            const Bind* b = bound(Key(k));
            if (b && enabled(b->act)) act(b->act, t);
            return;
        }
    const int rows = int(screen(t).rows.size());
    for (int i = 0; i < rows; i++)
        if (in(row_rect(page_, i))) {
            if (page_ == Page::setup) row = i;
            else if (page_ == Page::note) {             // the on-screen keyboard: tap a line to add it
                const int n = spelling ? int(LETTERS.size()) : int(phrases().size());
                wheel = ((wheel + i - rows / 2) % n + n) % n;
                note_add();
            } else if (page_ == Page::gallery) {
                const int at = std::clamp(item, 0, std::max(int(m.items.size()) - 1, 0));
                const int to = std::clamp(at - 1, 0, std::max(int(m.items.size()) - 3, 0)) + i;
                if (to != item) item = to, show_item();
            }
            return;
        }
    if (page_ == Page::gallery && enabled(Act::play) && in({CLIP_BAR.x, CLIP_BAR.y - 12, CLIP_BAR.w, CLIP_BAR.h + 14})) {
        play(m.clip_len * (x - CLIP_BAR.x) / CLIP_BAR.w, m.clip_run);
        return;
    }
    if (page_ == Page::live && in(PICTURE)) {          // the marker nearest the finger
        float best = 80 * 80;
        for (const auto& s : m.sources) {
            float px, py;
            project(s.ux, s.uy, px, py);
            const float d = (px - x) * (px - x) + (py - y) * (py - y);
            if (d < best) best = d, chosen = s.id;
        }
        select();
    }
}
void Ui::drag_band(int x0, int x1, double t) {
    now = t;
    if (page_ != Page::live) return;
    auto hz = [](int x) { return std::clamp(double(x - SPECTRUM.x) / SPECTRUM.w, 0.0, 1.0) * HIGHEST; };
    const double a = hz(std::min(x0, x1)), b = hz(std::max(x0, x1));
    band(a, std::max(b, a + WIDTHS[0]));
}
void Ui::stroke(int x0, int y0, int x, int y, bool lifted, double t) {
    const bool on_spectrum = page_ == Page::live && x0 >= SPECTRUM.x && x0 < SPECTRUM.x + SPECTRUM.w &&
                             y0 >= SPECTRUM.y && y0 < SPECTRUM.y + SPECTRUM.h;
    if (on_spectrum && std::abs(x - x0) > 20) dragging = true;
    if (dragging) drag_band(x0, x, t);
    else if (lifted && std::abs(x - x0) <= 30 && std::abs(y - y0) <= 30) touch(x0, y0, t);
    if (lifted) dragging = false;
}
void Ui::type(const std::string& text) {
    if (page_ == Page::note) entry += text;
}

}
