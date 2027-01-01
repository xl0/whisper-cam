// SPDX-License-Identifier: MIT
// The viewer: the map over the camera picture (or a test picture), the spectrum with its band
// selector, peak markers, and large buttons for a touch screen. A client of engine.h only.
#include <SDL.h>
#include <fstream>
#include <memory>
#include "app.h"
#include "camera.h"
#include "canvas.h"
#include "lens.h"

namespace {
constexpr int   W = 1280, H = 800, VW = 880, VH = 640;    // window; picture with the map
constexpr float FOCI[] = {-1, 0, 5, 2, 1, 0.75f, 0.5f, 0.35f};   // metres, 0 = far, -1 = automatic
constexpr float FTOP = 100000;                            // right end of the spectrum, Hz

struct Button { int x, y, w, h; const char* label; char key; };
const Button BUTTONS[] = {
    {896, 482, 180, 46, "MAP", 'm'}, {1084, 482, 180, 46, "SELF CHECK", 'c'},
    {896, 534, 180, 46, "RANGE -", '-'}, {1084, 534, 180, 46, "RANGE +", '+'},
    {896, 586, 180, 46, "FOCUS NEARER", 'n'}, {1084, 586, 180, 46, "FARTHER", 'f'},
    {896, 638, 180, 46, "FULL BAND", 'a'}, {1084, 638, 180, 46, "PAUSE", ' '},
    {896, 690, 180, 46, "LEARN NOISE", 'l'}, {1084, 690, 180, 46, "LEAVE OUT", 'x'},
    {896, 742, 368, 46, "WIDE VIEW", 'w'},
};

std::string fmt(const char* f, double a, double b = 0) {
    char s[96];
    snprintf(s, sizeof s, f, a, b);
    return s;
}

uint32_t colour(float t) {      // 0..1: blue, cyan, yellow, red, white
    static const uint32_t stops[] = {0x1030a0, 0x00b0d0, 0xf0e020, 0xf03010, 0xffffff};
    t = std::clamp(t, 0.f, 1.f) * 4;
    const int i = std::min(int(t), 3);
    return Canvas::mix(stops[i], stops[i + 1], t - i);
}

float db(float v) { return 10 * std::log10(std::max(v, 1e-20f)); }

struct Viewer {
    Canvas c{W, H};
    Settings s;
    bool  functional = false, paused = false, quit = false;
    float range[2] = {15, 30};          // dB shown: levels, functional
    int   focus = 0;
    std::vector<uint32_t> camera;       // latest frame
    int   cw = 0, ch = 0;
    double rate = 0;
    std::string slices;                 // file they are kept in; empty: none
    float learn = 8;                    // seconds
    std::vector<Slice> proposed;        // learnt, waiting for yes or no
    bool  none = false;                 // learnt, and nothing found
    bool  picking = false;              // the next drag across the spectrum is left out

    // Also joins those that touch, and keeps them.
    void leave_out(std::vector<Slice> all) {
        std::sort(all.begin(), all.end(), [](const Slice& a, const Slice& b) { return a.lo < b.lo; });
        s.exclude.clear();
        for (const Slice& e : all)
            if (!s.exclude.empty() && e.lo <= s.exclude.back().hi) s.exclude.back().hi = std::max(s.exclude.back().hi, e.hi);
            else s.exclude.push_back(e);
        if (!slices.empty()) save_slices(slices, s.exclude);
    }

    // After a new map: has it learnt enough?
    void learnt(const Result& r) {
        if (!s.learn || r.learned < learn - 0.01f) return;
        proposed = r.own;
        none = proposed.empty();
        s.learn = false;
    }

    // Two views of the camera's picture: straightened, `width` degrees across, or whole and as it is.
    Lens  lens;
    bool  wide = false;
    double width = 94;
    std::vector<Direction> towards;     // of each pixel of the view
    std::vector<int> from;              // the camera's pixel shown there, -1 = none
    std::vector<double> built;          // what the two are for

    double straight() const { return VW / 2 / std::tan(width * M_PI / 360); }
    // The size in which the whole picture fits the view
    double fit() const { return std::min(VW / lens.w, VH / lens.h); }

