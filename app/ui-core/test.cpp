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
        send({"sources", "1,-0.3,0.1,-40,1,0,-1", "2,0.25,-0.1,-30,0,0,-1"});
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
    r.send({"sources", "2,0.25,-0.1,-30,0,0,-1"});                   // the chosen one has gone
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
    r.send({"sources", "1,-0.3,0.1,-40,1,0,-1", "2,0.25,-0.1,-30,0,0,-1", "3,0,0,-35,0,0,-1"});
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

int main() {
    pages();
    labels();
    trigger();
    presses();
    values();
    directions();
    note_and_gallery();
    alerts_and_touch();
    protocol();
    printf("%d checks, %d failed\n", checks, failed);
    return failed != 0;
}
