// SPDX-License-Identifier: MIT
// The controls without a screen or a service: messages in, keys in, screen and messages out.
#include <cstdio>
#include <set>
#include "ui.h"

using namespace ui;

static int failed = 0, checks = 0;
#define CHECK(x) do { checks++; if (!(x)) { failed++; printf("%s:%d: %s\n", __FILE__, __LINE__, #x); } } while (0)

// An interface with a service behind it: two sources, two captures.
struct Rig {
    Ui u;
    double t = 100;
    std::vector<Msg> sent;          // all but the clicks
    int clicks = 0;

    Rig() {
        service();
        send({"sources", "1,-0.3,0.1,-40,1,0.03,0,-1", "2,0.25,-0.1,-30,0,10,0,-1"});
    }
    void service(const char* frozen = "0") {
        send({"state", std::string("frozen=") + frozen, "rec=-1", "audio=0", "batt=80", "disk=50000", "lost=0",
              "bad=0", "camera=1", "nomap=0"});
    }
    void send(const Msg& m) { u.message(m, t); collect(); }
    void collect() {
        for (auto& m : u.take())
            if (m.verb() == "click") clicks++;
            else sent.push_back(m);
    }
    void items() {
        send({"items"});
        send({"item", "0001", "picture", "12:00", ""});
        send({"item", "0002", "picture", "12:01", "old note"});
        send({"itemsend"});
    }
    void down(Key k) { u.key(k, true, t); collect(); }
    void up(Key k) { u.key(k, false, t); collect(); }
    void wait(double s) {
        for (double end = t + s; t < end - 1e-9;) t += 0.05, u.tick(t), collect();
    }
    void tap(Key k) {
        down(k);
        wait(0.05);
        up(k);
        wait(0.05);
    }
    // the last message of this kind, as words; "" if none
    std::string last(const std::string& verb) const {
        for (auto i = sent.rbegin(); i != sent.rend(); ++i)
            if (i->verb() == verb) {
                std::string s;
                for (const auto& w : i->words) s += (s.empty() ? "" : " ") + w;
                return s;
            }
        return "";
    }
    int count(const std::string& verb) const {
        int n = 0;
        for (const auto& m : sent) n += m.verb() == verb;
        return n;
    }
    std::string text() { service(u.screen(t).soft[L1].lit ? "1" : "0"); return describe(u.screen(t)); }
    void go(Page p) {
        send({"saved", "0002"});
        wait(4);
        if (p == Page::setup) tap(B5);
        if (p == Page::gallery || p == Page::confirm) tap(B1), items();
        if (p == Page::confirm) tap(R4);
        if (p == Page::note) tap(L3);
        CHECK(u.page() == p);
    }
};

static const Page PAGES[] = {Page::live, Page::setup, Page::gallery, Page::confirm, Page::note};

// From every page, which pages can one press of one key reach? Every page must be reachable from live,
// and live from every page.
static void pages() {
    std::map<Page, std::set<Page>> to;
    for (Page p : PAGES)
        for (int k = 0; k < NKEYS; k++) {
            Rig r;
            r.go(p);
            r.tap(Key(k));
            to[p].insert(r.u.page());
        }
    auto reach = [&](Page from) {
        std::set<Page> seen{from};
        for (int i = 0; i < 5; i++)
            for (Page p : std::set<Page>(seen)) seen.insert(to[p].begin(), to[p].end());
        return seen;
    };
    CHECK(reach(Page::live).size() == std::size(PAGES));
    for (Page p : PAGES) {
        CHECK(reach(p).count(Page::live));
        if (p == Page::live) continue;
        CHECK(to[p].size() > 1);
        // one key and the trigger get out of anywhere
        for (Key k : {B3, T1}) {
            Rig r;
            r.go(p);
            for (int i = 0; i < 3 && r.u.page() != Page::live; i++) r.tap(k);
            CHECK(r.u.page() == Page::live);
        }
    }
}

