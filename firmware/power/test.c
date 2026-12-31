/* SPDX-License-Identifier: MIT */
/* power.c against a model of the circuit around it (docs/boards/power.md 3-5), 1 ms a step: scripted
 * stories, then random ones with invariants checked at every step.
 *   test [runs [first]]: the stories only if first is 0 (test.sh runs parts side by side) */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "power.h"

/* ---- the world ---- */
typedef struct {
    int there, ocv, mohm;
    int phantom;                                /* mV an empty slot reads, by the eFuse's leakage */
    int rise, fall;                             /* this unit's eFuse */
    int efuse;
} cell;

typedef struct {
    cell batt[PW_BATTERIES];
    double drain;                               /* mV/s at 1 A */
    int vbus, contract;                         /* contract 0: the HUSB238 does not answer */
    int usb_rise, usb_fall, usb_efuse;
    int button;
    /* faults */
    int short_rail, nonsense;                   /* nonsense: ms left of random readings */
    /* host */
    int host_boots;                             /* 0 never, 1 with VM, 2 only by its power key */
    int host_obeys, boot_ms, down_ms;
    int host, host_timer;                       /* 0 off, 1 booting, 2 up, 3 shutting down */
    int host_mw;                                /* what it draws when up */
    char host_line[PW_LINE];
    int host_line_n;
    /* circuit */
    double bus, volts[PW_SOURCES], amps[PW_SOURCES];    /* IN and current of each eFuse */
    int age5, age_vm, alive, asleep;
    int no_stop;                                /* IWDG_STOP left set: the clock never stops */
    double g_mv[PW_SOURCES], g_ma[PW_SOURCES];  /* reference and resistors, as factors */
    /* the microcontroller */
    pw mcu;
    pw_cfg flash;
    int latch;
    uint32_t mcu_ms;
    pw_in in, seen;                             /* seen: what pw_step got */
    pw_out out;
    int live;                                   /* live.c takes the lines */
    /* observations */
    long t;
    int states_seen, whys_seen, lines, bad_lines, dropped, tripped, longest;
    char last[PW_LINE];                         /* last status or reply line */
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
        printf("FAIL %s run %ld t=%ld ms, line %d: %s  [state %d why %d A %d B %d usb %d last \"%s\"]\n", story,
               run_no, w->t, line, what, w->mcu.state, w->mcu.why, w->batt[0].there ? w->batt[0].ocv : 0,
               w->batt[1].there ? w->batt[1].ocv : 0, w->vbus, w->last);
}

static void reset_mcu(world *w, int latched) {
    pw_init(&w->mcu, &w->flash, latched);
    w->mcu_ms = 0;
    w->asleep = 0;
    memset(&w->out, 0, sizeof w->out);          /* pins high-impedance: inputs on, converters off */
}

static void new_world(world *w) {
    memset(w, 0, sizeof *w);
    for (int k = 0; k < PW_BATTERIES; k++)
        w->batt[k] = (cell){.there = 1, .ocv = 7700, .mohm = 100, .rise = 6500, .fall = 5900};
    w->contract = 2000;
    w->usb_rise = 7950;
    w->usb_fall = 7250;
    w->host_boots = 1;
    w->host_obeys = 1;
    w->boot_ms = 800;
    w->down_ms = 3000;
    w->host_mw = 6000;
    w->alive = 1;
    for (int k = 0; k < PW_SOURCES; k++) w->g_mv[k] = w->g_ma[k] = 1;
    reset_mcu(w, 0);
}

/* The bus: the eFuses block backflow, so the highest source feeds and equal ones share. The load is
 * the converters', a constant power. */
static void circuit(world *w) {
    const int mw = (w->out.en5 ? 1500 : 0) + (w->out.en_vm ? 2500 : 0) + (w->host == 2 ? w->host_mw : 0);
    const double load = mw * 1000.0 / (w->bus > 5000 ? w->bus : 5000);  /* mA */
    double voc[PW_SOURCES], r[PW_SOURCES];
    int on[PW_SOURCES];
    for (int k = 0; k < PW_BATTERIES; k++) {
        cell *c = &w->batt[k];
        voc[k] = c->there ? c->ocv : c->phantom;
        r[k] = c->mohm / 1000.0;                /* V per mA: mV/mA */
        const double at_in = voc[k] - w->amps[k] * r[k];
        if (w->out.off[k] || !c->there || at_in < c->fall) c->efuse = 0;
        else if (at_in >= c->rise) c->efuse = 1;
        on[k] = c->efuse;
    }
    voc[PW_USB] = w->vbus;
    r[PW_USB] = 0.05;
    if (w->out.off[PW_USB] || w->vbus >= 10900 || w->vbus < w->usb_fall) w->usb_efuse = 0;
    else if (w->vbus >= w->usb_rise) w->usb_efuse = 1;
    on[PW_USB] = w->usb_efuse;

    double sum = 0, g = 0, bus = 0;
    int taken[PW_SOURCES] = {0};
    for (;;) {
        int best = -1;
        for (int k = 0; k < PW_SOURCES; k++)
            if (on[k] && !taken[k] && (best < 0 || voc[k] > voc[best])) best = k;
        if (best < 0 || (g > 0 && voc[best] <= bus)) break;
        taken[best] = 1;
        sum += voc[best] / r[best], g += 1 / r[best];
        bus = (sum - load) / g;
    }
    w->bus = bus > 0 ? bus : 0;
    for (int k = 0; k < PW_SOURCES; k++) {
        const double i = taken[k] && voc[k] > w->bus ? (voc[k] - w->bus) / r[k] : 0;
        w->amps[k] = i;
        w->volts[k] = voc[k] - i * r[k];
        if (w->volts[k] < 0) w->volts[k] = 0;
    }
}