    // Where a direction is in the view; false: not in it.
    bool place(const Direction& d, int& x, int& y) const {
        double px = 0, py = 0;
        if (wide) {
            if (!lens.project(d, px, py) || px < 0 || py < 0 || px > lens.w - 1 || py > lens.h - 1) return false;
            px = VW / 2 + (px - (lens.w - 1) / 2) * fit();
            py = VH / 2 + (py - (lens.h - 1) / 2) * fit();
        } else {
            if (d.z < 1e-3) return false;
            px = VW / 2 + d.x / d.z * straight();
            py = VH / 2 - d.y / d.z * straight();
        }
        if (std::fabs(px) > 1e6 || std::fabs(py) > 1e6) return false;
        x = int(std::lround(px));
        y = int(std::lround(py));
        return x >= 0 && y >= 0 && x < VW && y < VH;
    }

    void build() {
        const std::vector<double> now{double(wide), double(cw), double(ch)};
        if (built == now) return;
        built = now;
        towards.assign(size_t(VW) * VH, {});
        from.assign(size_t(VW) * VH, -1);
        for (int y = 0; y < VH; y++)
            for (int x = 0; x < VW; x++) {
                Direction& d = towards[size_t(y) * VW + x];
                double px = (x - VW / 2) / fit() + (lens.w - 1) / 2, py = (y - VH / 2) / fit() + (lens.h - 1) / 2;
                bool seen = true;
                if (wide) d = lens.direction(px, py);
                else {
                    const double tx = (x - VW / 2) / straight(), ty = (VH / 2 - y) / straight(), n = 1 / std::sqrt(1 + tx * tx + ty * ty);
                    d = {tx * n, ty * n, n};
                    seen = lens.project(d, px, py);
                }
                // the lens may have been measured in another size of the same picture
                const int i = int(std::lround((px + 0.5) * cw / lens.w - 0.5)), j = int(std::lround((py + 0.5) * ch / lens.h - 0.5));
                if (wide && (px < -0.5 || py < -0.5 || px > lens.w - 0.5 || py > lens.h - 0.5)) d = {};
                if (seen && i >= 0 && j >= 0 && i < cw && j < ch) from[size_t(y) * VW + x] = j * cw + i;
            }
    }

    void test_picture() {
        for (int y = 0; y < VH; y++) c.rect(0, y, VW, 1, Canvas::mix(0x303844, 0x14161a, float(y) / VH));
        for (int a = -90; a <= 90; a += 15)
            for (int upright = 0; upright < 2; upright++) {
                const double side = std::sin(a * M_PI / 180), ahead = std::cos(a * M_PI / 180);
                int x = 0, y = 0, lx = 0, ly = 0;
                bool last = false;
                for (int e = -89; e <= 89; e++) {          // straight lines in space, whatever the lens makes of them
                    const double along = std::sin(e * M_PI / 180), rest = std::cos(e * M_PI / 180);
                    const bool in = place(upright ? Direction{side * rest, along, ahead * rest}
                                                  : Direction{along, side * rest, ahead * rest}, x, y);
                    if (in && last) c.line(lx, ly, x, y, 0x505a68);
                    last = in, lx = x, ly = y;
                }
                if (place(upright ? Direction{side, 0, ahead} : Direction{0, side, ahead}, x, y) && (a || upright))
                    c.text(x + 3, y + 3, fmt("%.0f", a), 0x8090a0);
            }
        c.text(8, 8, "TEST PICTURE (NO CAMERA)", 0x8090a0);
    }

    void camera_picture() {
        for (int y = 0; y < VH; y++)
            for (int x = 0; x < VW; x++) {
                const int i = from[size_t(y) * VW + x];
                c.px[size_t(y) * W + x] = i < 0 ? 0 : camera[i];
            }
    }