// A soft key does something if and only if a label stands beside it.
static void labels() {
    for (const char* hand : {"right", "left"})
        for (Page p : PAGES)
            for (int k = L1; k <= B5; k++) {
                Rig r;
                r.go(p);
                r.send({"set", "hand", hand});
                if (p == Page::note) r.tap(TP);           // something to delete
                const Label label = r.u.screen(r.t).soft[k];
                const std::string before = describe(r.u.screen(r.t));
                const size_t n = r.sent.size();
                r.tap(Key(k));
                const bool acted = r.sent.size() != n || describe(r.u.screen(r.t)) != before;
                if (acted == label.text.empty())
                    printf("%s hand, page %s, key %s, label '%s'\n", hand, page_name(p), key_name(Key(k)),
                           label.text.c_str());
                CHECK(acted != label.text.empty());
            }
    // no table binds one key twice, and every soft key in it has words
    for (Page p : PAGES) {
        std::set<int> seen;
        for (const auto& b : bindings(p)) {
            CHECK(seen.insert(b.k).second);
            CHECK(b.label && *b.label);
        }
    }
    // without anything captured the keys that need a capture are dark
    Rig r;
    CHECK(r.u.screen(r.t).soft[L3].text.empty());
    r.tap(L3);
    CHECK(r.u.page() == Page::live);
    // the way out stands at the same place
    for (Page p : PAGES) {
        if (p == Page::live) continue;
        Rig q;
        q.go(p);
        const std::string l = q.u.screen(q.t).soft[B3].text;
        CHECK(l == "LIVE" || l == "KEEP" || l == "CANCEL");
    }
    // on the live page it is dark, unless the picture is frozen
    Rig f;
    CHECK(f.u.screen(f.t).soft[B3].text.empty());
    f.tap(L1);
    CHECK(f.u.screen(f.t).soft[B3].text == "LIVE");
    f.tap(B3);
    CHECK(f.count("unfreeze") == 1 && f.u.screen(f.t).soft[B3].text.empty());
    // and no two labels overlap, nor the picture
    for (int a = 0; a < SOFT_KEYS; a++) {
        auto apart = [](Rect a, Rect b) { return a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y; };
        const Rect r = soft_rect(Key(a));
        for (int b = a + 1; b < SOFT_KEYS; b++) CHECK(apart(r, soft_rect(Key(b))));
        for (Rect o : {PICTURE, SPECTRUM, HINTS, STATUS_BAR, knob_rect(0), knob_rect(1)}) CHECK(apart(r, o));
    }
}

static void trigger() {
    {   // short: freeze at the moment of the press, again: live
        Rig r;
        const double t0 = r.t;
        r.down(T1);
        CHECK(r.count("freeze") == 0);
        r.wait(0.3);
        r.up(T1);
        CHECK(r.last("freeze") == "freeze " + fmt_time(t0));
        r.tap(T1);
        CHECK(r.count("unfreeze") == 1 && r.count("capture") == 0);
    }
    {   // two stages: capture, at the first stage's moment, and no freeze
        Rig r;
        const double t0 = r.t;
        r.down(T1);
        r.wait(0.1);
        r.down(T2);
        r.wait(0.1);
        r.up(T2);
        r.up(T1);
        CHECK(r.last("capture") == "capture " + fmt_time(t0));
        CHECK(r.count("capture") == 1 && r.count("freeze") == 0);
    }
    {   // one stage: held = capture, once, however long
        Rig r;
        r.down(T1);
        r.wait(LONG_PRESS + 1);
        r.down(T2);
        r.up(T2);
        r.up(T1);
        CHECK(r.count("capture") == 1 && r.count("freeze") == 0);
    }
    {   // away from live, a full pull only goes back
        Rig r;
        r.go(Page::gallery);
        r.down(T1);
        r.down(T2);
        r.up(T2);
        r.up(T1);
        CHECK(r.u.page() == Page::live && r.count("capture") == 0);
    }
}

static void presses() {
    {   // long press of the band knob: full band; short: its turn sets the width
        Rig r;
        r.tap(R1);                                       // a scene: LEAK
        CHECK(r.last("set") == "set band_hi 30000");
        r.tap(KL_PUSH);
        CHECK(r.u.screen(r.t).knob[0].text == "WIDTH");
        r.down(KL_PUSH);
        r.wait(1);
        r.up(KL_PUSH);
        CHECK(r.u.screen(r.t).knob[0].value == "FULL" && r.u.screen(r.t).knob[0].text == "CENTRE");
    }
    {   // repeat: a held thumb walks the settings; a soft key does not repeat
        Rig r;
        r.go(Page::setup);
        r.down(TD);
        r.wait(REPEAT_AFTER + 3 * REPEAT_EVERY + 0.1);
        r.up(TD);
        int at = 0;
        const Screen s = r.u.screen(r.t);
        for (size_t i = 0; i < s.rows.size(); i++)
            if (s.rows[i].cursor) at = int(i);
        CHECK(at >= 4 && at <= 6);
        r.wait(2);
        CHECK(r.u.screen(r.t).rows[at].cursor);                     // stops with the release
    }
    {   // the keyboard's own repeat of a key that is down is not a second press
        Rig r;
        r.down(L4);
        r.down(L4);
        r.up(L4);
        CHECK(r.count("rec") == 1 && r.clicks == 2);
    }
    {   // two keys at once: each acts; releasing one leaves the other
        Rig r;
        r.down(T1);
        r.tap(TR);
        r.tap(L5);
        CHECK(r.u.selected() == 1 && r.count("audio") == 1);        // from 2, the right one, wrapped
        r.up(T1);
        CHECK(r.count("freeze") == 1);
        r.down(L4);
        r.down(R1);
        r.up(L4);
        r.up(R1);
        CHECK(r.count("rec") == 1 && r.last("set") == "set band_hi 30000");
    }
}

