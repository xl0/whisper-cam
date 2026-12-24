/* SPDX-License-Identifier: MIT */
/* power.c against a model of the circuit around it (docs/power.md), 1 ms a step: scripted stories,
 * then random ones with invariants checked at every step.  test.sh [runs] */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "power.h"

/* ---- the world ---- */
typedef struct {
    /* pack and dock */
    int pack, ocv, pack_mohm, rise, fall, ovp;  /* the eFuse's thresholds: this unit's */
    double drain;                               /* mV/s at 1 A */
    double temp;
    int ntc_broken;                             /* 0 fine, 1 open, 2 shorted */
    int vbus;
    int button;
    /* faults */
    int short_rail, ina_dead, nonsense;         /* nonsense: ms left of random readings */
    /* host */
    int host_boots;                             /* 0 never, 1 with 12 V, 2 only by its power key */
    int host_obeys, boot_ms, down_ms;
    int host, host_timer;                       /* 0 off, 1 booting, 2 up, 3 shutting down */
    char host_line[200];
    int host_line_n;
    /* circuit */
    int efuse, rail_age, alive, asleep;
    int no_stop;                                /* IWDG_STOP left set: the clock never stops */
    double th;
    double g_th, g_out, g_vbus;                 /* each divider's error, as a factor */
    int efuse_mohm, out_leak;                   /* this unit's eFuse; pin leakage on PA5, mV */
    int th_leak;                                /* pin leakage on PA4, mV at TH */
    /* the microcontroller */
    pw mcu;
    pw_cfg flash;
    int latch;
    uint32_t mcu_ms;
    pw_in in;
    pw_out out;
    int live;                                   /* live.c takes the lines */
    /* observations */
    long t;
    int states_seen, whys_seen[2 + PW_SOURCE], keys, lines, bad_lines;
    char last[200];                             /* last status or reply line */
} world;

static unsigned rng = 1;
static int rnd(int n) {
    rng ^= rng << 13, rng ^= rng >> 17, rng ^= rng << 5;
    return (int)(rng % (unsigned)n);
}

static long failures, run_no = -1;
static const char *story = "";
#define CHECK(ok) check(w, (ok), #ok, __LINE__)
static void check(const world *w, int ok, const char *what, int line) {
    if (ok) return;
    if (++failures <= 20)
        printf("FAIL %s run %ld t=%ld ms, line %d: %s  [state %d why %d pack %d vbus %d last \"%s\"]\n", story, run_no,
               w->t, line, what, w->mcu.state, w->mcu.why, w->pack ? w->ocv : 0, w->vbus, w->last);
}

static void reset_mcu(world *w, int latched) {
    pw_init(&w->mcu, &w->flash, latched);
    w->mcu_ms = 0;
    w->asleep = 0;
    memset(&w->out, 0, sizeof w->out);
    w->out.shdn_low = 1;
}

static void new_world(world *w) {
    memset(w, 0, sizeof *w);
    w->pack = 1;
    w->ocv = 19500;
    w->pack_mohm = 150;
    w->rise = 16900;
    w->fall = 15500;
    w->ovp = 22400;
    w->temp = 20;
    w->host_boots = 1;
    w->host_obeys = 1;
    w->boot_ms = 800;
    w->down_ms = 3000;
    w->flash.cal_q16 = 65536;
    w->alive = 1;
    w->latch = 0;
    w->g_th = w->g_out = w->g_vbus = 1;
    w->efuse_mohm = 150;
    reset_mcu(w, 0);
}

static int load_ma(const world *w) {
    if (!w->out.en5) return 0;
    return 300 + (w->out.en12 ? 500 : 0) + (w->host == 2 ? 700 : 0);
}

static int pack_terminal(const world *w) {
    if (!w->pack) return 0;
    const int from_pack = w->vbus >= 13500 && !w->out.usb_off ? 0 : load_ma(w);
    const int v = w->ocv - from_pack * w->pack_mohm / 1000;
    return v < 0 ? 0 : v;
}

static int noise(int mv) { return mv < 30 ? mv : mv + rnd(41) - 20; }

/* what the host's service does with a line */
static void host_hears(world *w, char c) {
    if (c == '\r') return;
    if (c != '\n') {
        if (w->host_line_n < (int)sizeof w->host_line - 1) w->host_line[w->host_line_n++] = c;
        return;
    }
    w->host_line[w->host_line_n] = 0;
    w->host_line_n = 0;
    const char *l = w->host_line, *star = strrchr(l, '*');
    w->lines++;
    if (l[0] != '$' || !star || strlen(star) != 3 ||
        (int)strtol(star + 1, 0, 16) != pw_checksum(l + 1, (int)(star - l) - 1))
        w->bad_lines++;
    strcpy(w->last, l);
    if (strstr(l, "state=halt") && w->host_obeys && w->host == 2) w->host = 3, w->host_timer = w->down_ms;
}