    void overlay(const Result& r) {
        const auto& map = functional ? r.functional : r.levels;
        std::vector<float> d(map.size());
        for (size_t i = 0; i < d.size(); i++) d[i] = db(map[i]);
        // A source outside the map sets the scale too: else its sidelobes, all the map then holds, would
        // be painted as if they were sources.
        float top = *std::max_element(d.begin(), d.end());
        for (const auto& p : r.sources)
            if (p.outside) top = std::max(top, p.level);
        const float floor = top - range[functional];
        for (int y = 0; y < VH; y++)
            for (int x = 0; x < VW; x++) {
                const Direction& u = towards[size_t(y) * VW + x];
                if (!(u.z > 0)) continue;            // none, or behind the array
                const float fx = float((u.x / r.span_x + 1) / 2 * (r.nx - 1)), fy = float((u.y / r.span_y + 1) / 2 * (r.ny - 1));
                if (fx < 0 || fy < 0 || fx >= r.nx - 1 || fy >= r.ny - 1) continue;
                const int i = int(fx), j = int(fy);
                const float a = fx - i, b = fy - j;
                const float* p = &d[size_t(j) * r.nx + i];
                const float v = (p[0] * (1 - a) + p[1] * a) * (1 - b) + (p[r.nx] * (1 - a) + p[r.nx + 1] * a) * b;
                if (v <= floor) continue;
                // nothing is painted where the level map is within the noise
                if (r.levels[size_t(std::lround(fy)) * r.nx + std::lround(fx)] <= r.threshold) continue;
                auto& q = c.px[size_t(y) * W + x];
                q = Canvas::mix(q, colour((v - floor) / range[functional]), std::min((v - floor) / 3, 1.f) * 0.7f);
            }
        // the colour scale
        for (int i = 0; i < 200; i++) c.rect(VW - 28, 230 - i, 14, 1, colour(i / 199.f));
        c.text(VW - 40, 12, fmt("%.0f", top), 0xffffff);
        c.text(VW - 40, 236, fmt("%.0f", floor), 0xffffff);
    }

    // What the screen has room for: the five loudest in view and the two loudest outside.
    static std::vector<size_t> shown(const std::vector<Peak>& peaks) {
        std::vector<size_t> out;
        int in = 0, outside = 0;
        for (size_t i = 0; i < peaks.size(); i++)
            if (peaks[i].outside ? outside++ < 2 : in++ < 5) out.push_back(i);
        return out;
    }

    void markers(const std::vector<Peak>& peaks) {
        for (size_t n : shown(peaks)) {
            const Peak& p = peaks[n];
            int x = 0, y = 0;
            // not in the picture: a marker at its edge, on the side the source is, with a line outwards
            const bool off = !place({p.ux, p.uy, std::sqrt(std::max(1 - p.ux * p.ux - p.uy * p.uy, 0.f))}, x, y);
            if (off) {
                const float s = std::min((VW / 2 - 60) / std::max(std::fabs(p.ux), 1e-6f),
                                         (VH / 2 - 30) / std::max(std::fabs(p.uy), 1e-6f));
                x = VW / 2 + int(p.ux * s);
                y = VH / 2 - int(p.uy * s);
                const float u = std::max(std::hypot(p.ux, p.uy), 1e-6f);
                c.line(x + int(13 * p.ux / u), y - int(13 * p.uy / u), x + int(28 * p.ux / u),
                       y - int(28 * p.uy / u), 0xffffff);
            }
            c.circle(x, y, 12, p.echo_of < 0 ? 0xffffff : 0x909090);      // grey: possible reflection
            c.circle(x, y, 13, 0);
            const std::string label = std::to_string(n + 1) + ": " + fmt("%.0f DB", p.level) +
                (off ? " OUT" : "") +
                (p.echo_of < 0 ? "" : " ECHO OF " + std::to_string(p.echo_of + 1));
            const int wide = 12 * int(label.size());
            // at the right edge the label goes before the marker, not over it
            const int lx = off && x > VW / 2 ? x - 16 - wide : std::min(x + 16, VW - wide - 44), ly = std::clamp(y - 7, 2, VH - 16);
            c.text(lx + 2, ly + 2, label, 0);
            c.text(lx, ly, label, 0xffffff);
        }
    }

    int x_of(float hz) const { return 40 + int(hz / FTOP * (VW - 64)); }
    float hz_of(int x) const { return std::clamp((x - 40) * FTOP / (VW - 64), 0.f, FTOP); }