static void values() {
    Rig r;
    CHECK(r.u.selected() == 2);                                     // the loudest
    r.tap(TL);
    CHECK(r.u.selected() == 1 && r.last("select") == "select 1");
    r.send({"sources", "2,0.25,-0.1,-30,0,10,0,-1"});                   // the chosen one has gone
    CHECK(r.u.selected() == 2);

    r.tap(KR_CW);
    CHECK(r.last("set") == "set range 11");
    r.tap(R2);                                                      // the knob is lent to focus
    r.tap(KR_CW);
    CHECK(r.last("set") == "set focus 0.3" && r.u.screen(r.t).knob[1].text == "FOCUS");
    r.wait(KNOB_BORROWED + 1);                                      // and returns by itself
    CHECK(r.u.screen(r.t).knob[1].text == "RANGE");
    r.tap(R2);
    r.tap(KR_PUSH);
    CHECK(r.last("set") == "set focus auto" && r.u.screen(r.t).knob[1].text == "RANGE");

    // narrow: onto the strongest bin, width by width; widen: back to full
    std::vector<float> db(256, -90);
    db[85] = -30;                                                   // 85 x 468.75 Hz = 39.8 kHz
    Msg spectrum{"spectrum", "all", "0", "468.75"};
    spectrum.blob.assign(reinterpret_cast<const char*>(db.data()), db.size() * sizeof(float));
    r.send(spectrum);
    r.tap(TD);
    CHECK(r.u.model().settings.at("band_lo") == "19800" && r.u.model().settings.at("band_hi") == "59800");
    r.tap(TD);
    r.tap(TD);
    CHECK(r.u.model().settings.at("band_lo") == "34800" && r.u.model().settings.at("band_hi") == "44800");
    for (int i = 0; i < 8; i++) r.tap(TU);
    CHECK(r.u.model().settings.at("band_lo") == "2000" && r.u.model().settings.at("band_hi") == "100000");

    // left hand on the grip: the columns and knobs change sides, the thumb does not
    r.send({"set", "hand", "left"});
    CHECK(r.u.screen(r.t).soft[R1].text == "FREEZE" && r.u.screen(r.t).soft[L1].text == "SCENE");
    CHECK(r.u.screen(r.t).soft[B1].text == "GALLERY");
    r.tap(KL_CW);
    CHECK(r.last("set") == "set range 12");
    CHECK(r.u.screen(r.t).knob[0].text == "RANGE");
}

// Left is left, up is up, clockwise is more. Three of each: with two, a wrapped step hides a reversal.
static void directions() {
    Rig r;
    r.send({"sources", "1,-0.3,0.1,-40,1,0.03,0,-1", "2,0.25,-0.1,-30,0,10,0,-1", "3,0,0,-35,0,10,0,-1"});
    CHECK(r.u.selected() == 2);                                     // the loudest, at the right
    r.tap(TL);
    CHECK(r.u.selected() == 3);
    r.tap(TL);
    CHECK(r.u.selected() == 1);
    r.tap(TR);
    CHECK(r.u.selected() == 3);

    r.tap(R1);                                                      // LEAK, 20-30 kHz
    r.tap(KL_CW);
    CHECK(std::stof(r.u.model().settings.at("band_lo")) > 20000);
    r.tap(KL_CCW);
    r.tap(KL_CCW);
    CHECK(std::stof(r.u.model().settings.at("band_lo")) < 20000);

    r.go(Page::gallery);
    r.send({"items"});
    for (const char* id : {"0001", "0002", "0003"}) r.send({"item", id, "picture", "12:00", ""});
    r.send({"itemsend"});
    r.tap(TU);
    r.tap(TU);
    CHECK(r.last("show") == "show 0001");                           // the list runs from old to new
    r.tap(TD);
    CHECK(r.last("show") == "show 0002");
}

static void note_and_gallery() {
    Rig r;
    r.send({"saved", "0002"});
    r.tap(L3);                              // NOTE
    r.tap(TP);                              // "leak"
    r.tap(KL_CW);
    r.tap(KL_PUSH);                         // "at flange"
    r.tap(TR);
    r.tap(L1);                              // SPELL
    r.tap(KL_CCW);                          // the last letter of the wheel: #
    r.tap(TP);
    r.tap(TL);
    r.tap(TU);
    r.tap(TP);
    r.tap(L3);                              // DONE
    CHECK(r.last("note") == "note 0002 leak at flange /");
    CHECK(r.u.page() == Page::live);

    r.tap(B1);
    r.items();
    CHECK(r.last("show") == "show 0002");   // the newest
    r.tap(KL_CCW);
    CHECK(r.last("show") == "show 0001");
    r.tap(R4);
    CHECK(r.count("delete") == 0);
    r.tap(R4);                              // the same key again does not delete
    CHECK(r.count("delete") == 0 && r.u.page() == Page::confirm);
    r.tap(R3);
    CHECK(r.last("delete") == "delete 0001" && r.u.page() == Page::gallery);
}