static int noise(double mv) { return mv < 30 ? (int)mv : (int)mv + rnd(41) - 20; }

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
    circuit(w);

    /* converters and rail eFuses */
    w->age5 = w->out.en5 && w->bus >= 5200 ? w->age5 + 1 : 0;
    w->age_vm = w->out.en_vm && w->bus >= 5200 ? w->age_vm + 1 : 0;
    const int rail_ok = w->out.rail_pull && w->age5 > 15 && w->age_vm > 15 && !w->short_rail;

    /* host */
    const int has_vm = w->age_vm > 10 && !w->short_rail;
    if (!has_vm) w->host = 0, w->host_timer = 0;
    else if (w->host == 0 && w->host_boots == 1 && w->host_timer == 0) w->host = 1, w->host_timer = w->boot_ms;
    if (w->out.host_key && w->host == 0 && has_vm && w->host_boots) w->host = 1, w->host_timer = w->boot_ms;
    if (w->host == 1 && --w->host_timer <= 0) w->host = 2;
    if (w->host == 3 && --w->host_timer <= 0) w->host = 0, w->host_timer = -1;  /* stays down until powered again */

    /* the batteries run down */
    for (int k = 0; k < PW_BATTERIES; k++)
        if (w->drain && w->t % 100 == 0 && w->batt[k].ocv > 4000)
            w->batt[k].ocv -= (int)(w->drain * w->amps[k] / 1000 / 10 + 0.5);

    /* the always-on regulator: A, B or VBUS */
    const int alive = (w->batt[0].there && w->batt[0].ocv > 4000) || (w->batt[1].there && w->batt[1].ocv > 4000) ||
                      w->vbus > 4500;
    if (!alive) {
        w->alive = 0;
        memset(&w->out, 0, sizeof w->out);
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
    for (int k = 0; k < PW_SOURCES; k++) {
        in->mv[k] = noise(w->volts[k] * w->g_mv[k]);
        in->ma[k] = noise(w->amps[k] * w->g_ma[k]);
    }
    if (w->vbus < 8000) in->usb_ma = 0;
    else if (w->t % 100 == 0) in->usb_ma = w->contract;
    if (w->t % 1000 == 0) in->array_ok = 1, in->array_dc = 312;
    w->seen = *in;
    pw_in *s = &w->seen;
    if (w->nonsense) {
        w->nonsense--;
        for (int k = 0; k < PW_SOURCES; k++) s->mv[k] = rnd(80000) - 20000, s->ma[k] = rnd(200000) - 100000;
        s->usb_ma = rnd(20000) - 5000, s->array_dc = rnd(100000) - 50000;
        if (rnd(2)) s->rail_ok = (uint8_t)rnd(2), s->host_on = (uint8_t)rnd(2);
    }
    pw_step(&w->mcu, s, &w->out, ++w->mcu_ms);
    w->latch = w->out.latched;
    if (w->out.save) w->flash = w->mcu.cfg;
    w->states_seen |= 1 << w->mcu.state;
    if (w->mcu.state != PW_ON && w->mcu.state != PW_CHECKING) w->whys_seen |= 1 << w->mcu.why;
    w->dropped |= w->mcu.batt[0].off || w->mcu.batt[1].off;
    w->tripped |= w->mcu.usb_tripped;

    if (w->t % 16 == 0 && !w->live) {           /* one line now and then, as the UART drains */
        char line[PW_LINE];
        const int n = pw_tx(&w->mcu, line, sizeof line);
        CHECK(n >= 0 && n < (int)sizeof line);
        CHECK(n == 0 || line[n - 1] == '\n');   /* not cut short */
        if (n > w->longest) w->longest = n;
        for (int i = 0; i < n && w->out.tx_on; i++) host_hears(w, line[i]);
    }
    if (w->out.sleep && !w->no_stop) w->asleep = 1;
}

static void run(world *w, long ms) { while (ms-- > 0) step(w); }
static void press(world *w, long ms) { w->button = 1; run(w, ms); w->button = 0; run(w, 50); }
static void type(world *w, const char *s) { while (*s) pw_rx(&w->mcu, *s++); run(w, 100); }
static int off(const world *w) {
    return !w->out.en5 && !w->out.en_vm && !w->out.clk && w->out.off[0] && w->out.off[1] && w->out.off[2];
}
static int gone(const world *w) { return !w->alive; }          /* no supply at all */
static int on(const world *w) { return w->alive && w->out.en5 && w->out.en_vm && w->out.clk; }
/* press, and wait until the host is up and has been seen */
static void start(world *w) { run(w, 1100); press(w, 500); run(w, 3000); }
static int said(const world *w, const char *part) { return strstr(w->last, part) != 0; }
static void only(world *w, int k) { w->batt[1 - k].there = 0; }