    void spectrum(const Result& r) {
        const int top = VH + 8, bottom = H - 24;
        c.rect(0, VH, VW, H - VH, 0x101216);
        c.rect(x_of(s.band_lo), top, std::max(x_of(s.band_hi) - x_of(s.band_lo), 2), bottom - top, 0x243a54);
        const int half = int(r.bin_hz / 2 / FTOP * (VW - 64)) + 1;
        for (size_t b = 0; b < r.spectrum.size(); b++) {
            const float hz = r.bin0_hz + float(b) * r.bin_hz;
            if (taken(proposed, hz, r.bin_hz)) c.rect(x_of(hz) - half, top, 2 * half, bottom - top, 0x705010);
            if (taken(s.exclude, hz, r.bin_hz)) c.rect(x_of(hz) - half, top, 2 * half, bottom - top, 0x484848);
        }
        float max = -200;
        for (float v : r.spectrum) max = std::max(max, db(v));
        const float high = std::ceil(max / 10) * 10, low = high - 60;
        for (float level = low; level <= high; level += 20) {
            const int y = bottom - int((level - low) / 60 * (bottom - top));
            c.line(40, y, VW - 8, y, 0x303640);
            c.text(2, y - 4, fmt("%.0f", level), 0x707880, 1);
        }
        int px = 0, py = 0;
        for (size_t b = 0; b < r.spectrum.size(); b++) {
            const int x = x_of(r.bin0_hz + float(b) * r.bin_hz);
            const int y = bottom - int(std::clamp((db(r.spectrum[b]) - low) / 60, 0.f, 1.f) * (bottom - top));
            if (b) c.line(px, py, x, y, taken(s.exclude, r.bin0_hz + float(b) * r.bin_hz, r.bin_hz) ? 0x909090 : 0x40e080);
            px = x;
            py = y;
        }
        for (int k = 0; k <= 100; k += 10) c.text(x_of(k * 1000.f) - 6, bottom + 6, fmt("%.0f", k), 0x8090a0);
        c.text(VW - 40, top, "KHZ", 0x8090a0, 1);
    }

    void panel(const Result& r, const Status& st, const std::vector<Peak>& peaks) {
        c.rect(VW, 0, W - VW, H, 0x1a1d23);
        int y = 14;
        auto line = [&](const std::string& t, uint32_t colour = 0xd0d8e0) {
            c.text(VW + 16, y, t, colour);
            y += 22;
        };
        line(functional ? "SHARPENED MAP" : "LEVEL MAP", 0xffffff);
        line(fmt("BAND %.1f - %.1f KHZ", r.band_lo / 1e3, r.band_hi / 1e3));
        line(s.focus > 0 ? fmt("FOCUS %.2f M", s.focus) : s.focus < 0 ? "FOCUS AUTO" : "FOCUS FAR");
        line(fmt("RANGE %.0f DB", range[functional]));
        if (!s.exclude.empty()) line(fmt("LEFT OUT %.0f%% OF THE BAND", 100 * share(r, s.exclude)), 0x909090);
        y += 8;
        line("SRC   AZ   EL   DBFS", 0x8090a0);
        for (size_t i : shown(peaks)) {
            const Peak& p = peaks[i];
            char t[64];
            snprintf(t, sizeof t, "%zu   %4.0f %4.0f  %6.1f%s", i + 1, std::asin(p.ux) * 180 / M_PI,
                     std::asin(p.uy) * 180 / M_PI, p.level, p.outside ? " OUT" : "");
            line(t, p.echo_of >= 0 ? 0x808890 : 0xd0d8e0);
        }
        y += 8;
        line(fmt("%.0f MICS  %.0f MAPS/S", st.channels, rate), 0x8090a0);
        line(fmt("GPU %.1f MS  CPU %.1f MS", r.gpu_s * 1e3, r.cpu_s * 1e3), 0x8090a0);
        line("LOST PACKETS " + std::to_string(st.lost), st.lost ? 0xf0a030 : 0x8090a0);
        std::string bad;
        for (int m : st.bad) bad += " " + std::to_string(m);
        if (!bad.empty()) line("DEAD PAIRS:" + bad.substr(0, 20), 0xf0a030);
        if (s.check) {
            std::string suspects;
            for (size_t i = 0; i < r.agreement.size(); i++)
                if (r.agreement[i] < 0.6f) suspects += " " + std::to_string(i);
            if (r.check_bins == 0) line("CHECK: NEEDS A SOURCE", 0x8090a0);
            else if (suspects.empty()) line("CHECK: CHANNELS AGREE", 0x40e080);
            else line("CHECK MICS:" + suspects.substr(0, 20), 0xf04030);
        }
        if (s.learn) {
            line(fmt("LEARNING: %.0f OF %.0f S", r.learned, learn), 0xf0a030);
            line("QUIET PLACE? NOW SWING THE", 0xf0a030);
            line("CAMERA 30 DEG TO ALL SIDES", 0xf0a030);
        } else if (!proposed.empty())
            line(fmt("%.0f OWN LINES, %.0f%% OF BAND", double(proposed.size()), 100 * share(r, proposed)), 0xf0a030);
        else if (none) line("LEARNT: NO LINES OF ITS OWN", 0xf0a030);
        else if (picking) line("DRAG TO LEAVE OUT, TAP TO", 0xf0a030), line("TAKE BACK", 0xf0a030);
        for (const auto& b : BUTTONS) {
            const bool on = (b.key == 'c' && s.check) || (b.key == ' ' && paused) || (b.key == 'm' && functional) ||
                            (b.key == 'l' && s.learn) || (b.key == 'x' && picking) || (b.key == 'w' && wide);
            const std::string label = proposed.empty() ? b.label : b.key == 'l' ? "ACCEPT" : b.key == 'x' ? "DISCARD" : b.label;
            c.rect(b.x, b.y, b.w, b.h, on ? 0x2a6090 : label != b.label ? 0x705010 : 0x333a46);
            c.text(b.x + (b.w - 12 * int(label.size())) / 2, b.y + b.h / 2 - 7, label, 0xffffff);
        }
    }