static void step(world *w) {
    w->t++;
    const int term = pack_terminal(w);

    /* the pack's eFuse */
    if (w->out.shdn_low || term >= w->ovp) w->efuse = 0;
    else if (term >= w->rise) w->efuse = 1;
    else if (term < w->fall) w->efuse = 0;
    const int fed = w->vbus >= 13500 && !w->out.usb_off ? 0 : load_ma(w);
    const int after = w->efuse ? term - fed * w->efuse_mohm / 1000 : 0;

    /* mux and converters */
    const int usb_feeds = w->vbus >= 13500 && !w->out.usb_off;
    const int rail_in = usb_feeds ? w->vbus : after;
    if (w->out.en5 && rail_in >= 11000) w->rail_age++;
    else w->rail_age = 0;
    const int rail_ok = w->out.en12 && w->rail_age > 140 && !w->short_rail;

    /* host */
    const int has12 = w->out.en12 && w->rail_age > 130 && !w->short_rail;
    if (!has12) w->host = 0, w->host_timer = 0;
    else if (w->host == 0 && w->host_boots == 1 && w->host_timer == 0) w->host = 1, w->host_timer = w->boot_ms;
    if (w->out.host_key && w->host == 0 && has12 && w->host_boots) w->host = 1, w->host_timer = w->boot_ms;
    if (w->host == 1 && --w->host_timer <= 0) w->host = 2;
    if (w->host == 3 && --w->host_timer <= 0) w->host = 0, w->host_timer = -1;  /* stays down until powered again */

    /* the pack runs down */
    if (w->pack && !usb_feeds && w->t % 100 == 0) w->ocv -= (int)(w->drain * load_ma(w) / 1000 / 10);

    /* thermistor wire, with its RC */
    const double r = w->ntc_broken == 1 ? 1e9 : w->ntc_broken == 2 ? 10 :
                     10000 * exp(3435 * (1 / (w->temp + 273.15) - 1 / 298.15));
    const double low = w->out.ntc_test ? 2199 : 5520000;
    w->th += (term * low / (low + r) - w->th) / 7;

    const int alive = (w->pack && term > 6000) || w->vbus > 6000;
    if (!alive) {
        w->alive = 0;
        memset(&w->out, 0, sizeof w->out);
        w->out.shdn_low = 1;
        return;
    }
    if (!w->alive) w->alive = 1, w->latch = 0, reset_mcu(w, 0);     /* RAM lost with the supply */
    if (w->asleep) {                            /* Stop: only the button's falling edge */
        if (!w->button) return;
        w->asleep = 0;
    }

    pw_in *in = &w->in;
    in->button = (uint8_t)w->button;
    in->host_on = w->host == 2 || w->host == 3;
    in->rail_ok = (uint8_t)rail_ok;
    in->th_mv = noise((int)(w->th * w->g_th) + w->th_leak);
    in->out_mv = noise((int)(after * w->g_out) + (after ? w->out_leak : 0));
    in->vbus_mv = noise((int)(w->vbus * w->g_vbus));
    if (w->t % 10 == 0) {
        in->ina_ok = !w->ina_dead;
        in->ma = usb_feeds || w->efuse ? load_ma(w) : 0;
        in->array_ok = 1, in->array_dc = 312;
    }
    pw_in seen = *in;
    if (w->nonsense) {
        w->nonsense--;
        seen.th_mv = rnd(80000) - 20000, seen.out_mv = rnd(80000) - 20000;
        seen.vbus_mv = rnd(80000) - 20000, seen.ma = rnd(200000) - 100000, seen.array_dc = rnd(100000) - 50000;
        if (rnd(2)) seen.ina_ok = (uint8_t)rnd(2), seen.rail_ok = (uint8_t)rnd(2), seen.host_on = (uint8_t)rnd(2);
    }
    pw_step(&w->mcu, &seen, &w->out, ++w->mcu_ms);
    w->in.host_on = seen.host_on;
    w->latch = w->out.latched;
    if (w->out.save) w->flash = w->mcu.cfg;
    w->states_seen |= 1 << w->mcu.state;
    if (w->mcu.why <= PW_SOURCE) w->whys_seen[w->mcu.why]++;

    if (w->t % 16 == 0 && !w->live) {           /* one line now and then, as the UART drains */
        char line[160];
        const int n = pw_tx(&w->mcu, line, sizeof line);
        CHECK(n >= 0 && n < (int)sizeof line);
        for (int i = 0; i < n && w->out.tx_on; i++) host_hears(w, line[i]);
    }
    if (w->out.sleep && !w->no_stop) w->asleep = 1;
}