/* everything that draws current with the unit off */
static int dark(const world *w) {
    return off(w) && !w->out.led_red && !w->out.led_green && !w->out.rail_pull && !w->out.host_key;
}

/* ---- the millisecond counter comes round ---- */
/* For every time the firmware holds, pass the moment 2^32 ms after it, the clock running on in steps
 * no longer than 2^28 ms. */
static void wrap(world *w, const char *what) {
    story = what;
    const pw_state entry = w->mcu.state;
    for (int i = 0; i < 9; i++) {
        const uint32_t held[] = {w->mcu.since, w->mcu.off_at, w->mcu.run_at, w->mcu.key_at, w->mcu.btn_at,
                                 w->mcu.btn_raw_at, w->mcu.host_down_at, w->mcu.status_at, w->mcu.low_warn_since};
        const uint32_t to = held[i] - 1000;
        while (to - w->mcu_ms > 1u << 28) w->mcu_ms += (1u << 28) - 3000, run(w, 3000);
        w->mcu_ms = to - 1;
        const pw_state state = w->mcu.state;
        const pw_out was = w->out;
        int changed = 0, keys = 0;
        for (int t = 0; t < 4000; t++) {
            step(w);
            changed |= w->mcu.state != state || w->out.en5 != was.en5 || w->out.en_vm != was.en_vm ||
                       memcmp(w->out.off, was.off, sizeof was.off) || w->out.led_red != was.led_red;
            keys += w->out.host_key;
        }
        CHECK(!changed && !keys && w->mcu.state == entry);      /* the jumps changed nothing either */
    }
}

