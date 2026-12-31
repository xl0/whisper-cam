/* SPDX-License-Identifier: MIT */
/* See power.h. Decisions where docs/boards/power.md says nothing are in README.md, "Behaviour". */
#include "power.h"

/* a battery of two Li-ion cells at rest: mV, percent */
static const int32_t CHARGE[][2] = {{6520, 0},  {7000, 10}, {7300, 30}, {7500, 50},
                                    {7800, 70}, {8000, 85}, {8300, 100}};

static int percent(int32_t mv) {
    const int n = (int)(sizeof CHARGE / sizeof CHARGE[0]);
    if (mv <= CHARGE[0][0]) return 0;
    for (int i = 1; i < n; i++)
        if (mv < CHARGE[i][0])
            return CHARGE[i - 1][1] + (mv - CHARGE[i - 1][0]) * (CHARGE[i][1] - CHARGE[i - 1][1]) /
                   (CHARGE[i][0] - CHARGE[i - 1][0]);
    return 100;
}

static int32_t within(int32_t v, int32_t most) { return v < 0 ? 0 : v > most ? most : v; }

void pw_init(pw *p, const pw_cfg *cfg, int latched) {
    for (unsigned i = 0; i < sizeof *p; i++) ((volatile char *)p)[i] = 0;
    p->cfg = *cfg;
    if (p->cfg.cap_mah > 20000) p->cfg.cap_mah = 0;
    for (int k = 0; k < PW_BATTERIES; k++) p->batt[k].pct = -1;
    p->usb_ma = PW_USB_MA;
    if (latched) p->state = PW_FAULT, p->why = PW_RAIL;
}

/* The millisecond counter comes round after 49.7 days: a time kept for long is dragged along behind
 * it, so that its age stays past every limit instead of starting again. */
static void age(const pw *p, uint32_t *at) {
    if (p->now - *at > PW_LONG) *at = p->now - PW_LONG;
}

static void go(pw *p, pw_state s, pw_why why) {
    p->state = s;
    p->why = why;
    p->since = p->now;
}

/* off or latched: what stops the unit */
static void stop(pw *p, pw_state s, pw_why why) {
    go(p, s, why);
    p->off_at = p->now;
    p->press_live = 0;
    p->armed = 0;                       /* a button still held does nothing more */
    p->usb_tripped = p->usb_held = 0;
}

/* Something to say to the host before the rails go; with no host there is nobody to say it to. */
static void halt(pw *p, pw_why why) {
    if (p->host) go(p, PW_HALTING, why);
    else stop(p, PW_OFF, why);
}

static void begin(pw *p) {              /* a new attempt to start: forget the last run */
    p->host_seen = p->key_done = p->warn_low = p->rail_bad = p->source_bad = 0;
    p->key_at = p->low_warn_since = p->low_halt_since = p->over = 0;
    for (int k = 0; k < PW_BATTERIES; k++) p->batt[k].low_at = 0;
    go(p, PW_CHECKING, PW_NONE);
}

static void forget(pw_batt *b) {        /* gone, or to be found again */
    b->there = b->off = 0;
    b->low_at = b->mah = b->ma_ms = 0;
    b->sum_mv = b->sum_ma = b->mv = b->ma = 0;
    b->pct = -1;
}

/* the best of the batteries that are not switched off */
static int32_t best(const pw *p, const int32_t *mv) {
    int32_t most = 0;
    for (int k = 0; k < PW_BATTERIES; k++)
        if (!p->batt[k].off && mv[k] > most) most = mv[k];
    return most;
}

static void batteries(pw *p, const int32_t *mv) {
    for (int k = 0; k < PW_BATTERIES; k++) {
        pw_batt *b = &p->batt[k];
        if ((mv[k] >= PW_BATT_THERE) == b->there) b->there_at = p->now;
        else if (p->now - b->there_at >= PW_DEBOUNCE) {
            if (b->there) forget(b);
            else b->there = 1;
            b->there_at = p->now;
        }
        if (b->off && mv[k] > PW_BATT_CHANGED) forget(b);
    }
}

/* Switch an empty battery off while the other can carry; never the last source (that is the halt's). */
static void drop_empty(pw *p, const int32_t *mv) {
    for (int k = 0; k < PW_BATTERIES; k++) {
        pw_batt *b = &p->batt[k];
        const int other = 1 - k;
        if (b->there && !b->off && mv[k] < PW_BATT_DROP && !p->batt[other].off && mv[other] >= PW_BATT_HALT) {
            if (!b->low_at) b->low_at = p->now | 1;
            else if (p->now - b->low_at >= PW_DROP_FOR) b->off = 1;
        } else b->low_at = 0;
    }
}