static void alerts_and_touch() {
    Rig r;
    CHECK(r.u.screen(r.t).alerts.empty());                          // the dark cockpit
    CHECK(r.u.screen(r.t + 5).alerts.at(0).text == "NO SERVICE");
    r.send({"state", "batt=4", "disk=500", "lost=0", "bad=2", "camera=1", "rec=-1", "error="});
    const Screen s = r.u.screen(r.t);
    CHECK(s.alerts.size() == 3 && s.alerts[0].level == Level::warning && s.alerts[1].level == Level::caution);
    r.service();

    float x, y, ux, uy;
    CHECK(project(-0.3f, 0.1f, x, y));
    unproject(x, y, ux, uy);
    CHECK(std::abs(ux + 0.3f) < 1e-4 && std::abs(uy - 0.1f) < 1e-4);
    const int clicks = r.clicks;
    r.u.touch(int(x) + 20, int(y), r.t);
    r.collect();
    CHECK(r.u.selected() == 1);
    const Rect f = soft_rect(L1);
    r.u.touch(f.x + 10, f.y + 10, r.t);
    r.collect();
    CHECK(r.count("freeze") == 1 && r.clicks == clicks);            // touch does not click
    r.u.drag_band(SPECTRUM.x + SPECTRUM.w / 5, SPECTRUM.x + SPECTRUM.w * 2 / 5, r.t);
    r.collect();
    CHECK(r.u.model().settings.at("band_lo") == "20000" && r.u.model().settings.at("band_hi") == "40000");
}