static void long_times(world *w) {
    new_world(w);
    w->host_boots = 0;
    start(w);
    run(w, 5000);                               /* the one key pulse is over */
    wrap(w, "wrap: no host");
    press(w, 500);
    CHECK(off(w));

    new_world(w);
    start(w);
    wrap(w, "wrap: host up");
    w->batt[0].ocv = w->batt[1].ocv = 6950, run(w, 3000);
    wrap(w, "wrap: low warned");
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
    CHECK(!w->out.off[0] && !w->out.off[1] && !w->out.off[2] && !w->out.en5);      /* looking first */
    run(w, 90);
    CHECK(w->out.clk && w->out.en5 && !w->out.en_vm);
    run(w, 100);
    CHECK(w->out.en_vm);
    w->button = 0;
    run(w, 3000);
    CHECK(on(w) && w->host == 2 && w->out.led_green && !w->out.led_red && w->out.rail_pull);
    CHECK(said(w, "state=on src=a,b pmax=25000 batt=") && said(w, "a_mv=7") && said(w, "b_mv=7") &&
          said(w, "a_ma=") && said(w, "b_pct=") && said(w, "a_mah=") && !said(w, "usb=") && !said(w, "warn=") &&
          said(w, "array=312") && w->bad_lines == 0);
    press(w, 500);
    run(w, 40);
    CHECK(said(w, "state=halt why=button left=") && on(w));
    run(w, 2000);
    CHECK(on(w));                               /* the host is still writing */
    run(w, 1700);
    CHECK(off(w) && !w->out.led_red);

    for (int k = 0; k < PW_BATTERIES; k++) {
        story = "one battery";
        new_world(w);
        only(w, k);
        start(w);
        CHECK(on(w) && said(w, k ? "src=b pmax=18000" : "src=a pmax=18000") && !said(w, k ? "a_mv" : "b_mv"));
    }
    story = "nothing at all";
    new_world(w);
    w->batt[0].there = w->batt[1].there = 0;
    press(w, 700);
    CHECK(gone(w) && !w->out.en5);
    for (int ma = 2000; ma <= 3000; ma += 1000) {
        story = "USB only";
        new_world(w);
        w->batt[0].there = w->batt[1].there = 0, w->vbus = 9000, w->contract = ma;
        start(w);
        run(w, 30000);
        CHECK(on(w) && said(w, "src=usb") && !said(w, "batt=") && !w->out.led_red && !w->out.off[PW_USB]);
        CHECK(said(w, ma == 2000 ? "pmax=14400 usb=2000" : "pmax=21600 usb=3000"));
        w->vbus = 0, run(w, 10);
        CHECK(!w->out.en5);
    }
    story = "contract not readable";
    new_world(w);
    w->batt[0].there = w->batt[1].there = 0, w->vbus = 9000, w->contract = 0;
    start(w);
    CHECK(on(w) && said(w, "pmax=14400 usb=2000"));
    story = "USB at 5 V, no battery";
    new_world(w);
    w->batt[0].there = w->batt[1].there = 0, w->vbus = 5000;
    run(w, 1100);
    press(w, 700);
    CHECK(off(w) && w->mcu.state == PW_REFUSED);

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
    run(w, 1100);
    press(w, 500);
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
    story = "host shuts itself down";
    new_world(w);
    start(w);
    w->host = 3, w->host_timer = 10;
    run(w, 4000);
    CHECK(on(w));                               /* a reboot gets this long */
    run(w, 2000);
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

    /* ---- batteries ---- */
    for (int k = 0; k < PW_BATTERIES; k++) {
        story = "one of two pulled under load";
        new_world(w);
        start(w);
        w->batt[k].there = 0;
        int blink = 0;
        for (int i = 0; i < 5000; i++) step(w), blink |= !on(w) || w->age_vm == 0;
        CHECK(!blink && w->mcu.state == PW_ON && said(w, k ? "src=a pmax=18000" : "src=b pmax=18000"));
        w->batt[k].there = 1;
        run(w, 3000);
        CHECK(on(w) && said(w, "src=a,b pmax=25000"));
    }
    story = "the only battery pulled";
    for (int at = 0; at <= 5000; at += 7) {     /* at every stage of a start and a run */
        new_world(w);
        only(w, 0);
        run(w, 1100);
        w->button = 1;
        run(w, at);
        w->batt[0].there = 0;
        w->button = at < 700;
        run(w, 1);
        CHECK(gone(w) && !w->out.en5);
        w->button = 0;
        run(w, 2000);
        w->batt[0].there = 1;
        run(w, 10000);
        CHECK(off(w) || (at == 0 && w->mcu.state == PW_OFF));   /* comes back: waits for a press */
    }
    story = "the only battery pulled, VBUS keeps the MCU";
    new_world(w);
    only(w, 0);
    w->vbus = 5000;
    start(w);
    CHECK(on(w));
    w->batt[0].there = 0;
    run(w, 20);
    CHECK(off(w) && w->mcu.why == PW_SOURCE && !w->out.led_red);
    w->batt[0].there = 1;
    run(w, 10000);
    CHECK(off(w));

    for (int phantom = 3000; phantom <= 6400; phantom += 3400) {
        story = "voltage at an empty slot";
        new_world(w);
        w->batt[1].there = 0, w->batt[1].phantom = phantom;
        start(w);
        run(w, 10000);
        CHECK(on(w) && !w->out.led_red && said(w, "src=a pmax=18000"));
        CHECK(phantom < PW_BATT_THERE ? !said(w, "b_mv") && !said(w, "warn=") : said(w, "warn=b-empty"));
        w->batt[0].there = 0, run(w, 100);
        CHECK(gone(w));
        story = "a phantom is not a battery to start on";
        new_world(w);
        w->batt[0].ocv = 6000, w->batt[1].there = 0, w->batt[1].phantom = phantom;
        run(w, 1100);
        press(w, 700);
        CHECK(off(w) && w->mcu.state == PW_REFUSED);
    }

    story = "both too low to start";
    new_world(w);
    w->batt[0].ocv = w->batt[1].ocv = 6900;
    run(w, 1100);
    press(w, 700);
    CHECK(off(w) && w->mcu.state == PW_REFUSED && w->mcu.why == PW_LOW);
    int blinks = 0;
    for (int i = 0, was = w->out.led_red; i < 1500; i++) step(w), blinks += w->out.led_red != was, was = w->out.led_red;
    CHECK(blinks >= 4 && !w->out.led_green);
    story = "both nearly empty";
    new_world(w);
    start(w);
    w->batt[0].ocv = w->batt[1].ocv = 7000;     /* some 6.9 at IN */
    run(w, 2500);
    CHECK(on(w) && w->out.led_red && said(w, "warn=low"));
    w->batt[0].ocv = 6750, w->batt[1].ocv = 6600;
    run(w, 4000);
    CHECK(said(w, "state=on") && !w->mcu.batt[0].off);
    run(w, 3000);
    CHECK(said(w, "state=halt why=low") && !w->mcu.batt[0].off && !w->mcu.batt[1].off);
    run(w, 5000);
    CHECK(off(w));
    press(w, 500);
    run(w, 1000);
    CHECK(off(w) && w->mcu.state == PW_REFUSED);

    for (int k = 0; k < PW_BATTERIES; k++) {
        story = "one empty, the other good";
        new_world(w);
        start(w);
        w->batt[k].ocv = 6300;
        run(w, 900);
        CHECK(!w->out.off[k]);
        run(w, 1500);
        CHECK(w->out.off[k] && !w->out.off[1 - k] && on(w) && said(w, k ? "warn=b-empty" : "warn=a-empty"));
        w->batt[k].ocv = 7400;                  /* recovered at rest */
        run(w, 20000);
        CHECK(w->out.off[k] && on(w));
        w->batt[k].ocv = 8100;                  /* or another */
        run(w, 2000);
        CHECK(!w->out.off[k] && said(w, "src="));
        w->batt[k].ocv = 6300;
        run(w, 2000);
        CHECK(w->out.off[k]);
        w->batt[k].there = 0, run(w, 100);
        w->batt[k].there = 1, w->batt[k].ocv = 7400, run(w, 2000);
        CHECK(!w->out.off[k]);                  /* changed */

        story = "switched off, then the other goes";
        w->batt[k].ocv = 6400, run(w, 2000);
        CHECK(w->out.off[k]);
        w->batt[1 - k].ocv = 6600;              /* low, but there: the halt's business */
        run(w, 2000);
        CHECK(w->out.off[k] && on(w));
        w->batt[1 - k].there = 0;       /* the bus dies before the other could be switched on */
        run(w, 100);
        CHECK(off(w) && w->mcu.why == PW_SOURCE);
    }
    story = "charge counted, and again for the next battery";
    new_world(w);
    w->flash.cap_mah = 3000;
    reset_mcu(w, 0);
    only(w, 0);
    start(w);
    run(w, 3000);
    CHECK(w->mcu.batt[0].pct >= 55 && w->mcu.batt[0].pct <= 75 && said(w, "min="));
    run(w, 60000);
    CHECK(w->mcu.batt[0].mah >= 20 && w->mcu.batt[0].mah <= 27);    /* 1.34 A for a minute */
    w->batt[1].there = 1, run(w, 100);
    w->batt[0].there = 0, run(w, 100);
    w->batt[0].there = 1, run(w, 1100);
    CHECK(w->mcu.batt[0].mah <= 1);
    w->drain = 40;
    const int before = w->mcu.batt[0].pct;
    run(w, 30000);
    CHECK(w->mcu.batt[0].pct < before);

    /* ---- USB ---- */
    story = "USB plugged and unplugged";
    new_world(w);
    start(w);
    w->vbus = 9000;
    run(w, 3000);
    CHECK(on(w) && said(w, "src=usb pmax=14400 usb=2000") && !said(w, "min="));
    w->vbus = 0;
    int blink = 0;
    for (int i = 0; i < 3000; i++) step(w), blink |= !on(w) || w->age_vm == 0;
    CHECK(!blink && said(w, "src=a,b pmax=25000"));
    story = "USB holds low batteries";
    new_world(w);
    w->batt[0].ocv = w->batt[1].ocv = 6200, w->vbus = 9000;
    start(w);
    run(w, 20000);
    CHECK(on(w) && !w->out.led_red && !w->out.off[0] && !w->out.off[1] && !said(w, "warn="));
    w->vbus = 0, run(w, 10);                    /* and nothing else can: they are no source */
    CHECK(!on(w) || w->mcu.state == PW_ON);

    story = "weak charger";
    new_world(w);
    w->vbus = 9000, w->host_mw = 16000;         /* 20 W: 2.2 A */
    start(w);
    CHECK(on(w) && w->out.off[PW_USB] && said(w, "warn=usb-weak") && said(w, "usb=2000") && said(w, "src=a,b"));
    long again = 0, rises = 0;
    for (int i = 0, was = w->out.off[PW_USB]; i < 25000; i++) {
        step(w);
        if (w->out.off[PW_USB] && !was) rises++;
        if (!w->out.off[PW_USB]) again++;
        was = w->out.off[PW_USB];
    }
    CHECK(rises >= 2 && rises <= 3 && again <= 3 * (PW_USB_OVER_FOR + 5) && on(w));
    w->host_mw = 6000, run(w, 11000);
    CHECK(!w->out.off[PW_USB] && said(w, "src=usb"));
    story = "weak charger, battery pulled while it is off";
    w->host_mw = 16000, run(w, 100);
    CHECK(w->out.off[PW_USB]);
    w->host_mw = 6000;
    w->batt[0].there = w->batt[1].there = 0;     /* the bus dies: off, and not latched */
    run(w, 100);
    CHECK(off(w) && w->mcu.state == PW_OFF && w->mcu.why == PW_SOURCE);
    story = "weak charger, no battery";
    new_world(w);
    w->batt[0].there = w->batt[1].there = 0, w->vbus = 9000, w->host_mw = 16000;
    start(w);
    run(w, 20000);
    CHECK(on(w) && !w->out.off[PW_USB] && !w->tripped);
    story = "weak charger, battery too low to take over";
    new_world(w);
    w->batt[0].ocv = w->batt[1].ocv = 6900, w->vbus = 9000, w->host_mw = 16000;
    start(w);
    run(w, 20000);
    CHECK(on(w) && !w->tripped);
    story = "weak charger, battery that sags under the load";
    new_world(w);
    w->batt[1].there = 0, w->batt[0].ocv = 7100, w->batt[0].mohm = 300, w->vbus = 9000, w->host_mw = 16000;
    start(w);
    long low_rises = 0, lasted = 0, longest = 0;
    for (int i = 0, was = 0; i < 35000; i++) {
        step(w);
        low_rises += w->out.off[PW_USB] && !was, was = w->out.off[PW_USB];
        lasted = was ? lasted + 1 : 0;
        if (lasted > longest) longest = lasted;
    }
    CHECK(on(w) && low_rises <= 4 && longest <= 5 && w->mcu.state == PW_ON);     /* given back at once */

    /* ---- faults ---- */
    story = "rail eFuse trips";
    new_world(w);
    start(w);
    w->short_rail = 1;
    run(w, 5);
    CHECK(off(w) && w->mcu.why == PW_RAIL && w->mcu.state == PW_FAULT && w->out.led_red);
    w->short_rail = 0;
    run(w, 30000);
    CHECK(off(w) && w->out.led_red);
    reset_mcu(w, w->latch);                     /* a watchdog reset does not forget */
    run(w, 100);
    CHECK(w->mcu.state == PW_FAULT && w->out.led_red && off(w));
    run(w, 61000);
    CHECK(w->mcu.state == PW_FAULT && dark(w) && w->asleep);
    press(w, 100);                              /* too short to start: shows why it is off */
    CHECK(w->mcu.state == PW_FAULT && w->out.led_red);
    run(w, 90000);
    CHECK(w->mcu.state == PW_FAULT && dark(w) && w->asleep);
    press(w, 700);
    run(w, 2000);
    CHECK(on(w));
    story = "short at start";
    new_world(w);
    w->short_rail = 1;
    run(w, 1100);
    press(w, 700);
    run(w, 1000);
    CHECK(off(w) && w->mcu.state == PW_FAULT && w->mcu.why == PW_RAIL);

    for (int mv = 6600; mv <= 7700; mv += 1100) {
        story = "the input eFuses give out";
        new_world(w);
        start(w);
        for (int k = 0; k < PW_BATTERIES; k++) w->batt[k].ocv = mv, w->batt[k].fall = 9000, w->batt[k].rise = 9100;
        run(w, 30);
        /* low batteries are blamed, not latched; good ones leave only the rails to blame */
        CHECK(off(w) && w->mcu.why == (mv < 7000 ? PW_SOURCE : PW_RAIL) &&
              w->mcu.state == (mv < 7000 ? PW_OFF : PW_FAULT));
    }

    story = "reset while running";
    new_world(w);
    start(w);
    reset_mcu(w, w->latch);
    CHECK(!w->out.en5);
    run(w, 20000);
    CHECK(off(w) && w->mcu.state == PW_OFF && w->asleep);

    story = "settings";
    new_world(w);
    start(w);
    type(w, "cap 3000\n");
    CHECK(said(w, "$R cap ok 3000") || w->flash.cap_mah == 3000);
    type(w, "cap 99999\n");
    type(w, "cap 100\n");
    type(w, "cap abc\n");
    type(w, "cap 4000*00\n");                   /* bad checksum */
    type(w, "cap\x01 4000\n");
    type(w, "cap 4000 and a very long line that goes on and on and on\n");
    CHECK(w->flash.cap_mah == 3000);
    char line[40];
    snprintf(line, sizeof line, "cap 4000*%02X\r\n", pw_checksum("cap 4000", 8));
    type(w, "\xff\x00garbage");
    type(w, "\n");
    type(w, line);
    CHECK(w->flash.cap_mah == 4000 && w->bad_lines == 0);
    reset_mcu(w, 0);
    CHECK(w->mcu.cfg.cap_mah == 4000);

    story = "the longest line fits";
    new_world(w);
    w->flash.cap_mah = 20000;
    reset_mcu(w, 0);
    w->host_obeys = 0;
    w->batt[0].ocv = 6900, w->batt[1].ocv = 8400;
    start(w);
    w->batt[0].ocv = 6300, run(w, 3000);
    press(w, 500);
    run(w, 1000);
    CHECK(said(w, "state=halt") && w->longest < PW_LINE - 1 && w->bad_lines == 0);
}