/* USB over its contract with a battery fit to take over: off, and again after a while */
static void usb_limit(pw *p, const int32_t *mv, int32_t ma) {
    const int32_t fit = best(p, mv);
    if (p->usb_held && p->now - p->held_at >= PW_USB_RETRY) p->usb_held = 0;
    if (p->usb_tripped) {
        const int weak = p->usb && fit < PW_BATT_HALT;
        if (weak) p->usb_held = 1, p->held_at = p->now;
        if (weak || !p->usb || p->now - p->trip_at >= PW_USB_RETRY) p->usb_tripped = 0, p->over = 0;
    } else if (p->usb && !p->usb_held && ma > p->usb_ma && fit >= PW_BATT_START) {
        if (++p->over >= PW_USB_OVER_FOR) p->usb_tripped = 1, p->trip_at = p->now;
    } else p->over = 0;
}

static void gauge(pw *p, const int32_t *mv, const int32_t *ma) {
    for (int k = 0; k < PW_BATTERIES; k++) {
        pw_batt *b = &p->batt[k];
        if (!b->there) continue;
        b->sum_mv += mv[k];
        b->sum_ma += ma[k];
        b->ma_ms += (uint32_t)ma[k];
        while (b->ma_ms >= 3600000u) b->ma_ms -= 3600000u, b->mah++;
    }
    p->n++;
    if (p->now - p->gauge_at < PW_GAUGE_EVERY) return;
    for (int k = 0; k < PW_BATTERIES; k++) {
        pw_batt *b = &p->batt[k];
        /* a battery put in during this round waits for a whole one */
        if (b->there && b->sum_mv / (int32_t)p->n >= PW_BATT_THERE) {
            b->mv = b->sum_mv / (int32_t)p->n;
            b->ma = b->sum_ma / (int32_t)p->n;
            const int now = percent(b->mv + b->ma * PW_BATT_MOHM / 1000);
            b->pct = b->pct < 0 ? now : (7 * b->pct + now + (now > b->pct ? 7 : 0)) / 8;
        }
        b->sum_mv = b->sum_ma = 0;
    }
    p->gauge_at = p->now;
    p->n = 0;
}

static int held_for(const pw *p, uint32_t ms) { return p->press_live && p->btn && p->btn_raw && p->now - p->btn_at >= ms; }

/* ON and HALTING: the sources, the rails and the host */
static void running(pw *p, const pw_in *in, const int32_t *mv, const int32_t *ma, int released, uint32_t held) {
    /* the rail signal first: what carried the camera when it went low tells a source from a rail */
    if (p->now - p->run_at >= PW_EN5_AFTER + PW_VM_AFTER + PW_RAIL_UP && !in->rail_ok) {
        if (!p->rail_bad) p->rail_src = !((p->usb && !p->usb_tripped) || best(p, mv) >= PW_BATT_HALT);
        if (++p->rail_bad >= PW_RAIL_BAD) {
            stop(p, p->rail_src ? PW_OFF : PW_FAULT, p->rail_src ? PW_SOURCE : PW_RAIL);
            return;
        }
    } else p->rail_bad = 0;

    usb_limit(p, mv, ma[PW_USB]);
    drop_empty(p, mv);

    if (!p->usb && best(p, mv) < PW_BATT_THERE) {       /* no eFuse is on: the rails follow */
        if (++p->source_bad >= PW_SOURCE_GONE) { stop(p, PW_OFF, PW_SOURCE); return; }
    } else p->source_bad = 0;

    gauge(p, mv, ma);
    if (p->host) p->host_seen = 1;
    if (held_for(p, PW_HOLD_OFF)) { stop(p, PW_OFF, PW_BUTTON); return; }

    if (p->state == PW_HALTING) {
        if (p->host_seen && !p->host && p->now - p->host_down_at >= PW_HOST_OFF_HALTING - PW_HOST_ON)
            stop(p, PW_OFF, p->why);
        else if (p->now - p->since >= PW_HALT_MOST) stop(p, PW_OFF, p->why);
        return;
    }

    if (released && !p->press_used && held >= PW_PRESS) { halt(p, PW_BUTTON); return; }
    if (p->host_seen && !p->host && p->now - p->host_down_at >= PW_HOST_GONE - PW_HOST_ON) {
        stop(p, PW_OFF, PW_NONE);                       /* it shut itself down */
        return;
    }
    if (!p->host_seen && !p->key_done && p->now - p->run_at >= PW_EN5_AFTER + PW_VM_AFTER + PW_KEY_AFTER)
        p->key_done = 1, p->key_at = p->now;

    const int32_t fit = best(p, mv);
    if (!p->usb && fit < PW_BATT_START) {
        if (!p->low_warn_since) p->low_warn_since = p->now | 1;
        else if (p->now - p->low_warn_since >= PW_LOW_WARN_FOR) p->warn_low = 1;
    } else {
        p->low_warn_since = 0;
        if (p->usb || fit > PW_BATT_START + 200) p->warn_low = 0;
    }
    if (!p->usb && fit < PW_BATT_HALT) {
        if (!p->low_halt_since) p->low_halt_since = p->now | 1;
        else if (p->now - p->low_halt_since >= PW_LOW_HALT_FOR) halt(p, PW_LOW);
    } else p->low_halt_since = 0;
}