// What a view needs beyond keys: the pressed key, the finger, a lost link, picture and map.
static void view() {
    {   // the label of a held key says so, also where its page has just gone
        Rig r;
        r.down(R5);
        CHECK(r.u.screen(r.t).soft[R5].down && !r.u.screen(r.t).soft[R4].down);
        r.up(R5);
        CHECK(!r.u.screen(r.t).soft[R5].down);
        r.down(B5);
        CHECK(r.u.screen(r.t).soft[B5].down && r.u.screen(r.t).soft[B5].text.empty());
        r.up(B5);
    }
    {   // a drag over the spectrum sets the band as it goes; a short stroke is a touch
        Rig r;
        const int y = SPECTRUM.y + 20, a = SPECTRUM.x + SPECTRUM.w / 5, b = SPECTRUM.x + SPECTRUM.w * 2 / 5;
        r.u.stroke(a, y, a + 5, y, false, r.t);
        r.collect();
        CHECK(r.count("set") == 0);
        r.u.stroke(a, y, b, y, false, r.t);
        r.collect();
        CHECK(r.u.model().settings.at("band_lo") == "20000" && r.u.model().settings.at("band_hi") == "40000");
        r.u.stroke(a, y, a + 2, y, true, r.t);                  // dragged back: still a drag, the narrowest band
        r.collect();
        CHECK(r.u.model().settings.at("band_hi") == "22000");
        const Rect f = soft_rect(L1);
        r.u.stroke(f.x + 10, f.y + 10, f.x + 14, f.y + 12, false, r.t);
        CHECK(r.count("freeze") == 0);
        r.u.stroke(f.x + 10, f.y + 10, f.x + 14, f.y + 12, true, r.t);
        r.collect();
        CHECK(r.count("freeze") == 1);
    }
    {   // lines of lists: a row in setup, a capture in the gallery, a phrase in the note
        auto tap = [](Rig& r, int i) {
            const Rect b = row_rect(r.u.page(), i);
            r.u.touch(b.x + 5, b.y + 5, r.t);
            r.collect();
        };
        Rig r;
        r.go(Page::setup);
        tap(r, 3);
        CHECK(r.u.screen(r.t).rows.at(3).cursor);
        Rig g;
        g.go(Page::gallery);
        tap(g, 0);
        CHECK(g.last("show") == "show 0001");
        Rig n;
        n.go(Page::note);
        tap(n, int(n.u.screen(n.t).rows.size()) / 2 + 1);        // the line under the cursor's: "at flange"
        CHECK(n.u.screen(n.t).entry == "at flange_");
    }
    {   // the link is lost: nothing of it stays, and what needs it goes dark; back again, it is asked anew
        Rig r;
        r.send({"set", "range", "14"});
        r.tap(B1);
        r.items();
        r.u.disconnected();
        r.collect();
        Screen s = r.u.screen(r.t);
        CHECK(s.alerts.at(0).text == "NO SERVICE" && r.u.page() == Page::gallery && r.u.model().items.empty());
        r.tap(B3);
        s = r.u.screen(r.t);
        CHECK(s.blank == "NO PICTURE" && !s.map && s.markers.empty() && r.u.selected() == 0);
        CHECK(s.soft[L1].text.empty() && s.soft[L2].text.empty() && s.range_db == 14);
        const size_t n = r.sent.size();
        r.tap(B1);
        r.send({"hello", "1"});
        CHECK(r.sent.size() > n && r.last("items") == "items");
        r.tap(B3);
        r.service();
        r.send({"sources", "1,-0.3,0.1,-40,1,0.03,0,-1"});
        CHECK(r.last("select") == "select 1" && !r.u.screen(r.t).soft[L1].text.empty());
    }
    {   // a service that hangs: the map and markers go rather than pass for live ones
        Rig r;
        const Screen s = r.u.screen(r.t + 3);
        CHECK(s.markers.empty() && !s.map && !s.spectrum && s.blank == "NO PICTURE" && s.alerts.at(0).text == "NO SERVICE");
        r.send({"state", "camera=0", "nomap=0", "frozen=0"});
        CHECK(r.u.screen(r.t).blank == "NO PICTURE" && r.u.screen(r.t).map);
        r.send({"state", "camera=1", "nomap=1", "frozen=0"});
        CHECK(r.u.screen(r.t).markers.empty() && !r.u.screen(r.t).map);
    }
    {   // picture and map by host time: once maps lag by 0.1 s, so does the picture
        Rig r;
        auto frame = [&](int i) {
            Msg m{"frame", fmt_time(10 + i * 0.05)};
            m.blob = std::to_string(i);
            r.send(m);
        };
        frame(0);
        CHECK(r.u.model().frame == "0");
        for (int i = 1; i < 40; i++) {
            frame(i);
            r.send({"map", std::to_string(i), fmt_time(10 + i * 0.05 - 0.12), "0", "2", "2", "0.5", "0.5", "0"});
        }
        CHECK(r.u.model().frame == "37");
        const unsigned n = r.u.model().frame_serial;
        frame(40);
        CHECK(r.u.model().frame == "38" && r.u.model().frame_serial == n + 1);
        r.send({"state", "frozen=1"});                          // the frozen one is shown as it comes
        frame(3);
        CHECK(r.u.model().frame == "3");
    }
    {   // the map's colour lies where its peak is: right is right, up is up
        Rig r;
        Msg m{"map", "1", "0", "0", "41", "41", "0.8", "0.8", "0"};
        std::vector<float> v(2 * 41 * 41, 1e-9f);
        v[30 * 41 + 30] = v[41 * 41 + 30 * 41 + 30] = 1;             // ux 0.4, uy 0.4
        m.blob.assign(reinterpret_cast<const char*>(v.data()), v.size() * sizeof(float));
        r.send(m);
        const int w = PICTURE.w / 4, h = PICTURE.h / 4;
        const std::vector<uint8_t> rgba = map_image(r.u.screen(r.t), r.u.model(), w, h);
        CHECK(rgba.size() == size_t(w) * h * 4);
        double sx = 0, sy = 0, sum = 0;
        for (int j = 0; j < h && !rgba.empty(); j++)
            for (int i = 0; i < w; i++) {
                const double a = rgba[(size_t(j) * w + i) * 4 + 3];
                sx += a * (i + 0.5), sy += a * (j + 0.5), sum += a;
            }
        float x, y;
        project(0.4f, 0.4f, x, y);
        CHECK(sum > 0 && std::abs(PICTURE.x + 4 * sx / sum - x) < 8 && std::abs(PICTURE.y + 4 * sy / sum - y) < 8);
    }
}

