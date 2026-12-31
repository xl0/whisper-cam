// SPDX-License-Identifier: MIT
// The camera's user interface without its graphics: keys and service messages in; a description of
// the screen and messages for the service out. No window library, no clock of its own: every call
// that needs the time takes it (CLOCK_MONOTONIC, seconds). The controls: ../../docs/boards/controls.md 9.
#pragma once
#include <cstdint>
#include <deque>
#include <map>
#include <string>
#include <vector>
#include "proto.h"

namespace ui {

// Physical controls, as ../../docs/boards/controls.md has them. L1..L5 and R1..R5 are the soft keys
// beside the screen, top to bottom, B1..B5 those under it, left to right; KL, KR the knobs at the lower
// corners; T1, T2 the trigger's stages; TU..TR the thumb stick and TP its select key.
enum Key {
    L1, L2, L3, L4, L5, R1, R2, R3, R4, R5, B1, B2, B3, B4, B5,
    KL_CCW, KL_CW, KL_PUSH, KR_CCW, KR_CW, KR_PUSH,
    T1, T2, TU, TD, TL, TR, TP,
    NKEYS
};
const char* key_name(Key k);
int key_from_name(const std::string& name);          // -1: no such key
// The key board is a USB HID keyboard: the Linux input code (KEY_*) of each key and the modifier it
// is sent with, and back.
struct Code { int evdev; bool shift, ctrl; };
Code key_code(Key k);
int key_from_code(Code c);                           // -1: not one of ours

enum class Page { live, setup, gallery, confirm, note };
const char* page_name(Page p);

enum class Act {
    none,
    freeze, capture, note, rec, listen, gallery, scene, focus, floor, volume, view, setup, live,
    band_down, band_up, band_width, band_full, value_down, value_up, value_reset,
    source_prev, source_next, narrow, widen, trigger, trigger_full,
    row_up, row_down, change_down, change_up, item_prev, item_next, del, confirm_del, keep,
    leave, export_item, spell, erase, space, done, cancel, wheel_prev, wheel_next, add,
    play, step_back, step_on, item_ok,
};

// What a key does on a page, with the hand on the grip the right one (else L and R are exchanged).
struct Bind {
    Key k;
    Act act;
    const char* label;       // soft keys: what stands beside it; others: for the manual and the hints
    Act held = Act::none;    // if not none: `act` on release, `held` after LONG_PRESS
    bool repeats = false;    // held down, it acts again and again
};
const std::vector<Bind>& bindings(Page p);

constexpr double LONG_PRESS = 0.6, REPEAT_AFTER = 0.5, REPEAT_EVERY = 0.15;
constexpr double KNOB_BORROWED = 8;          // s of rest after which the value knob is range again

// The layout of the 1280 x 800 screen, for the view and for touch. Each soft label stands where its
// key is: side keys 20 mm apart, bottom keys 30 mm, on a 172 x 108 mm picture (controls.md 2).
struct Rect { int x, y, w, h; };
constexpr int WIDTH = 1280, HEIGHT = 800, SOFT_KEYS = 15;
constexpr Rect STATUS_BAR{150, 0, 980, 44}, PICTURE{150, 44, 980, 551}, SPECTRUM{150, 600, 980, 92},
    HINTS{150, 696, 980, 50};
Rect soft_rect(Key k);                       // of L1..B5
Rect knob_rect(int column);                  // 0 left, 1 right
// Line i of the list on a page that has one (Screen.rows); the view draws it there, touch() hits it.
Rect row_rect(Page p, int i);
// The position bar of a clip in the gallery: a touch on it goes there.
constexpr Rect CLIP_BAR{PICTURE.x, SPECTRUM.y, PICTURE.w - 190, 18};
// Where SETUP draws the two QR codes of the phone page: each with its quiet zone, a title over it and
// lines of text under it.
constexpr Rect CODE_BOX[2] = {{230, 144, 330, 330}, {720, 144, 330, 330}};
// The camera model: a direction (as the maps have it) to a screen pixel inside PICTURE, and back.
// The one place for lens and alignment: a placeholder, a pinhole on the array's axis, the camera
// picture (16:9, whatever its size) stretched over PICTURE. Calibration replaces project/unproject.
constexpr float HFOV_DEG = 105;              // of the camera; not yet calibrated
bool project(float ux, float uy, float& x, float& y);      // false: outside the picture
void unproject(float x, float y, float& ux, float& uy);

enum class Level { plain, advisory, caution, warning };
struct Text { std::string text; Level level = Level::plain; };
struct Label {                                                   // empty text: the key does nothing
    std::string text, value;
    bool lit = false;                                            // what it switches is on
    bool down = false;                                           // the key is held, and does something
};
struct Marker {
    int id = 0;
    float ux = 0, uy = 0;
    std::string text;
    bool selected = false, echo = false, outside = false;
    float x = 0, y = 0;                  // on the screen, held inside PICTURE
    bool in = true;                      // false: the direction is outside the picture
};
struct Row { std::string text, value; bool cursor = false; };
// A QR code on the screen, in screen pixels: a white square with black rectangles on it.
struct QrPanel {
    std::string title;
    Rect light{};
    std::vector<Rect> dark;
    std::vector<std::string> lines;      // what the code says, to be typed by hand
};

// Everything to show, apart from the camera picture, the map and the spectrum (see Model).
struct Screen {
    Page page = Page::live;
    Label soft[SOFT_KEYS];           // L1..B5 as mounted
    Label knob[2];                   // left, right
    std::vector<Text> status;        // the bar: mode, band, focus, range, recording, battery
    std::vector<Text> alerts;        // the most urgent first
    bool picture = false, map = false, spectrum = false;
    std::string blank;                   // words for the picture area without a camera picture; "": there is one
    std::string spectrum_of;             // whose spectrum it is
    std::vector<Marker> markers;
    std::vector<std::string> list;   // of sources, beside the picture
    std::string title;
    std::vector<Row> rows;           // setup, gallery, note
    std::vector<QrPanel> codes;      // setup, on PHONE ACCESS while it is on: join, open the page
    std::string entry;               // the note being written
    std::string hints;               // what the grip does
    float range_db = 10, floor_db = -1000, band_lo = 0, band_hi = 0;
    bool still = false;                  // gallery: the picture is the report picture, not stretched
    double clip_pos = 0, clip_len = 0;   // len > 0: a clip is open; its position bar
    std::string clip_time;               // "0:03 / 1:20"
};
std::string describe(const Screen& s);       // as text, one item a line

struct Source { int id; float ux, uy, level_db, focus, doubt; bool outside; int echo_of; };
struct Grid {                // direction cosines -span..span, value at [iy * nx + ix], +y up
    int nx = 0, ny = 0;
    float span_x = 0, span_y = 0;
    float threshold = 0;     // levels below this (linear) are noise: nothing is drawn there
    std::vector<float> levels, sharp;
};
struct Spectrum { float bin0 = 0, bin = 0; std::vector<float> db; };
struct Item { std::string id, kind, when, note; };

struct Model;
struct Still;
// The map of the screen's page as colours, w x h pixels spread over PICTURE: RGBA, not premultiplied,
// by rows from the top. Empty if the screen shows no map.
std::vector<uint8_t> map_image(const Screen& s, const Model& m, int w, int h);

// The camera's own Wi-Fi and the page on it, while phone access is on; else all empty.
struct Phone { std::string ssid, password, page; };

// What the service has told us.
struct Model {
    std::map<std::string, std::string> settings = default_settings();
    std::map<std::string, std::string> state;
    double state_time = 0;
    std::vector<Source> sources;
    Grid map, preview_map;
    Spectrum all, beam;              // of the array; of the selected source
    std::string frame, preview;      // JPEG; `frame` is the one that belongs to `map` by host time
    // count the changes, so that a view decodes and colours only what is new
    unsigned frame_serial = 0, preview_serial = 0, map_serial = 0, preview_map_serial = 0;
    std::string preview_id, still;   // of the gallery: whose preview it is, and its report picture
    std::string clip;                // the clip the service has open for playing
    double clip_pos = 0, clip_len = 0;
    bool clip_run = false;
    std::vector<Source> clip_sources;    // of the moment played; the selected id first in the message
    int clip_selected = 0;
    std::vector<std::string> phrases;    // of the owner's file; empty: the built-in ones
    Phone phone;
    std::vector<Item> items;
};

// The report picture of a capture, to be drawn by whoever has a font: the camera picture, over it the
// map (map_image(screen, model, ..)) and the markers, under it the lines.
struct Still {
    std::string id, note;            // the note as drawn: the service refuses the picture if it changed
    std::string picture;             // JPEG; empty: there was no camera
    Screen screen;                   // markers (every one with its text), range and floor
    Model model;                     // the captured map and settings
    std::vector<std::string> lines;
};
// The same from a capture's meta (its "sources" and "selected" among it) and map file: the lines are
// the time it was made and its name, the settings, and the note if there is one.
Still make_still(const std::string& id, std::map<std::string, std::string> meta, const std::string& map);

class Ui {
public:
    // A report picture is wanted (a capture was saved or its note changed): fills `s`, once. Draw it
    // and hand the JPEG back to still_done().
    bool take_still(Still& s);
    void still_done(const Still& s, const std::string& jpeg);