void pw_step(pw *p, const pw_in *in, pw_out *out, uint32_t now_ms) {
    p->now = now_ms;
    for (unsigned i = 0; i < sizeof *out; i++) ((volatile char *)out)[i] = 0;
    uint32_t *const kept[] = {&p->since, &p->off_at, &p->run_at, &p->key_at, &p->btn_at, &p->btn_raw_at,
                              &p->host_down_at, &p->status_at};
    for (unsigned i = 0; i < sizeof kept / sizeof kept[0]; i++) age(p, kept[i]);
    if (p->low_warn_since) age(p, &p->low_warn_since), p->low_warn_since |= 1;

    /* button: debounced; a press counts only after the button has been seen up */
    int released = 0;
    uint32_t held = 0;
    if (in->button != p->btn_raw) p->btn_raw = in->button, p->btn_raw_at = p->now;
    if (p->now - p->btn_raw_at >= PW_DEBOUNCE) {
        if (p->btn_raw && !p->btn && p->armed) p->btn = 1, p->btn_at = p->btn_raw_at, p->press_live = 1, p->press_used = 0;
        if (!p->btn_raw) {
            if (p->btn && p->press_live) released = 1, held = p->btn_raw_at - p->btn_at;
            p->btn = p->press_live = 0;
            p->armed = 1;
        }
    }

    int32_t mv[PW_SOURCES], ma[PW_SOURCES];
    for (int k = 0; k < PW_SOURCES; k++) mv[k] = within(in->mv[k], 40000), ma[k] = p->ma[k] = within(in->ma[k], 10000);
    if (mv[PW_USB] >= PW_USB_ON && mv[PW_USB] < PW_USB_OVER) p->usb = 1;
    else if (mv[PW_USB] < PW_USB_OFF || mv[PW_USB] >= PW_USB_OVER) p->usb = 0;
    p->usb_ma = in->usb_ma > 0 ? within(in->usb_ma, PW_USB_MA_MOST) : PW_USB_MA;
    batteries(p, mv);
    if (in->host_on == p->host) p->host_at = p->now;
    else if (p->now - p->host_at >= PW_HOST_ON) {
        p->host = in->host_on;
        p->host_at = p->now;
        if (!p->host) p->host_down_at = p->now;
    }
    p->array_ok = in->array_ok;
    p->array_dc = in->array_dc;

    switch (p->state) {
    case PW_OFF:
    case PW_FAULT:                      /* latched: nothing but a new press leaves it */
        if (p->state == PW_FAULT && released) p->since = p->now;         /* a tap: show the red again */
        if (held_for(p, PW_PRESS) && !p->press_used && p->now - p->off_at >= PW_RESTART)
            p->press_used = 1, begin(p);
        break;

    case PW_CHECKING:
        if (held_for(p, PW_HOLD_OFF)) { stop(p, PW_OFF, PW_BUTTON); break; }
        if (p->now - p->since < PW_CHECK) break;
        if (!p->usb && best(p, mv) < PW_BATT_START) { go(p, PW_REFUSED, PW_LOW); break; }
        go(p, PW_ON, PW_NONE);
        p->run_at = p->gauge_at = p->now;
        p->n = 0;
        for (int k = 0; k < PW_BATTERIES; k++) p->batt[k].sum_mv = p->batt[k].sum_ma = 0;
        break;

    case PW_ON:
    case PW_HALTING:
        running(p, in, mv, ma, released, held);
        break;

    case PW_REFUSED:
        if (p->now - p->since >= PW_REFUSE_SHOWN) stop(p, PW_OFF, p->why);
        break;
    }

    /* outputs follow the state: nothing is on by memory */
    const int run = p->state == PW_ON || p->state == PW_HALTING;
    const int inputs = run || p->state == PW_CHECKING;
    for (int k = 0; k < PW_BATTERIES; k++) out->off[k] = !inputs || p->batt[k].off;
    out->off[PW_USB] = !inputs || p->usb_tripped;
    out->clk = run;
    out->en5 = run && p->now - p->run_at >= PW_EN5_AFTER;
    out->en_vm = run && p->now - p->run_at >= PW_EN5_AFTER + PW_VM_AFTER;
    out->rail_pull = run;
    out->host_key = p->state == PW_ON && p->key_done && p->now - p->key_at < PW_KEY_PULSE;
    out->latched = p->state == PW_FAULT ? (uint8_t)p->why : 0;
    out->tx_on = in->host_on;

    switch (p->state) {
    case PW_OFF: break;
    case PW_CHECKING: out->led_green = 1; break;
    case PW_ON: out->led_green = 1; out->led_red = p->warn_low; break;
    case PW_HALTING: out->led_green = (p->now >> 8) & 1; out->led_red = p->why != PW_BUTTON; break;
    case PW_REFUSED: out->led_red = (p->now >> 8) & 1; break;
    case PW_FAULT: out->led_red = p->now - p->since < PW_FAULT_SHOWN; break;     /* the batteries may be low */
    }

    if (p->save_due) out->save = 1, p->save_due = 0;
    /* A second since the rails went off before the clocks stop, so that the wait is over on waking. */
    out->sleep = (p->state == PW_OFF || p->state == PW_FAULT) && !in->button && !p->btn_raw && p->armed &&
                 p->now - p->btn_raw_at >= PW_DEBOUNCE && p->now - p->off_at >= PW_RESTART && !p->reply_due &&
                 !out->led_red;          /* the time stands still in Stop: the red goes out first */
    /* asleep, a change of battery is not seen: what is known of them ends here */
    if (out->sleep)
        for (int k = 0; k < PW_BATTERIES; k++) forget(&p->batt[k]);
}