// A capture's report picture: asked for, described, handed back.
static void report() {
    Rig r;
    r.send({"saved", "0005"});
    CHECK(r.last("get") == "get 0005 map.bin" && r.count("get") == 3);
    Still s;
    CHECK(!r.u.take_still(s));
    const std::string meta = encode({"kind", "picture"}) + encode({"when", "2026-12-24 14:03:11"}) +
        encode({"note", "leak at flange"}) + encode({"band_lo", "20000"}) + encode({"band_hi", "30000"}) +
        encode({"focus", "1.5"}) + encode({"range", "14"}) + encode({"floor", "-60"}) + encode({"map", "level"}) +
        encode({"sources", "1,-0.3,0.1,-40,1,0.03,0,-1 3,0.25,-0.1,-30,0,10,0,-1"}) + encode({"selected", "3"}) +
        encode({"nx", "2"}) + encode({"ny", "2"}) + encode({"span_x", "0.5"}) + encode({"span_y", "0.5"}) +
        encode({"threshold", "0"});
    auto file = [&](const std::string& id, const char* name, const std::string& data) {
        Msg f{"file", id, name};
        f.blob = data;
        r.send(f);
    };
    file("0005", "meta", meta);
    file("0005", "picture.jpg", "jpeg bytes");
    CHECK(!r.u.take_still(s));
    file("0005", "map.bin", std::string(32, 0));
    CHECK(r.u.take_still(s) && !r.u.take_still(s));
    CHECK(s.id == "0005" && s.picture == "jpeg bytes" && s.note == "leak at flange");
    CHECK(s.lines.size() == 3 && s.lines[0] == "2026-12-24 14:03:11   capture 0005");
    CHECK(s.lines[1] == "BAND 20-30 kHz   FOCUS 1.5 m   RANGE 14 dB   MIN -60 dB   levels dB (rel.)");
    CHECK(s.lines[2] == "leak at flange");
    CHECK(s.screen.map && s.screen.range_db == 14 && s.screen.floor_db == -60);
    CHECK(s.model.map.nx == 2 && s.model.map.levels.size() == 4 && s.model.settings.at("map") == "level");
    CHECK(s.screen.markers.size() == 2 && s.screen.markers[0].text == "-40 dB  ~1 m" && s.screen.markers[1].selected);
    float x, y;
    project(-0.3f, 0.1f, x, y);
    CHECK(std::abs(s.screen.markers[0].x - x) < 0.01f && std::abs(s.screen.markers[0].y - y) < 0.01f);
    r.u.still_done(s, "drawn");
    r.collect();
    CHECK(r.last("annotate") == "annotate 0005 leak at flange" && r.sent.back().blob == "drawn");

    // a new note: made again; a clip has none; one that never comes does not stop the next
    r.send({"changed", "0005"});
    CHECK(r.count("get") == 6);
    r.send({"saved", "0006"});
    CHECK(r.count("get") == 6);                                     // one at a time
    r.wait(11);
    CHECK(r.last("get") == "get 0006 map.bin");
    file("0006", "meta", encode({"kind", "clip"}));
    file("0006", "picture.jpg", "");
    file("0006", "map.bin", "");
    CHECK(!r.u.take_still(s));
    r.send({"saved", "0007"});
    CHECK(r.last("get") == "get 0007 map.bin");

    // the gallery shows it; the range knob asks for the map itself, its push for the picture again
    Rig g;
    g.go(Page::gallery);
    CHECK(!g.u.screen(g.t).still);
    g.send({"preview", "0002"});
    const int gets = g.count("get");
    g.send({"previewstill", "0002"});
    CHECK(g.count("get") == gets);                                  // the one of "saved" is under way
    Msg still{"previewstill", "0002"};
    still.blob = "drawn";
    g.send(still);
    CHECK(g.u.screen(g.t).still && !g.u.screen(g.t).map && g.u.model().still == "drawn");
    g.tap(KR_CW);
    CHECK(!g.u.screen(g.t).still && g.u.screen(g.t).map);
    g.tap(KR_PUSH);
    CHECK(g.u.screen(g.t).still);
}

// Playing a clip: the service does it; the keys say what, the screen says where it is.
static void clips() {
    Rig r;
    r.go(Page::gallery);
    r.send({"items"});
    r.send({"item", "0001", "picture", "12:00", ""});
    r.send({"item", "0002", "clip", "12:01", ""});
    r.send({"itemsend"});
    CHECK(r.u.screen(r.t).soft[L1].text.empty());                   // not until the service has it open
    r.send({"playing", "0002", "0", "20", "0"});
    Screen s = r.u.screen(r.t);
    CHECK(s.soft[L1].text == "PLAY" && s.clip_len == 20 && s.clip_time == "0:00 / 0:20");
    r.tap(L1);
    CHECK(r.last("play") == "play 0002 0 1");
    r.send({"playing", "0002", "7", "20", "1"});
    CHECK(r.u.screen(r.t).soft[L1].text == "PAUSE" && r.u.screen(r.t).soft[L1].lit);
    r.tap(TP);
    CHECK(r.last("play") == "play 0002 7 0");
    r.tap(TR);
    CHECK(r.last("play") == "play 0002 8 0");
    r.tap(TL);
    r.tap(TL);
    CHECK(r.last("play") == "play 0002 6 0");
    r.down(TR);                                                     // held: it goes on stepping
    r.wait(REPEAT_AFTER + 2 * REPEAT_EVERY + 0.05);
    r.up(TR);
    CHECK(r.u.model().clip_pos >= 9);
    r.u.touch(CLIP_BAR.x + CLIP_BAR.w / 2, CLIP_BAR.y + 5, r.t);
    r.collect();
    CHECK(r.last("play") == "play 0002 10 0");
    r.send({"playing", "0002", "20", "20", "0"});
    r.tap(L1);
    CHECK(r.last("play") == "play 0002 0 1");                       // at the end: from the start
    r.tap(TU);                                                      // to the picture: no bar, no PLAY
    CHECK(r.u.screen(r.t).soft[L1].text.empty() && r.u.screen(r.t).clip_len == 0);
    r.tap(TP);
    CHECK(r.u.page() == Page::note);                                // there SELECT is the note
    r.tap(B3);
    r.tap(TD);
    r.send({"playing", "0002", "0", "20", "0"});
    r.tap(B3);
    CHECK(r.u.page() == Page::live && r.last("play") == "play  0 0");
    for (int i = 0; i < 3; i++)
        for (int j = i + 1; j < 3; j++) CHECK(row_rect(Page::gallery, i).y + 25 <= row_rect(Page::gallery, j).y);
    CHECK(CLIP_BAR.y + CLIP_BAR.h <= row_rect(Page::gallery, 0).y);
}