static void run(world *w, long ms) { while (ms-- > 0) step(w); }
static void press(world *w, long ms) { w->button = 1; run(w, ms); w->button = 0; run(w, 50); }
static void type(world *w, const char *s) { while (*s) pw_rx(&w->mcu, *s++); run(w, 100); }
static int off(const world *w) { return !w->out.en5 && !w->out.en12 && w->out.shdn_low; }
static int on(const world *w) { return w->out.en5 && w->out.en12 && !w->out.shdn_low; }
/* press, and wait until the host is up and has been seen */
static void start(world *w) { run(w, 1100); press(w, 500); run(w, 3000); }
static int said(world *w, const char *part) { return strstr(w->last, part) != 0; }

/* everything that draws current with the unit off; the USB disconnect of a rail fault is meant to */
static int dark(const world *w) {
    return off(w) && !w->out.led_red && !w->out.led_green && !w->out.cp2 && !w->out.ntc_test && !w->out.host_key;
}

/* The millisecond counter comes round: for every time the firmware holds, pass the moment 2^32 ms
 * after it, the clock running on in steps no longer than 2^28 ms. */
static void wrap(world *w, const char *what) {
    story = what;
    const pw_state entry = w->mcu.state;
    for (int i = 0; i < 9; i++) {
        const uint32_t held[] = {w->mcu.since, w->mcu.off_at, w->mcu.key_at, w->mcu.btn_at, w->mcu.btn_raw_at,
                                 w->mcu.host_down_at, w->mcu.status_at, w->mcu.low_warn_since, w->mcu.ntc_at};
        const uint32_t to = held[i] - 1000;
        while (to - w->mcu_ms > 1u << 28) w->mcu_ms += (1u << 28) - 3000, run(w, 3000);
        w->mcu_ms = to - 1;
        const pw_state state = w->mcu.state;
        const pw_out was = w->out;
        int changed = 0, keys = 0;
        for (int t = 0; t < 4000; t++) {
            step(w);
            changed |= w->mcu.state != state || w->out.en5 != was.en5 || w->out.en12 != was.en12 ||
                       w->out.shdn_low != was.shdn_low || w->out.led_red != was.led_red;
            keys += w->out.host_key;
        }
        CHECK(!changed && !keys && w->mcu.state == entry);      /* the jumps changed nothing either */
    }
}

static void long_times(world *w) {
    new_world(w);
    w->pack = 0, w->vbus = 15000, w->host_boots = 0;
    start(w);
    run(w, 5000);                               /* the one key pulse is over */
    wrap(w, "wrap: on USB, no host");
    press(w, 500);
    CHECK(off(w));

    new_world(w);
    start(w);
    wrap(w, "wrap: on the pack, host up");
    w->ocv = 17100, run(w, 3000);
    wrap(w, "wrap: low pack warned");
    press(w, 500);
    run(w, 5000);
    CHECK(off(w));

    new_world(w);
    w->no_stop = 1;
    start(w);
    press(w, 500);
    run(w, 70000);
    wrap(w, "wrap: off, awake");
    story = "press at the wrap";
    w->mcu_ms = w->mcu.off_at - 700;
    press(w, 700);
    run(w, 3000);
    CHECK(on(w));
    w->button = 1, run(w, 7000);
    CHECK(off(w));
    wrap(w, "wrap: off, button stuck");

    new_world(w);
    w->no_stop = 1;
    start(w);
    w->short_rail = 1, run(w, 70000);
    wrap(w, "wrap: latched");

    story = "a latched fault goes dark";
    new_world(w);
    start(w);
    w->fall = 20000, w->rise = 20100;
    run(w, 1000);
    CHECK(w->out.led_red && !w->asleep);
    run(w, 300000);
    CHECK(w->mcu.state == PW_FAULT && dark(w) && w->asleep);
    w->fall = 15500, w->rise = 16900;
    press(w, 100);                              /* too short to start: shows why it is off */
    CHECK(w->mcu.state == PW_FAULT && w->out.led_red);
    run(w, 90000);
    CHECK(w->mcu.state == PW_FAULT && dark(w) && w->asleep);
    press(w, 700);
    run(w, 2000);
    CHECK(on(w));

    story = "thermistor on dividers that are off";
    for (int i = 0; i < 8; i++) {
        new_world(w);
        w->g_out = i & 1 ? 1.06 : 0.94;         /* a pack reading far off must not move it */
        w->g_th = i & 2 ? 1.02 : 0.98;          /* 1 % resistors */
        w->ocv = i & 4 ? 20500 : 18500;
        w->temp = 20;
        start(w);
        w->temp = 55;
        run(w, 4100);
        CHECK(abs(w->mcu.ntc_c - 55) <= 2);
    }
    for (int leak = -330; leak <= 330; leak += 660) {       /* 70 nA on PA4: "a few K" */
        new_world(w);
        w->th_leak = leak;
        start(w);
        w->temp = 55;
        run(w, 4100);
        CHECK(w->mcu.ntc == 1 && abs(w->mcu.ntc_c - 55) <= 5);
    }

    story = "the pack is read behind its eFuse";
    for (int dead = 0; dead < 2; dead++) {
        new_world(w);
        w->ina_dead = dead;
        start(w);
        run(w, 3000);
        const int pack = pack_terminal(w), drop = load_ma(w) * w->efuse_mohm / 1000;
        CHECK(drop > 150 && abs(w->mcu.pack_mv - (dead ? pack - drop : pack)) <= 60);
    }

    story = "a source fault stays one over a reset";
    new_world(w);
    start(w);
    w->fall = 20000, w->rise = 20100;
    run(w, 100);
    reset_mcu(w, w->latch);
    run(w, 100);
    CHECK(w->mcu.state == PW_FAULT && w->mcu.why == PW_SOURCE && !w->out.usb_off);
}