/* ---- the serial line ---- */

uint8_t pw_checksum(const char *s, int n) {
    uint8_t x = 0;
    for (int i = 0; i < n; i++) x ^= (uint8_t)s[i];
    return x;
}

typedef struct { char *at, *end; } text;
static void ch(text *t, char c) { if (t->at < t->end) *t->at++ = c; }
static void str(text *t, const char *s) { while (*s) ch(t, *s++); }
static void num(text *t, int32_t v) {
    char d[12];
    int n = 0;
    uint32_t u = v < 0 ? 0u - (uint32_t)v : (uint32_t)v;
    if (v < 0) ch(t, '-');
    do d[n++] = (char)('0' + u % 10), u /= 10; while (u);
    while (n) ch(t, d[--n]);
}
static void field(text *t, const char *key, int32_t v) { str(t, key); num(t, v); }

/* "*XX" CR LF after buf[1..]; returns the length */
static int seal(char *buf, text *t) {
    const uint8_t x = pw_checksum(buf + 1, (int)(t->at - buf) - 1);
    t->end += 5;
    ch(t, '*');
    ch(t, "0123456789ABCDEF"[x >> 4]);
    ch(t, "0123456789ABCDEF"[x & 15]);
    ch(t, '\r');
    ch(t, '\n');
    return (int)(t->at - buf);
}

static int word(const char **s, const char *w) {
    const char *a = *s;
    while (*w && *a == *w) a++, w++;
    if (*w) return 0;
    *s = a;
    return 1;
}
static int32_t number(const char *s) {          /* digits only, at most 6; else -1 */
    int32_t v = 0;
    int n = 0;
    for (; *s >= '0' && *s <= '9' && n < 6; s++, n++) v = v * 10 + (*s - '0');
    return n && !*s ? v : -1;
}
static int hex(char c) {
    return c >= '0' && c <= '9' ? c - '0' : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
}

static void answer(pw *p, const char *what, int ok, int32_t value) {
    text t = {p->reply, p->reply + sizeof p->reply - 6};
    str(&t, "$R ");
    str(&t, what);
    str(&t, ok ? " ok " : " no ");
    num(&t, value);
    p->reply_due = (uint8_t)seal(p->reply, &t);
}

static void command(pw *p, char *line, int n) {
    if (n >= 3 && line[n - 3] == '*') {
        if (hex(line[n - 2]) * 16 + hex(line[n - 1]) != pw_checksum(line, n - 3)) return;
        line[n - 3] = 0;
    }
    const char *s = line;
    if (word(&s, "cap ")) {
        const int32_t mah = number(s);
        const int ok = mah == 0 || (mah >= 500 && mah <= 20000);
        if (ok) p->cfg.cap_mah = (uint32_t)mah, p->save_due = 1;
        answer(p, "cap", ok, (int32_t)p->cfg.cap_mah);
    }
}