// The sources of the moment played, and a clip on its way to the drive.
static void clip_sources_and_export() {
    Rig r;
    r.go(Page::gallery);
    r.send({"items"});
    r.send({"item", "0001", "picture", "12:00", ""});
    r.send({"item", "0002", "clip", "12:01", ""});
    r.send({"itemsend"});
    r.send({"playing", "0002", "0", "20", "0"});
    CHECK(r.u.screen(r.t).markers.empty());                         // a clip of before they were logged
    r.send({"previewsources", "0002", "2", "1,-0.3,0.1,-40,1,0.03,0,-1", "2,0.25,-0.1,-30,0,10,0,-1"});
    Screen s = r.u.screen(r.t);
    CHECK(s.markers.size() == 2 && s.markers[0].text == "-40 dB  ~1 m" && !s.markers[0].selected && s.markers[1].selected);
    float x, y;
    project(-0.3f, 0.1f, x, y);
    CHECK(std::abs(s.markers[0].x - x) < 0.01f && std::abs(s.markers[0].y - y) < 0.01f);
    r.send({"previewsources", "0002", "0"});                        // nothing heard at that moment
    CHECK(r.u.screen(r.t).markers.empty());
    r.send({"previewsources", "0002", "0", "1,-0.3,0.1,-40,1,0.03,0,-1"});
    r.tap(TU);                                                      // to the picture: its report shows them
    CHECK(r.u.screen(r.t).markers.empty());
    r.tap(TD);

    CHECK(r.u.screen(r.t).soft[R1].text == "EXPORT");
    r.tap(R1);
    CHECK(r.last("export") == "export 0002");
    r.send({"state", "batt=55", "camera=1", "disk=50000", "export=0002:40"});
    s = r.u.screen(r.t);
    CHECK(s.soft[R1].text == "STOP EXPORT");
    CHECK(s.status[s.status.size() - 2].text == "EXPORT 40 %" && s.status.back().text == "BATT 55 %");
    r.tap(R1);
    CHECK(r.last("export_stop") == "export_stop" && r.count("export") == 1);
    r.tap(TU);                                                      // another capture: its own export
    CHECK(r.u.screen(r.t).soft[R1].text == "EXPORT");
    r.tap(B3);
    bool told = false;
    for (const auto& k : r.u.screen(r.t).status) told |= k.text == "EXPORT 40 %";
    CHECK(told);                                                    // seen from the live page too
    for (const auto& k : r.u.screen(r.t + 3).status) CHECK(k.text.rfind("EXPORT", 0) != 0);    // hung: not vouched for
}

// Why there is no sound, as far as the service's network port can tell.
static void link_reasons() {
    Rig r;
    auto says = [&](const std::string& link, const std::string& nomap = "1") {
        r.send({"state", "camera=1", "disk=50000", "batt=55", "nomap=" + nomap, "link=" + link});
        const Screen s = r.u.screen(r.t);
        return s.alerts.empty() ? std::string() : s.alerts.at(0).text + (s.alerts[0].level == Level::warning ? "" : " ?");
    };
    CHECK(says("") == "NO SOUND DATA");
    CHECK(says("missing") == "NO SOUND: NO ARRAY PORT FOUND");
    CHECK(says("off") == "NO SOUND: ARRAY PORT IS OFF");
    CHECK(says("down") == "NO SOUND: NO LINK TO ARRAY, CHECK CABLE");
    CHECK(says("slow:100") == "NO SOUND: ARRAY LINK ONLY 100 MBIT/S");
    CHECK(says("slow:10") == "NO SOUND: ARRAY LINK ONLY 10 MBIT/S");
    CHECK(says("silent") == "NO SOUND: LINK OK, NO DATA FROM ARRAY");
    CHECK(says("down", "0").empty());                               // sound comes: nothing to explain
}