    void draw(const Result& r, const Status& st) {
        build();
        if (camera.empty()) test_picture();
        else camera_picture();
        overlay(r);
        markers(r.sources);
        spectrum(r);
        panel(r, st, r.sources);
    }

    void key(char k) {
        float& g = range[functional];
        none = false;
        if (k == 'q') quit = true;
        if (k == 'm') functional = !functional;
        if (k == 'w') wide = !wide;
        if (k == 'c') s.check = !s.check;
        if (k == '-') g = std::max(g - 5, 5.f);
        if (k == '+' || k == '=') g = std::min(g + 5, 60.f);
        if (k == 'n') s.focus = FOCI[focus = std::min(focus + 1, int(std::size(FOCI)) - 1)];
        if (k == 'f') s.focus = FOCI[focus = std::max(focus - 1, 0)];
        if (k == 'a') { s.band_lo = 2000; s.band_hi = FTOP; }
        if (k == ' ') paused = !paused;
        if (!proposed.empty() && (k == 'l' || k == 'x')) {
            if (k == 'l') {
                proposed.insert(proposed.end(), s.exclude.begin(), s.exclude.end());
                leave_out(proposed);
            }
            proposed.clear();
        } else if (k == 'l') s.learn = !s.learn;
        else if (k == 'x') picking = !picking;
    }
};
}