void pw_rx(pw *p, char c) {
    if (c == '\r' || c == '\n') {
        if (p->rx_n && !p->rx_bad) p->rx[p->rx_n] = 0, command(p, p->rx, p->rx_n);
        p->rx_n = p->rx_bad = 0;
    } else if (c < ' ' || c > '~' || p->rx_n >= sizeof p->rx - 1) p->rx_bad = 1;
    else p->rx[p->rx_n++] = c;
}

/* " a_mv=..." and so on, for a battery that is there */
static void battery(text *t, const pw_batt *b, char name) {
    if (!b->there || b->pct < 0) return;
    const char mv[] = {' ', name, '_', 'm', 'v', '=', 0}, ma[] = {' ', name, '_', 'm', 'a', '=', 0};
    const char pct[] = {' ', name, '_', 'p', 'c', 't', '=', 0}, mah[] = {' ', name, '_', 'm', 'a', 'h', '=', 0};
    field(t, mv, b->mv);
    field(t, ma, b->ma);
    field(t, pct, b->pct);
    field(t, mah, (int32_t)b->mah);
}

static void item(text *t, int *n, const char *word_) {
    str(t, (*n)++ ? "," : "");
    str(t, word_);
}

static void status(const pw *p, text *t) {
    static const char *const NAME[] = {"a", "b", "usb"};
    const int usb_feeds = p->usb && !p->usb_tripped;
    int n = 0;
    for (int k = 0; k < PW_SOURCES; k++)
        if (p->ma[k] >= 100) {
            if (!n) str(t, " src=");
            item(t, &n, NAME[k]);
        }

    int fit = 0, pct = 0, known = 0, ma = 0;
    for (int k = 0; k < PW_BATTERIES; k++) {
        const pw_batt *b = &p->batt[k];
        if (!b->there || b->off) continue;
        fit += b->mv >= PW_BATT_HALT;
        ma += b->ma;
        if (b->pct >= 0) pct += b->pct, known++;
    }
    /* 9 V x contract x 0.8 */
    field(t, " pmax=", p->usb ? p->usb_ma * 72 / 10 : fit > 1 ? PW_PMAX_TWO : PW_PMAX_ONE);
    if (p->usb) field(t, " usb=", p->usb_ma);
    if (known) {
        field(t, " batt=", pct / known);
        if (!usb_feeds && p->cfg.cap_mah && ma > 50)
            field(t, " min=", (int32_t)(p->cfg.cap_mah * (uint32_t)pct / 100 * 60 / (uint32_t)ma));
    }
    battery(t, &p->batt[PW_A], 'a');
    battery(t, &p->batt[PW_B], 'b');
    if (p->array_ok) field(t, " array=", p->array_dc);

    if (p->warn_low || p->batt[PW_A].off || p->batt[PW_B].off || p->usb_tripped) {
        str(t, " warn=");
        n = 0;
        if (p->warn_low) item(t, &n, "low");
        if (p->batt[PW_A].off) item(t, &n, "a-empty");
        if (p->batt[PW_B].off) item(t, &n, "b-empty");
        if (p->usb_tripped) item(t, &n, "usb-weak");
    }
}

int pw_tx(pw *p, char *buf, int size) {
    if (p->reply_due) {
        const int n = p->reply_due <= size ? p->reply_due : 0;
        for (int i = 0; i < n; i++) buf[i] = p->reply[i];
        p->reply_due = 0;
        return n;
    }
    if (p->state == PW_OFF && p->told_state == PW_OFF) return 0;
    if (p->state == p->told_state && p->now - p->status_at < (p->state == PW_HALTING ? 200u : PW_STATUS_EVERY))
        return 0;
    p->status_at = p->now;
    p->told_state = p->state;

    static const char *const STATE[] = {"off", "check", "on", "halt", "refused", "fault"};
    static const char *const WHY[] = {"", "button", "low", "rail", "source"};
    text t = {buf, buf + size - 5};
    str(&t, "$S state=");
    str(&t, STATE[p->state]);
    if (p->why != PW_NONE && p->state != PW_ON && p->state != PW_CHECKING) str(&t, " why="), str(&t, WHY[p->why]);
    if (p->state == PW_HALTING) {
        const uint32_t gone = p->now - p->since;
        field(&t, " left=", (int32_t)((PW_HALT_MOST - (gone < PW_HALT_MOST ? gone : PW_HALT_MOST) + 999) / 1000));
    }
    if (p->state == PW_ON || p->state == PW_HALTING) status(p, &t);
    return seal(buf, &t);
}