/* ---- stories ---- */
static void stories(world *w) {
    story = "start and halt";
    new_world(w);
    run(w, 2000);
    CHECK(off(w) && w->asleep);
    press(w, 200);                              /* too short */
    run(w, 1000);
    CHECK(off(w));
    w->button = 1, run(w, 340);
    CHECK(!w->out.shdn_low && !w->out.en5);     /* looking first */
    run(w, 310);
    CHECK(w->out.en5);
    run(w, 100);
    CHECK(w->out.en12);
    w->button = 0;
    run(w, 3000);
    CHECK(on(w) && w->host == 2 && w->out.led_green && !w->out.led_red && w->out.cp2);
    CHECK(said(w, "state=on") && said(w, "src=pack") && said(w, "batt=") && said(w, "temp=20") && w->bad_lines == 0);
    CHECK(said(w, "array=312") && said(w, "mv=19"));
    press(w, 500);
    run(w, 40);
    CHECK(said(w, "state=halt why=button left=") && on(w));
    run(w, 2000);
    CHECK(on(w));                               /* the host is still writing */
    run(w, 1700);
    CHECK(off(w) && !w->out.led_red);
    press(w, 500);                              /* at once again: still within the second, or just past it */
    run(w, 2000);
    CHECK(on(w) == (w->mcu.state == PW_ON));

    story = "restart waits a second";
    new_world(w);
    start(w);
    w->button = 1, run(w, 6200);
    CHECK(off(w));
    run(w, 3000);
    CHECK(off(w));                              /* still held: nothing more */
    w->button = 0, run(w, 30);
    long rose = -1;
    w->button = 1;
    for (int i = 0; i < 1500 && rose < 0; i++) { step(w); if (w->out.en5) rose = i; }
    CHECK(rose >= 300);

    story = "host needs its power key";
    new_world(w);
    w->host_boots = 2;
    run(w, 1100);
    press(w, 700);
    run(w, 2500);
    CHECK(w->host == 0 && !w->out.host_key);
    int pulse = 0;
    for (int i = 0; i < 2000; i++) step(w), pulse += w->out.host_key;
    CHECK(pulse == PW_KEY_PULSE);
    CHECK(w->host == 2);

    story = "host never comes";
    new_world(w);
    w->host_boots = 0;
    start(w);
    pulse = 0;
    for (int i = 0; i < 60000; i++) step(w), pulse += w->out.host_key;
    CHECK(pulse == PW_KEY_PULSE && on(w));
    press(w, 500);                              /* nobody to tell: off at once */
    CHECK(off(w));

    story = "host never halts";
    new_world(w);
    w->host_obeys = 0;
    start(w);
    press(w, 500);
    run(w, 29300);
    CHECK(on(w) && said(w, "state=halt") && said(w, "left=1"));
    run(w, 1700);
    CHECK(off(w));
    story = "host's 3.3 V dips while halting";
    new_world(w);
    w->host_obeys = 0;
    start(w);
    press(w, 500);
    w->host = 1, w->host_timer = 350;
    run(w, 1000);
    CHECK(on(w));
    w->host = 1, w->host_timer = 700;           /* and is gone for longer */
    run(w, 600);
    CHECK(off(w));

    story = "hold 6 s";
    new_world(w);
    w->host_obeys = 0;
    start(w);
    w->button = 1;
    run(w, 5900);
    CHECK(on(w));
    run(w, 200);
    CHECK(off(w));
    story = "hold 6 s while halting";
    new_world(w);
    w->host_obeys = 0;
    start(w);
    press(w, 500);
    w->button = 1, run(w, 6100);
    CHECK(off(w));
    story = "held from the start";
    new_world(w);
    run(w, 1100);
    w->button = 1, run(w, 6100);
    CHECK(off(w));
    run(w, 60000);
    CHECK(off(w) && !w->asleep);

    story = "host shuts itself down";
    new_world(w);
    start(w);
    w->host = 3, w->host_timer = 10;
    run(w, 4000);
    CHECK(on(w));                               /* a reboot gets this long */
    run(w, 2000);
    CHECK(off(w));

    story = "pack low";
    new_world(w);
    start(w);
    w->ocv = 17100;                             /* 16.9 V at the terminals */
    run(w, 1500);
    CHECK(on(w) && w->out.led_red && said(w, "warn=low"));
    w->ocv = 16400;
    run(w, 4500);
    CHECK(said(w, "state=on"));
    run(w, 1500);
    CHECK(said(w, "state=halt why=low"));
    run(w, 5000);
    CHECK(off(w));
    press(w, 500);
    run(w, 1000);
    CHECK(off(w) && w->mcu.state == PW_REFUSED);
    story = "too low to start";
    new_world(w);
    w->ocv = 16000;
    run(w, 1100);
    press(w, 700);
    CHECK(w->mcu.state == PW_REFUSED && w->mcu.why == PW_LOW && off(w));
    int blinks = 0;
    for (int i = 0, was = w->out.led_red; i < 1500; i++) step(w), blinks += w->out.led_red != was, was = w->out.led_red;
    CHECK(blinks >= 4 && !w->out.led_green);
    story = "eFuse does not turn on";
    new_world(w);
    w->ocv = 17000, w->rise = 17400;
    run(w, 1100);
    press(w, 700);
    CHECK(w->mcu.state == PW_REFUSED && off(w));

    story = "eFuse gives out";
    new_world(w);
    start(w);
    w->fall = 20000, w->rise = 20100;
    run(w, 30);
    CHECK(off(w) && w->mcu.state == PW_FAULT && w->mcu.why == PW_SOURCE && w->out.led_red && !w->out.usb_off);
    w->fall = 15500, w->rise = 16900;           /* the pack recovers */
    run(w, 30000);
    CHECK(off(w) && w->mcu.state == PW_FAULT && w->out.led_red);
    reset_mcu(w, w->latch);                     /* a watchdog reset does not forget */
    run(w, 100);
    CHECK(w->mcu.state == PW_FAULT && w->out.led_red && off(w));
    run(w, 2000);
    press(w, 600);
    run(w, 1000);
    CHECK(on(w));

    story = "rail eFuse trips";
    new_world(w);
    start(w);
    w->vbus = 15000;
    run(w, 100);
    w->short_rail = 1;
    run(w, 5);
    CHECK(off(w) && w->mcu.why == PW_RAIL && w->out.usb_off && w->out.led_red);
    run(w, 30000);
    CHECK(off(w) && w->out.usb_off);
    story = "short at start";
    new_world(w);
    w->short_rail = 1;
    run(w, 1100);
    press(w, 700);
    run(w, 1000);
    CHECK(off(w) && w->mcu.state == PW_FAULT && w->mcu.why == PW_RAIL);

    story = "pack pulled without USB";
    for (int at = 0; at <= 5000; at += 7) {     /* at every stage of a start and a run */
        new_world(w);
        run(w, 1100);
        w->button = 1;
        run(w, at);
        w->pack = 0;
        w->button = at < 700;
        run(w, 1);
        CHECK(off(w));
        w->button = 0;
        run(w, 2000);
        w->pack = 1;
        run(w, 10000);
        CHECK(off(w));                          /* comes back: waits for a press */
    }
    story = "pack pulled while halting";
    new_world(w);
    w->host_obeys = 0;
    start(w);
    press(w, 500);
    w->pack = 0, run(w, 5), w->pack = 1, run(w, 10000);
    CHECK(off(w));

    story = "USB only";
    new_world(w);
    w->pack = 0, w->vbus = 15000;
    start(w);
    CHECK(on(w) && said(w, "src=usb") && !said(w, "temp=") && !w->out.led_red);
    run(w, 30000);
    CHECK(on(w));
    w->vbus = 0, run(w, 10);
    CHECK(off(w));
    story = "USB at 12 V and no pack";
    new_world(w);
    w->pack = 0, w->vbus = 12000;
    run(w, 1100);
    press(w, 700);
    CHECK(off(w) && w->mcu.state == PW_REFUSED);
    story = "USB unplugged with a pack";
    new_world(w);
    w->vbus = 20000;
    start(w);
    w->vbus = 0;
    run(w, 3000);
    CHECK(on(w) && said(w, "src=pack"));
    story = "USB holds a low pack";
    new_world(w);
    w->ocv = 15000, w->vbus = 15000;
    start(w);
    run(w, 20000);
    CHECK(on(w) && !w->out.led_red);

    story = "hot pack";
    new_world(w);
    start(w);
    w->temp = 57;
    run(w, 3000);
    CHECK(on(w) && w->out.led_red && said(w, "warn=hot"));
    w->temp = 63;
    run(w, 2500);
    CHECK(said(w, "state=halt why=hot"));
    run(w, 5000);
    CHECK(off(w));
    run(w, 2000);
    press(w, 700);
    CHECK(w->mcu.state == PW_REFUSED && w->mcu.why == PW_HOT);
    story = "thermistor wire breaks";
    new_world(w);
    start(w);
    w->ntc_broken = 1;
    run(w, 7000);
    CHECK(said(w, "state=on") && !said(w, "temp="));
    run(w, 5000);
    CHECK(said(w, "why=ntc") || (off(w) && w->mcu.why == PW_NTC));
    for (int broken = 1; broken <= 2; broken++) {
        story = "no thermistor at the start";
        new_world(w);
        w->ntc_broken = broken;
        run(w, 1100);
        press(w, 700);
        CHECK(w->mcu.state == PW_REFUSED && w->mcu.why == PW_NTC);
        run(w, 5000);
        type(w, "$x\n");                        /* wakes nothing */
        press(w, 100);
        story = "dock declared without one";
        w->flash.ntc_off = 1;
        reset_mcu(w, 0);
        start(w);
        CHECK(on(w) && !said(w, "temp="));
    }
    for (int t = -20; t <= 85; t += 5) {
        story = "thermistor reading";
        new_world(w);
        w->temp = 20;
        start(w);
        w->temp = t > 58 ? 20 : t;
        run(w, 4100);
        CHECK(t > 58 || abs(w->mcu.ntc_c - t) <= 2);
    }

    story = "gauge";
    new_world(w);
    w->flash.cap_mah = 4000;
    reset_mcu(w, 0);
    start(w);
    run(w, 3000);
    CHECK(w->mcu.pct >= 64 && w->mcu.pct <= 74 && said(w, "batt=") && said(w, "min=") && said(w, "ma=1500"));
    for (int i = 0; i < 6; i++) w->host = 1, w->host_timer = 700, run(w, 2000);     /* load steps */
    run(w, 100);
    CHECK(said(w, "mohm=1") && w->mcu.mohm >= 100 && w->mcu.mohm <= 200);
    w->drain = 40;
    const int before = w->mcu.pct;
    run(w, 30000);
    CHECK(w->mcu.pct < before - 10);
    story = "weak pack";
    new_world(w);
    w->pack_mohm = 700;
    start(w);
    for (int i = 0; i < 6; i++) w->host = 1, w->host_timer = 700, run(w, 2000);
    CHECK(on(w) && w->out.led_red && said(w, "warn=weak"));
    w->pack_mohm = 1300;
    for (int i = 0; i < 12 && w->mcu.state == PW_ON; i++) w->host = 1, w->host_timer = 700, run(w, 2000);
    CHECK(w->mcu.why == PW_WEAK);

    story = "INA226 does not answer";
    new_world(w);
    w->ina_dead = 1;
    w->flash.cap_mah = 4000;
    reset_mcu(w, 0);
    start(w);
    CHECK(on(w) && said(w, "batt=") && !said(w, "ma=") && !said(w, "min=") && !said(w, "mohm="));

    story = "reset while running";
    new_world(w);
    start(w);
    reset_mcu(w, w->latch);
    CHECK(off(w));
    run(w, 20000);
    CHECK(off(w) && w->mcu.state == PW_OFF);

    story = "calibration and settings";
    new_world(w);
    start(w);
    type(w, "cal 19400\n");
    CHECK(said(w, "$R cal ok") || w->mcu.cfg.cal_q16 != 65536);
    CHECK(w->flash.cal_q16 > 65700 && w->flash.cal_q16 < 66100 && w->flash.cal_q16 != 65536);
    run(w, 1500);
    CHECK(said(w, "mv=19"));
    const uint32_t kept = w->flash.cal_q16;
    type(w, "cal 12000\n");
    type(w, "cal abc\n");
    type(w, "cal 19400x\n");
    type(w, "cal 19000*00\n");                  /* bad checksum */
    type(w, "cal\x01 19000\n");
    type(w, "cal 19000 and a very long line that goes on and on and on\n");
    CHECK(w->flash.cal_q16 == kept);
    char line[40];
    snprintf(line, sizeof line, "cap 4000*%02X\r\n", pw_checksum("cap 4000", 8));
    type(w, "\xff\x00garbage");
    type(w, "\n");
    type(w, line);
    CHECK(w->flash.cap_mah == 4000);
    type(w, "cap 99999\n");
    CHECK(w->flash.cap_mah == 4000);
    type(w, "ntc off\n");
    CHECK(w->flash.ntc_off == 1);
    type(w, "ntc on\n");
    CHECK(w->flash.ntc_off == 0 && w->bad_lines == 0);
    reset_mcu(w, 0);
    CHECK(w->mcu.cfg.cal_q16 == kept && w->mcu.cfg.cap_mah == 4000);
    story = "nothing to calibrate against";
    new_world(w);
    w->pack = 0, w->vbus = 15000;
    start(w);
    type(w, "cal 19000\n");
    CHECK(w->flash.cal_q16 == 65536);
}

