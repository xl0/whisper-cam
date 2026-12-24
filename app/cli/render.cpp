// SPDX-License-Identifier: MIT
#include "render.h"
#include <png.h>
#include <algorithm>
#include <cmath>
#include <cstdint>

using namespace ui;

namespace {

const char* const WHITE = "#e8edf2", *DIM = "#8a96a3", *CYAN = "#40d8e8", *AMBER = "#ffb000", *RED = "#ff4030";

const char* colour_of(Level l) {
    return l == Level::warning ? RED : l == Level::caution ? AMBER : l == Level::advisory ? CYAN : WHITE;
}
std::string escape(const std::string& s) {
    std::string o;
    for (char c : s)
        o += c == '&' ? "&amp;" : c == '<' ? "&lt;" : c == '>' ? "&gt;" : std::string(1, c);
    return o;
}
std::string base64(const std::string& s) {
    const char* T = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string o;
    for (size_t i = 0; i < s.size(); i += 3) {
        uint32_t v = 0;
        for (size_t j = 0; j < 3; j++) v = v << 8 | (i + j < s.size() ? uint8_t(s[i + j]) : 0);
        for (size_t j = 0; j < 4; j++) o += i + j <= s.size() ? T[v >> (18 - 6 * j) & 63] : '=';
    }
    return o;
}

struct Svg {
    std::string o;
    void rect(Rect r, const std::string& fill, const std::string& extra = "") {
        o += "<rect x=\"" + std::to_string(r.x) + "\" y=\"" + std::to_string(r.y) + "\" width=\"" +
             std::to_string(r.w) + "\" height=\"" + std::to_string(r.h) + "\" fill=\"" + fill + "\" " + extra + "/>\n";
    }
    // anchor: start, middle, end
    void text(float x, float y, const std::string& t, int size = 20, const std::string& fill = WHITE,
              const char* anchor = "start", bool bold = false, bool halo = false) {
        o += "<text x=\"" + fmt(x) + "\" y=\"" + fmt(y) + "\" font-size=\"" + std::to_string(size) + "\" fill=\"" +
             fill + "\" text-anchor=\"" + anchor + "\"" + (bold ? " font-weight=\"bold\"" : "") +
             (halo ? " stroke=\"#000000\" stroke-width=\"4\" paint-order=\"stroke\"" : "") +
             " xml:space=\"preserve\">" + escape(t) + "</text>\n";
    }
    void image(Rect r, const char* type, const std::string& data) {
        o += "<image x=\"" + std::to_string(r.x) + "\" y=\"" + std::to_string(r.y) + "\" width=\"" +
             std::to_string(r.w) + "\" height=\"" + std::to_string(r.h) + "\" preserveAspectRatio=\"none\" xlink:href=\"data:image/" +
             type + ";base64," + base64(data) + "\"/>\n";
    }
};

}

std::string map_png(const Screen& s, const Model& m) {
    constexpr int W = PICTURE.w / 4, H = PICTURE.h / 4;
    const std::vector<uint8_t> rgba = map_image(s, m, W, H);
    if (rgba.empty()) return "";
    png_image img{};
    img.version = PNG_IMAGE_VERSION;
    img.width = W;
    img.height = H;
    img.format = PNG_FORMAT_RGBA;
    png_alloc_size_t n = 0;
    png_image_write_to_memory(&img, nullptr, &n, 0, rgba.data(), 0, nullptr);
    std::string out(n, 0);
    png_image_write_to_memory(&img, out.data(), &n, 0, rgba.data(), 0, nullptr);
    out.resize(n);
    return out;
}