    void key(Key k, bool down, double t);
    void tick(double t);                             // long press, repeat, time-outs
    void release_all() { held.clear(); }             // the key board went away
    void message(const Msg& m, double t);            // from the service
    void disconnected();                             // the link is gone: forget what it told
    std::vector<Msg> take();                         // for the service
    Screen screen(double t) const;
    const Model& model() const { return m; }
    Page page() const { return page_; }
    int selected() const { return selected_; }

    // Touch and a USB keyboard: extras, everything here can be done with keys.
    void touch(int x, int y, double t);
    void drag_band(int x0, int x1, double t);        // across the spectrum
    // A finger that went down at x0,y0 and is at x,y: a drag over the spectrum sets the band as it
    // goes; lifted close to where it went down it is a touch there.
    void stroke(int x0, int y0, int x, int y, bool lifted, double t);
    void type(const std::string& text);              // into the note
    bool typing() const { return page_ == Page::note; }   // a keyboard's letters are text, not keys
    const std::vector<std::string>& phrases() const;

private:
    struct Down { const Bind* bind; double since, next; bool done; };
    Model m;
    std::vector<Msg> out;
    std::map<int, Down> held;
    Page page_ = Page::live, note_from = Page::live;
    int selected_ = 0, chosen = 0;                   // chosen: by the user; 0 = the loudest
    bool frozen = false, recording = false, listening = false;
    Act knob = Act::none;                            // what borrows the value knob
    double knob_until = 0, now = 0;
    bool width_mode = false, spelling = false;
    int row = 0, item = 0, wheel = 0;
    std::string entry, note_id, last_saved;
    // Camera frames of the last half second: maps lag the picture, which is held back as much.
    std::deque<std::pair<double, std::string>> frames;
    double lag = 0;
    int behind = 0;                  // frames the picture is held back
    bool dragging = false;
    bool looking = false;                            // gallery: the range knob has asked for the map itself
    // report pictures: those waiting, the one whose files are being fetched, what has come of it
    std::deque<std::string> stills;
    std::string still_id;
    std::map<std::string, std::string> still_files;
    double still_since = 0;
    Text notice;                                     // what has just happened
    double notice_until = 0;

    Key mirrored(Key k) const;
    const Bind* bound(Key k) const;                  // k as mounted
    bool enabled(Act a) const;
    void act(Act a, double pressed);
    void go(Page p);
    void send(Msg msg) { out.push_back(std::move(msg)); }
    void set(const std::string& key, const std::string& value);
    double setting(const std::string& key) const;
    std::string setting_text(const std::string& key) const { return m.settings.at(key); }
    void band(double lo, double hi);
    void turn(int dir);                              // the value knob
    void change_row(int dir);
    void select();
    void show_item();
    void note_add();
    void pick_frame();
    void want_still(const std::string& id);
    bool exporting() const;
    void fetch_still();
    const Item* current_item() const;
    void play(double pos, bool run);
};

}