int view(const Options& o) {
    const bool shot = !o.screenshot.empty();
    Config config = o.config;
    if (shot) config.realtime = config.file.empty();    // from a file: consecutive windows
    config.settings.learn = o.learn > 0;
    Viewer v;
    std::unique_ptr<Camera> camera;
    if (!o.camera.empty()) camera.reset(new Camera(o.camera));
    v.cw = camera ? camera->width : 640, v.ch = camera ? camera->height : 480;
    if (!o.picture.empty()) {                            // in place of a camera: binary PPM, 8 bit
        std::ifstream f(o.picture, std::ios::binary);
        std::string magic;
        int most = 0;
        f >> magic >> v.cw >> v.ch >> most;
        if (!f || magic != "P6" || most != 255 || v.cw < 1 || v.ch < 1) throw std::runtime_error("no 8 bit P6 picture: " + o.picture);
        f.get();
        for (size_t i = 0; i < size_t(v.cw) * v.ch; i++) {
            const int red = f.get(), green = f.get();
            v.camera.push_back(uint32_t(red << 16 | green << 8 | f.get()));
        }
        if (!f) throw std::runtime_error("cut short: " + o.picture);
    }
    const bool ideal = o.lens == "fisheye" || o.lens == "pinhole";
    const Lens lens = v.lens = ideal ? Lens::ideal(o.lens == "fisheye", o.hfov, v.cw, v.ch) : Lens::load(o.lens);
    if (std::fabs(lens.w * v.ch / (lens.h * v.cw) - 1) > 0.01) throw std::runtime_error("the picture has another shape than the lens file says");
    if (!(o.width > 0 && o.width < 170)) throw std::runtime_error("--width: more than 0, less than 170");
    // a picture that reaches well beyond the usual map needs the one of everything
    const Direction side = lens.direction(0, lens.cy), up = lens.direction(lens.cx, 0);
    if (side.z <= 0.63 || up.z <= 0.74) config.settings.whole = true;
    Engine engine(config);
    v.s = config.settings;
    v.functional = o.functional;
    v.wide = o.wide;
    v.width = o.width;
    v.slices = o.slices;
    if (o.learn > 0) v.learn = float(o.learn);
    for (int i = 0; i < int(std::size(FOCI)); i++)
        if (FOCI[i] == v.s.focus) v.focus = i;
    Result r;
    engine.start();
    auto check = [&] {
        const Status s = engine.status();
        if (!s.error.empty()) throw std::runtime_error(s.error);
        return s;
    };

    if (shot) {
        for (int i = 0; i < o.maps || v.s.learn;) {
            if (engine.next(r, 200)) i++, v.learnt(r);
            if (check().ended) break;
        }
        if (!r.number) throw std::runtime_error("no maps");
        v.rate = 25;
        v.draw(r, check());
        std::ofstream f(o.screenshot, std::ios::binary);
        f << "P6\n" << W << " " << H << "\n255\n";
        for (uint32_t p : v.c.px) f.put(char(p >> 16)).put(char(p >> 8)).put(char(p));
        if (!f) throw std::runtime_error("cannot write " + o.screenshot);
        return 0;
    }

    if (SDL_Init(SDL_INIT_VIDEO)) throw std::runtime_error(SDL_GetError());
    SDL_Window* window = SDL_CreateWindow("wcam", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, W, H,
                                          SDL_WINDOW_RESIZABLE);
    SDL_Renderer* renderer = window ? SDL_CreateRenderer(window, -1, 0) : nullptr;
    if (!renderer) throw std::runtime_error(SDL_GetError());
    SDL_RenderSetLogicalSize(renderer, W, H);       // mouse and touch arrive in these coordinates
    SDL_Texture* texture = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_RGB888, SDL_TEXTUREACCESS_STREAMING, W, H);
    int drag = -1;
    uint32_t last = SDL_GetTicks();
    while (!v.quit) {
        SDL_Event e;
        bool changed = false;
        while (SDL_PollEvent(&e)) {
            if (e.type == SDL_QUIT) v.quit = true;
            if (e.type == SDL_TEXTINPUT) v.key(e.text.text[0]), changed = true;
            if (e.type == SDL_MOUSEBUTTONDOWN) {
                changed = true;
                for (const auto& b : BUTTONS)
                    if (e.button.x >= b.x && e.button.x < b.x + b.w && e.button.y >= b.y && e.button.y < b.y + b.h)
                        v.key(b.key);
                if (e.button.x < VW && e.button.y >= VH) drag = e.button.x;
            }
            if (e.type == SDL_MOUSEBUTTONUP && drag >= 0) {
                // drag across the spectrum to select a band; a tap selects 4 kHz around it
                float lo = v.hz_of(std::min(drag, e.button.x)), hi = v.hz_of(std::max(drag, e.button.x));
                drag = -1;
                changed = true;
                if (v.picking) {
                    auto all = v.s.exclude;
                    const auto at = std::find_if(all.begin(), all.end(), [&](const Slice& x) { return taken({x}, lo, r.bin_hz); });
                    if (hi - lo < 300 && at != all.end()) all.erase(at);
                    else all.push_back({lo, hi});
                    v.leave_out(all);
                    continue;
                }
                if (hi - lo < 1000) { lo -= 2000; hi += 2000; }
                v.s.band_lo = std::clamp(lo, 2000.f, FTOP - 500);
                v.s.band_hi = std::clamp(hi, v.s.band_lo + 500, FTOP);
            }
        }
        if (changed) engine.configure(v.s);
        const uint64_t before = r.number;
        Result fresh = r;
        const bool learning = v.s.learn;
        const bool got = !v.paused && engine.next(fresh, 30);
        if (got) {
            r = std::move(fresh);
            v.learnt(r);
            if (v.s.learn != learning) engine.configure(v.s);
        }
        if (camera && camera->grab(v.camera)) v.cw = camera->width, v.ch = camera->height, changed = true;
        const Status st = check();
        if (got) {
            const uint32_t now = SDL_GetTicks();
            v.rate += 0.1 * (double(r.number - before) * 1000 / std::max(now - last, 1u) - v.rate);
            last = now;
        }
        if (r.number && (got || changed)) {
            v.draw(r, st);
            SDL_UpdateTexture(texture, nullptr, v.c.px.data(), W * 4);
            SDL_RenderClear(renderer);
            SDL_RenderCopy(renderer, texture, nullptr, nullptr);
            SDL_RenderPresent(renderer);
        } else if (!got)
            SDL_Delay(10);
    }
    SDL_DestroyTexture(texture);
    SDL_DestroyRenderer(renderer);
    SDL_DestroyWindow(window);
    SDL_Quit();
    return 0;
}