std::string render(const Screen& s, const Model& m) {
    Svg v;
    v.o = "<svg xmlns=\"http://www.w3.org/2000/svg\" xmlns:xlink=\"http://www.w3.org/1999/xlink\" width=\"1280\" height=\"800\" viewBox=\"0 0 1280 800\" "
          "font-family=\"DejaVu Sans, sans-serif\">\n";
    v.rect({0, 0, WIDTH, HEIGHT}, "#05070a");

    const bool live = s.page == Page::live, gallery = s.page == Page::gallery || s.page == Page::confirm;
    if (s.picture) {
        const std::string& jpeg = live ? m.frame : m.preview;
        v.rect(PICTURE, "#20262c");
        if (s.blank.empty()) v.image(PICTURE, "jpeg", jpeg);
        else v.text(PICTURE.x + PICTURE.w / 2, PICTURE.y + 30, s.blank, 20, DIM, "middle");
        const std::string map = map_png(s, m);
        if (!map.empty()) v.image(PICTURE, "png", map);
    }
    for (const auto& k : s.markers) {
        const float x = k.x, y = k.y;
        const float r = k.selected ? 26.f : 14.f;            // the number beside the ring, off the hot spot
        v.text(x - r, y - r + 4, std::to_string(k.id), 16, k.echo ? DIM : WHITE, "middle", true, true);
        const char* c = k.echo ? DIM : WHITE;
        v.o += "<circle cx=\"" + fmt(x) + "\" cy=\"" + fmt(y) + "\" r=\"" + (k.selected ? "26" : "14") +
               "\" fill=\"none\" stroke=\"" + c + "\" stroke-width=\"" + (k.selected ? "4" : "2") + "\"" +
               (k.in ? "" : " stroke-dasharray=\"5 4\"") + "/>\n";
        const bool right = x > PICTURE.x + PICTURE.w - 260;
        if (k.selected)
            v.text(x + (right ? -34 : 34), y + 7, k.text, 22, c, right ? "end" : "start", true, true);
    }
    // the sources heard, in the picture's corner
    for (size_t i = 0; i < s.list.size() && i < 5; i++)
        v.text(PICTURE.x + 10, PICTURE.y + 26 + 24 * float(i), s.list[i], 17, s.list[i][0] == '>' ? WHITE : DIM,
               "start", false, true);
    if (!s.list.empty()) v.text(PICTURE.x + 10, PICTURE.y + PICTURE.h - 10, "levels dB (rel.)", 14, WHITE, "start", false, true);

    if (s.spectrum) {
        v.rect(SPECTRUM, "#0b1016");
        const float hz = 100000;
        auto x_of = [&](float f) { return SPECTRUM.x + SPECTRUM.w * std::clamp(f / hz, 0.f, 1.f); };
        v.rect({int(x_of(s.band_lo)), SPECTRUM.y, std::max(int(x_of(s.band_hi) - x_of(s.band_lo)), 2), SPECTRUM.h}, "#1c3350");
        const Spectrum& sp = m.beam.db.empty() ? m.all : m.beam;
        if (!sp.db.empty()) {
            const float top = *std::max_element(sp.db.begin(), sp.db.end());
            v.o += "<polyline fill=\"none\" stroke=\"#9fd0ff\" stroke-width=\"1.5\" points=\"";
            for (size_t i = 0; i < sp.db.size(); i++) {
                const float y = SPECTRUM.y + SPECTRUM.h - 16 - (SPECTRUM.h - 20) * std::clamp((sp.db[i] - top + 50) / 50, 0.f, 1.f);
                v.o += fmt(x_of(sp.bin0 + i * sp.bin)) + "," + fmt(y) + " ";
            }
            v.o += "\"/>\n";
        }
        for (int f = 20; f <= 80; f += 20)
            v.text(x_of(f * 1000.f), SPECTRUM.y + SPECTRUM.h - 3, std::to_string(f) + " kHz", 13, DIM, "middle");
        v.text(SPECTRUM.x + SPECTRUM.w - 6, SPECTRUM.y + 16, s.spectrum_of, 13, DIM, "end");
    }

    for (size_t i = 0; i < s.codes.size(); i++) {            // the phone page's QR codes
        const QrPanel& c = s.codes[i];
        const Rect box = CODE_BOX[i];
        const float middle = box.x + box.w / 2.f;
        v.text(middle, box.y - 8.f, c.title, 22, WHITE, "middle", true);
        v.rect(c.light, "#ffffff", "shape-rendering=\"crispEdges\"");
        for (const Rect& r : c.dark) v.rect(r, "#000000", "shape-rendering=\"crispEdges\"");
        for (size_t j = 0; j < c.lines.size(); j++)
            v.text(middle, box.y + box.h + 32.f + 34 * float(j), c.lines[j], 28, WHITE, "middle", true);
    }

    // setup, gallery, note
    if (s.clip_len > 0) {                                    // a clip's position
        v.rect(CLIP_BAR, "#1b2127");
        v.rect({CLIP_BAR.x, CLIP_BAR.y, int(CLIP_BAR.w * s.clip_pos / s.clip_len), CLIP_BAR.h}, "#1b7f92");
        v.text(CLIP_BAR.x + CLIP_BAR.w + 16.f, CLIP_BAR.y + 16.f, s.clip_time, 20, WHITE, "start", true);
    }
    if (!s.title.empty()) {
        const int y = gallery ? PICTURE.y + 34 : s.page == Page::note ? PICTURE.y + 30 : PICTURE.y + 46;
        v.text(WIDTH / 2, float(y), s.title, 24, s.page == Page::confirm ? AMBER : WHITE, "middle", true, true);
        if (s.page == Page::note) v.text(WIDTH / 2, float(y + 56), s.entry, 30, CYAN, "middle");
        for (size_t i = 0; i < s.rows.size(); i++) {
            const Row& r = s.rows[i];
            const Rect box = row_rect(s.page, int(i));
            const float at = box.y + box.h * 0.72f;
            const int size = gallery ? 18 : 22;
            if (r.cursor) v.rect(box, "#1c3350");
            if (s.page == Page::note) v.text(WIDTH / 2, at, r.text, size, r.cursor ? WHITE : DIM, "middle");
            else {
                v.text(box.x + 20.f, at, r.text, size);
                v.text(box.x + box.w - 20.f, at, r.value, size, CYAN, "end");
            }
        }
    }

    float x = STATUS_BAR.x + 10;
    for (const auto& t : s.status) {
        v.text(x, 30, t.text, 22, colour_of(t.level), "start", true);
        x += 14.5f * float(t.text.size()) + 28;          // bold capitals at 22 px
    }
    for (size_t i = 0; i < s.alerts.size() && i < 3; i++) {
        const Text& a = s.alerts[i];
        const int y = PICTURE.y + PICTURE.h - 44 - 40 * int(i), w = 14 * int(a.text.size()) + 40;
        v.rect({WIDTH / 2 - w / 2, y, w, 34}, "#000000", std::string("fill-opacity=\"0.75\" stroke=\"") + colour_of(a.level) + "\" stroke-width=\"2\"");
        v.text(WIDTH / 2, float(y + 24), a.text, 20, colour_of(a.level), "middle", true);
    }

    for (int k = 0; k < SOFT_KEYS; k++) {
        const Label& l = s.soft[k];
        if (l.text.empty()) continue;                    // a key with nothing to do stays dark
        const Rect r = soft_rect(Key(k));
        const std::string mark = l.lit ? CYAN : "#5a6672";
        const std::string box = std::string("stroke=\"") + CYAN + "\" stroke-width=\"2\"";
        const int size = l.text.size() > 9 ? 16 : 19;
        if (k >= B1) {                                   // under the screen: the mark points down
            const float tx = r.x + r.w / 2.f;
            v.rect({r.x + 60, HEIGHT - 4, r.w - 120, 4}, mark);
            if (l.lit) v.rect({r.x + 40, r.y + 2, r.w - 80, r.h - 10}, "none", box);
            v.text(tx, r.y + 30.f, l.text, size, WHITE, "middle", true);
            continue;
        }
        const bool left = r.x == 0;
        const float tx = float(left ? r.x + 18 : r.x + r.w - 18), mid = r.y + r.h / 2.f;
        v.rect({left ? r.x : r.x + r.w - 5, int(mid) - 36, 5, 72}, mark);        // towards the key
        if (l.lit) v.rect({r.x + 8, int(mid) - 36, r.w - 16, 72}, "none", box);
        const char* anchor = left ? "start" : "end";
        v.text(tx, l.value.empty() ? mid + 7 : mid - 4, l.text, size, WHITE, anchor, true);
        if (!l.value.empty()) v.text(tx, mid + 22, l.value, 18, CYAN, anchor);
    }
    for (int i = 0; i < 2; i++) {
        const Label& l = s.knob[i];
        if (l.text.empty() && l.value.empty()) continue;
        const Rect r = knob_rect(i);
        const float tx = float(i ? r.x + r.w - 6 : r.x + 6);
        const char* anchor = i ? "end" : "start";
        v.text(tx, float(r.y + 20), l.text, 14, l.lit ? CYAN : DIM, anchor, true);
        v.text(tx, float(r.y + 42), l.value, 17, WHITE, anchor);
    }
    const size_t nl = s.hints.find('\n');
    v.text(WIDTH / 2, HINTS.y + 20, s.hints.substr(0, nl), 15, DIM, "middle");
    if (nl != std::string::npos) v.text(WIDTH / 2, HINTS.y + 42, s.hints.substr(nl + 1), 15, DIM, "middle");
    return v.o + "</svg>\n";
}