// what the service passes on from the power microcontroller
static void power() {
    Rig r;
    auto say = [&](std::vector<std::string> more) {
        Msg m{"state", "camera=1", "lost=0", "disk=50000"};
        m.words.insert(m.words.end(), more.begin(), more.end());
        r.send(m);
        return r.u.screen(r.t);
    };
    auto bar = [](const Screen& s) { return s.status.back().text; };
    auto alerted = [](const Screen& s, const char* text, Level l) {
        for (const auto& a : s.alerts)
            if (a.text == text) return a.level == l;
        return false;
    };
    CHECK(bar(say({"batt=60", "batt_min=107"})) == "BATT 60 % 107 min");
    CHECK(bar(say({"batt=60", "usb=1", "batt_min=107"})) == "BATT 60 % USB");
    CHECK(bar(say({"usb=1"})) == "USB");
    Screen s = say({"batt=40", "power_warn=low,a-empty"});
    CHECK(alerted(s, "BATTERY LOW", Level::caution) && alerted(s, "BATTERY A EMPTY - CHANGE IT", Level::caution));
    CHECK(s.alerts.size() == 2);
    s = say({"batt=40", "usb=1", "power_warn=b-empty,usb-weak"});
    CHECK(alerted(s, "BATTERY B EMPTY - CHANGE IT", Level::caution));
    CHECK(alerted(s, "CHARGER TOO WEAK - ON BATTERY", Level::caution) && s.alerts.size() == 2);
    CHECK(say({"batt=3", "usb=1"}).alerts.empty());                 // the batteries are not what runs us
    CHECK(alerted(say({"batt=2", "halt=low", "halt_left=28"}), "BATTERY EMPTY - SHUTTING DOWN, 28 s", Level::warning));
    CHECK(alerted(say({"batt=50", "halt=button", "halt_left=30"}), "SHUTTING DOWN, 30 s", Level::warning));
    CHECK(r.u.screen(r.t + 3).alerts.at(0).text == "NO SERVICE");   // no countdown from a hung service
}

static void phrases_and_battery() {
    Rig r;
    r.send({"saved", "0002"});
    r.send({"phrases", "Gas", "\xc3\xbc" "ber"});
    r.tap(L3);
    CHECK(r.u.screen(r.t).rows.size() == 2);                        // a short list is not shown twice
    r.tap(TP);
    r.tap(TD);
    r.tap(TP);
    CHECK(r.u.screen(r.t).entry == "Gas \xc3\xbc" "ber_");
    for (int i = 0; i < 4; i++) r.tap(L2);                          // DELETE CHAR takes a letter, not a byte
    CHECK(r.u.screen(r.t).entry == "Gas _");
    r.send({"phrases"});                                            // the file has gone: the built-in ones
    CHECK(r.u.screen(r.t).rows.size() == 7 && r.u.phrases().at(0) == "leak");
    r.wait(4);
    r.service();
    CHECK(r.u.screen(r.t).alerts.empty());
    r.send({"state", "batt=55", "camera=1", "lost=0", "disk=50000", "phrases=line 3 is too long"});
    CHECK(r.u.screen(r.t).alerts.at(0).text == "PHRASE FILE NOT USED: line 3 is too long");
    CHECK(r.u.screen(r.t).status.back().text == "BATT 55 %");
    CHECK(r.u.screen(r.t + 3).status.back().text == "BATT --");     // a hung service's last word on it
}

static void protocol() {
    Msg a{"note", "7", "50% +\n of it", ""};
    a.blob = std::string("\0\n+3", 4);
    std::string wire = encode(a), part = wire.substr(0, wire.size() - 1);
    Msg b;
    CHECK(!decode(part, b));
    CHECK(decode(wire, b) && b.words == a.words && b.blob == a.blob && wire.empty());
    for (int k = 0; k < NKEYS; k++) {
        CHECK(key_from_name(key_name(Key(k))) == k);
        CHECK(key_from_code(key_code(Key(k))) == k);
    }
}

// A distance is shown only as well as it is known.
static void distances() {
    Rig r;
    auto shown = [&](const char* focus_doubt) {
        r.send({"sources", std::string("1,0,0,-40,") + focus_doubt + ",0,-1"});
        return r.u.screen(r.t).markers.at(0).text;
    };
    CHECK(shown("1.5,0.2") == "-40 dB  ~1.5 m");
    CHECK(shown("1.5,0.3") == "-40 dB  >1 m");                      // 1/distance not known to a third
    CHECK(shown("12.4,0.02") == "-40 dB  ~12 m");
    CHECK(shown("10,0.12") == "-40 dB  >4 m");
    CHECK(shown("0,0.06") == "-40 dB  >16 m");                      // no curvature: far
    CHECK(shown("1,2") == "-40 dB" && shown("0,10") == "-40 dB");   // nothing known
}

int main() {
    distances();
    pages();
    labels();
    trigger();
    presses();
    values();
    directions();
    note_and_gallery();
    alerts_and_touch();
    view();
    report();
    clips();
    clip_sources_and_export();
    link_reasons();
    phrases_and_battery();
    power();
    protocol();
    printf("%d checks, %d failed\n", checks, failed);
    return failed != 0;
}