/* ---- random stories: nothing may ever break these ---- */
static int usb_volts(int mv) { return mv >= PW_USB_OFF && mv < PW_USB_OVER; }

static void random_battery(cell *c) {
    c->ocv = rnd(3) ? 6800 + rnd(1600) : 5800 + rnd(1200);
    c->mohm = rnd(8) ? 40 + rnd(200) : 200 + rnd(600);
    c->rise = 6300 + rnd(450);
    c->fall = 5700 + rnd(450);
    if (c->fall > c->rise - 150) c->fall = c->rise - 150;
}

static void random_run(world *w, long length, long *coverage) {
    new_world(w);
    for (int k = 0; k < PW_BATTERIES; k++) {
        random_battery(&w->batt[k]);
        w->batt[k].there = rnd(4) != 0;
        w->batt[k].phantom = rnd(3) ? 0 : rnd(6400);
        w->g_mv[k] = 0.985 + rnd(31) / 1000.0;
    }
    for (int k = 0; k < PW_SOURCES; k++) w->g_ma[k] = 0.9 + rnd(201) / 1000.0;
    w->g_mv[PW_USB] = 0.985 + rnd(31) / 1000.0;
    w->drain = rnd(4) ? 0 : rnd(100);
    w->vbus = rnd(3) ? 0 : (int[]){5000, 9000, 9000, 9400, 12000}[rnd(5)];
    w->contract = rnd(5) ? (rnd(2) ? 2000 : 3000) : 0;
    w->usb_rise = 7700 + rnd(500), w->usb_fall = 7000 + rnd(500);
    w->host_boots = rnd(8) ? 1 : rnd(2) * 2;
    w->host_obeys = rnd(6) != 0;
    w->boot_ms = 100 + rnd(6000);
    w->down_ms = 100 + rnd(40000);
    w->host_mw = 3000 + rnd(18000);
    w->flash.cap_mah = rnd(2) * 3000;
    reset_mcu(w, 0);

    /* what has held, continuously, for how long (ms) */
    long held = 0, press_at = 0, asked = -1, fell_at = -100000, reset_at = 0, rose_at = -1, halting = 0;
    long nothing = 0, low = 0, rail_bad = 0, key = 0, quiet = 0, tripped_at = -100000, up = PW_DEBOUNCE + 1;
    int starts = 0, keys = 0, hold = 0;         /* hold: ms the button stays as it is */
    int drops[PW_BATTERIES] = {0};              /* of one battery, since it was changed */
    pw_out was = w->out;

    for (long t = 0; t < length; t++) {
        if (hold) hold--;
        else if (rnd(w->button ? 1 : 1200) == 0) {
            w->button = !w->button;
            if (w->button) hold = rnd(3) ? 200 + rnd(1000) : rnd(2) ? rnd(100) : 5000 + rnd(3000);
        }
        if (rnd(2000) == 0) {
            const int k = rnd(2);
            switch (rnd(12)) {
            case 0: w->batt[k].there = !w->batt[k].there; drops[k] = 0; break;
            case 1: random_battery(&w->batt[k]), drops[k] = 0; break;
            case 2: w->batt[0].ocv = 6500 + rnd(600), w->batt[1].ocv = 6500 + rnd(600), drops[0] = drops[1] = 0; break;
            case 3: w->vbus = rnd(2) ? 0 : (int[]){5000, 9000, 9000, 9400, 12000}[rnd(5)]; tripped_at = -100000; break;
            case 4: if (rnd(2)) w->contract = rnd(3) ? (rnd(2) ? 2000 : 3000) : 0; break;
            case 5: w->host_mw = 3000 + rnd(18000); break;
            case 6: if (w->host == 2) w->host = 3, w->host_timer = 50 + rnd(8000); break;
            case 7: w->short_rail = rnd(4) == 0; break;
            case 8: if (rnd(3) == 0) w->nonsense = rnd(3000); break;
            case 9: if (rnd(3) == 0 && w->alive) reset_mcu(w, w->latch), was = w->out, reset_at = w->t, held = 0; break;
            case 10: {
                const char *cmd[] = {"cap 4000\n", "cap 0\n", "cap 1\n", "off\n"};
                for (const char *s = cmd[rnd(4)]; *s; s++) pw_rx(&w->mcu, *s);
                break;
            }
            case 11: for (int i = rnd(200); i; i--) pw_rx(&w->mcu, (char)rnd(256)); break;
            }
        }

        const int host_was = w->host;
        step(w);
        const pw_out *o = &w->out;
        const int sane = !w->nonsense, alive = w->alive;
        const pw_state s = alive ? w->mcu.state : PW_OFF;
        if (w->button && up > PW_DEBOUNCE) press_at = w->t, held = 0;  /* a shorter gap is contact bounce */
        up = w->button ? 0 : up + 1;
        held = w->button ? w->t - press_at + 1 : 0;
        if (held >= PW_PRESS) asked = press_at;     /* the last press long enough to mean it */

        /* outputs that may never go together */
        if (o->en_vm) CHECK(o->en5);
        if (o->en5) CHECK(o->clk && was.clk);       /* the clock before the first EN */
        if (o->clk) CHECK(o->rail_pull && (s == PW_ON || s == PW_HALTING));
        if (alive && (s == PW_OFF || s == PW_FAULT || s == PW_REFUSED) && !w->asleep)
            CHECK(!o->en5 && !o->clk && !o->rail_pull && o->off[0] && o->off[1] && o->off[2]);
        if (s == PW_CHECKING) CHECK(!o->en5 && !o->clk);
        if (alive && !w->asleep) CHECK(o->tx_on == (w->seen.host_on != 0));
        if (o->host_key) CHECK(s == PW_ON);
        key = o->host_key ? key + 1 : 0;
        CHECK(key <= PW_KEY_PULSE);
        /* starting is only ever by a press made since the last stop or reset, a second after it */
        if (was.en5 && !o->en5) fell_at = w->t;
        if (!was.en5 && o->en5) {
            starts++;
            CHECK(asked > fell_at && asked > reset_at && asked > rose_at);
            CHECK(w->t - fell_at >= PW_RESTART);
            rose_at = w->t;
            keys = 0;
        }
        if (o->en_vm && !was.en_vm) CHECK(w->t - rose_at >= PW_VM_AFTER);  /* 5 V first */
        if (o->host_key && key == 1) CHECK(++keys == 1);
        /* a long hold always ends it */
        if (held > PW_HOLD_OFF + 50 && !w->asleep) CHECK(!o->en5);
        const long halted = halting;                /* up to the last step */
        halting = s == PW_HALTING ? halting + 1 : 0;
        CHECK(halting <= PW_HALT_MOST + 1);

        /* converters on only with a source that may carry them: none that is on and read as there,
         * for some ms; or none read as good for longer than the halt takes */
        int there = 0, good = 0;
        for (int k = 0; k < PW_SOURCES; k++) {
            if (o->off[k]) continue;
            there |= k == PW_USB ? usb_volts(w->seen.mv[k]) : w->seen.mv[k] >= PW_BATT_THERE;
            good |= k == PW_USB ? usb_volts(w->seen.mv[k]) : w->seen.mv[k] >= PW_BATT_HALT - 30;
        }
        nothing = sane && o->en_vm && !there ? nothing + 1 : 0;
        CHECK(nothing <= PW_SOURCE_GONE + 3);
        low = sane && s == PW_ON && o->en_vm && !good ? low + 1 : 0;
        CHECK(low <= PW_LOW_HALT_FOR + 100);
        /* the rail signal */
        rail_bad = sane && o->en_vm && !w->seen.rail_ok && w->t - rose_at > PW_VM_AFTER + PW_RAIL_UP + 20 ? rail_bad + 1 : 0;
        CHECK(rail_bad <= PW_RAIL_BAD + 1);

        const int running = was.en_vm && o->en_vm;
        for (int k = 0; k < PW_SOURCES; k++) {
            if (!running || !o->off[k] || was.off[k]) continue;
            /* never the last source switched off */
            int other = 0;
            for (int j = 0; j < PW_SOURCES; j++)
                if (j != k && !o->off[j]) other |= w->seen.mv[j] >= (j == PW_USB ? PW_USB_OFF : PW_BATT_HALT);
            if (sane) CHECK(other);
            /* no cycling */
            if (k == PW_USB) {
                if (sane) CHECK(w->t - tripped_at >= PW_USB_RETRY);
                tripped_at = w->t;
            } else if (sane) CHECK(++drops[k] == 1);
        }
        if (!o->en_vm) tripped_at = -100000, drops[0] = drops[1] = 0;  /* stopped: forgotten */
        for (int k = 0; k < PW_BATTERIES; k++)
            if (w->seen.mv[k] > PW_BATT_CHANGED || w->seen.mv[k] < PW_BATT_THERE || !sane) drops[k] = 0;
        if (!sane || w->seen.mv[PW_USB] < PW_USB_ON) tripped_at = -100000;

        /* no cut while the host is up without 30 s of notice, but on the listed faults */
        if (was.en_vm && !o->en_vm && host_was == 2 && alive && reset_at != w->t && sane) {
            const int why = w->mcu.why;
            const int noticed = s == PW_OFF && (why == PW_BUTTON || why == PW_LOW) && halted >= PW_HALT_MOST - 1;
            const int asked_off = held >= PW_HOLD_OFF;
            const int rail = s == PW_FAULT && why == PW_RAIL && !w->seen.rail_ok;
            const int source = s == PW_OFF && why == PW_SOURCE && (!good || !there);
            /* by 3.3 V, debounced: down, or up too short to be believed yet */
            const int host_gone = !w->seen.host_on || !w->mcu.host;
            /* a halt ends early only when the host is down: here it was up, so all 30 s have gone */
            CHECK(asked_off || rail || source || host_gone || noticed);
        }
        /* a minute and more after it went off, nothing is lit or driven */
        quiet = (s == PW_OFF || s == PW_FAULT) && !w->button && sane && alive ? quiet + 1 : 0;
        if (quiet > 65000) CHECK(dark(w));
        if (w->nonsense) nothing = low = rail_bad = 0;
        CHECK(w->bad_lines == 0);
        was = *o;
        if (failures > 20) return;
    }
    coverage[0] += starts;
    for (int i = 0; i <= PW_SOURCE; i++) coverage[1 + i] += w->whys_seen >> i & 1;
    for (int i = 0; i <= PW_FAULT; i++) coverage[10 + i] += w->states_seen >> i & 1;
    coverage[20] += w->dropped;
    coverage[21] += w->tripped;
}

int main(int argc, char **argv) {
    static world w;
    const long runs = argc > 1 ? atol(argv[1]) : 2500, first = argc > 2 ? atol(argv[2]) : 0;
    if (!first) {
        stories(&w);
        long_times(&w);
        printf("stories: %ld failures\n", failures);
    }
    story = "random";
    static long coverage[32];
    for (run_no = first; run_no < first + runs && failures <= 20; run_no++) {
        rng = 2463534242u + (unsigned)run_no * 2654435761u;
        if (!rng) rng = 1;
        random_run(&w, 100000, coverage);
    }
    printf("random %ld..%ld: %ld starts; runs that reached on/halting/refused/fault %ld %ld %ld %ld; "
           "off for button/low/rail/source %ld %ld %ld %ld; battery switched off %ld, USB %ld; %ld failures\n",
           first, run_no - 1, coverage[0], coverage[10 + PW_ON], coverage[10 + PW_HALTING], coverage[10 + PW_REFUSED],
           coverage[10 + PW_FAULT], coverage[1 + PW_BUTTON], coverage[1 + PW_LOW], coverage[1 + PW_RAIL],
           coverage[1 + PW_SOURCE], coverage[20], coverage[21], failures);
    return failures != 0;
}