/* ---- random stories: nothing may ever break these ---- */
static void random_run(world *w, long length, long *coverage) {
    new_world(w);
    w->rise = 16200 + rnd(1300);
    w->fall = 14900 + rnd(1200);
    if (w->fall > w->rise - 100) w->fall = w->rise - 100;
    w->ovp = 21500 + rnd(1900);
    w->ocv = 15000 + rnd(6000);
    w->pack_mohm = rnd(8) ? 50 + rnd(400) : 500 + rnd(1500);
    w->drain = rnd(4) ? 0 : rnd(100);
    w->temp = rnd(8) ? 10 + rnd(35) : 40 + rnd(40);
    w->host_boots = rnd(8) ? 1 : rnd(2) * 2;
    w->host_obeys = rnd(6) != 0;
    w->boot_ms = 100 + rnd(6000);
    w->down_ms = 100 + rnd(40000);
    w->vbus = rnd(4) ? 0 : (int[]){5000, 9000, 12000, 15000, 20000}[rnd(5)];
    w->flash.ntc_off = rnd(10) == 0;
    w->flash.cap_mah = rnd(2) * 4000;
    w->g_th = 0.98 + rnd(41) / 1000.0, w->g_out = 0.98 + rnd(41) / 1000.0, w->g_vbus = 0.98 + rnd(41) / 1000.0;
    w->th_leak = rnd(401) - 200, w->out_leak = rnd(67) - 33;
    w->efuse_mohm = 80 + rnd(171);
    reset_mcu(w, 0);

    /* what has held, continuously, for how long (ms) */
    long held = 0, press_at = 0, asked = -1, fell_at = -100000, reset_at = 0, rose_at = -1, halting = 0, gone = 0, low = 0;
    long rail_bad = 0, key = 0, quiet = 0;
    long up = PW_DEBOUNCE + 1;
    int was_en5 = 0, was_en12 = 0, starts = 0, keys = 0;
    int hold = 0;                               /* ms the button stays as it is */

    for (long t = 0; t < length; t++) {
        if (hold) hold--;
        else if (rnd(w->button ? 1 : 1200) == 0) {
            w->button = !w->button;
            if (w->button) hold = rnd(3) ? 200 + rnd(1000) : rnd(2) ? rnd(100) : 5000 + rnd(3000);
        }
        if (rnd(2500) == 0) switch (rnd(12)) {
        case 0: w->pack = !w->pack || rnd(3) == 0; break;
        case 1: w->ocv = 13000 + rnd(11000); break;
        case 2: w->vbus = rnd(2) ? 0 : (int[]){5000, 12000, 13700, 15000, 20000}[rnd(5)]; break;
        case 3: if (w->host == 2) w->host = 3, w->host_timer = 50 + rnd(8000); break;
        case 4: w->temp = rnd(100) - 10; break;
        case 5: w->ntc_broken = rnd(4) ? 0 : 1 + rnd(2); break;
        case 6: w->ina_dead = !w->ina_dead; break;
        case 7: w->short_rail = rnd(4) == 0; break;
        case 8: if (rnd(3) == 0) w->nonsense = rnd(3000); break;
        case 9: if (rnd(3) == 0 && w->alive) reset_mcu(w, w->latch), reset_at = w->t, held = 0; break;
        case 10: {
            const char *cmd[] = {"cal 19000\n", "cap 4000\n", "ntc off\n", "ntc on\n", "cal 0\n"};
            for (const char *s = cmd[rnd(5)]; *s; s++) pw_rx(&w->mcu, *s);
            break;
        }
        case 11: for (int i = rnd(200); i; i--) pw_rx(&w->mcu, (char)rnd(256)); break;
        }

        step(w);
        const int en5 = w->out.en5, sane = !w->nonsense;
        const pw_state s = w->alive ? w->mcu.state : PW_OFF;
        if (w->button && up > PW_DEBOUNCE) press_at = w->t, held = 0;  /* a shorter gap is contact bounce */
        up = w->button ? 0 : up + 1;
        held = w->button ? w->t - press_at + 1 : 0;
        if (held >= PW_PRESS) asked = press_at;     /* the last press long enough to mean it */

        /* outputs that may never go together */
        if (w->out.shdn_low) CHECK(!en5 && !w->out.en12 && !w->out.cp2 && !w->out.ntc_test);
        if (w->out.en12) CHECK(en5);
        if (s == PW_OFF || s == PW_FAULT || s == PW_REFUSED) CHECK(w->out.shdn_low && !en5);
        if (w->alive && !w->asleep) CHECK(w->out.tx_on == (w->in.host_on != 0));
        if (w->out.host_key) CHECK(s == PW_ON);
        key = w->out.host_key ? key + 1 : 0;
        CHECK(key <= PW_KEY_PULSE);
        /* starting is only ever by a press made since the last stop or reset, a second after it */
        if (was_en5 && !en5) fell_at = w->t;
        if (!was_en5 && en5) {
            starts++;
            CHECK(asked > fell_at && asked > reset_at && asked > rose_at);
            CHECK(w->t - fell_at >= PW_RESTART);
            if (sane && w->in.vbus_mv < 13000) CHECK(w->in.out_mv >= PW_OUT_UP - 100);
            rose_at = w->t;
            keys = 0;
        }
        if (w->out.en12 && !was_en12) CHECK(w->t - rose_at >= PW_EN12_AFTER);    /* 5 V first */
        was_en12 = w->out.en12;
        was_en5 = en5;
        if (w->out.host_key && key == 1) CHECK(++keys == 1);
        /* a long hold always ends it */
        if (held > PW_HOLD_OFF + 50 && !w->asleep) CHECK(!en5);
        /* halting ends */
        halting = s == PW_HALTING ? halting + 1 : 0;
        CHECK(halting <= PW_HALT_MOST + 1);
        /* the eFuse gave out and no USB: off within ms */
        gone = sane && en5 && w->in.vbus_mv < 13000 && w->in.out_mv < 11900 ? gone + 1 : 0;
        CHECK(gone <= 25);
        /* a rail eFuse complains while running: off within ms (the first 200 are the ramp) */
        rail_bad = sane && en5 && !w->in.rail_ok && w->t - rose_at > 250 ? rail_bad + 1 : 0;
        CHECK(rail_bad <= PW_SOURCE_GONE + 3);
        /* a low pack alone is not run on */
        /* a minute and more after it went off, nothing is lit or driven */
        quiet = (s == PW_OFF || s == PW_FAULT) && !w->button && sane ? quiet + 1 : 0;
        if (quiet > 65000) CHECK(dark(w));
        const int running_on_pack = sane && s == PW_ON && w->in.vbus_mv < 13000 && w->alive;
        const long read = (long)w->in.out_mv * w->mcu.cfg.cal_q16 / 65536 +
                          (w->in.ina_ok && w->in.ma > 0 ? w->in.ma * PW_EFUSE_MOHM / 1000 : 0);
        low = running_on_pack && read < 16200 ? low + 1 : 0;
        CHECK(low <= PW_LOW_HALT_FOR + 100);
        if (w->nonsense) gone = low = rail_bad = 0;
        CHECK(w->bad_lines == 0);
        if (failures > 20) return;
    }
    coverage[0] += starts;
    for (int i = 0; i <= PW_SOURCE; i++) coverage[1 + i] += w->whys_seen[i] != 0;
    for (int i = 0; i <= PW_FAULT; i++) coverage[20 + i] += w->states_seen >> i & 1;
}

int main(int argc, char **argv) {
    static world w;
    const long runs = argc > 1 ? atol(argv[1]) : 2500;
    stories(&w);
    long_times(&w);
    printf("stories: %ld failures\n", failures);
    story = "random";
    static long coverage[32];
    for (run_no = 0; run_no < runs && failures <= 20; run_no++) {
        rng = 2463534242u + (unsigned)run_no * 2654435761u;
        if (!rng) rng = 1;
        random_run(&w, 100000, coverage);
    }
    printf("random: %ld runs of 100 s, %ld starts; runs that reached on/halting/refused/fault: %ld %ld %ld %ld\n",
           run_no, coverage[0], coverage[20 + PW_ON], coverage[20 + PW_HALTING], coverage[20 + PW_REFUSED],
           coverage[20 + PW_FAULT]);
    printf("runs with each reason button/low/hot/ntc/weak/rail/source: %ld %ld %ld %ld %ld %ld %ld\n", coverage[2],
           coverage[3], coverage[4], coverage[5], coverage[6], coverage[7], coverage[8]);
    printf("%ld failures\n", failures);
    return failures != 0;
}
