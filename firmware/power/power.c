/* SPDX-License-Identifier: MIT */
/* See power.h. Decisions where docs/power.md says nothing are in README.md, "Behaviour". */
#include "power.h"

/* ohm at -20, -15 .. 90 C */
static const int32_t NTC[] = {77523, 59606, 46290, 36290, 28704, 22897, 18410, 14916, 12171, 10000, 8269,
                              6881, 5759, 4847, 4101, 3488, 2981, 2559, 2207, 1912, 1662, 1451, 1272};
/* 5 cells at rest: mV, percent */
static const int32_t CHARGE[][2] = {{16300, 0}, {17500, 10}, {18250, 30}, {18750, 50},
                                    {19500, 70}, {20000, 85}, {20700, 100}};

int pw_celsius(int32_t ohm) {
    const int n = (int)(sizeof NTC / sizeof NTC[0]);
    if (ohm >= NTC[0]) return -20;
    for (int i = 1; i < n; i++)
        if (ohm >= NTC[i]) {
            const int32_t span = NTC[i - 1] - NTC[i];
            return -20 + 5 * i - ((ohm - NTC[i]) * 5 + span / 2) / span;
        }
    return 90;
}

static int percent(int32_t mv) {
    const int n = (int)(sizeof CHARGE / sizeof CHARGE[0]);
    if (mv <= CHARGE[0][0]) return 0;
    for (int i = 1; i < n; i++)
        if (mv < CHARGE[i][0])
            return CHARGE[i - 1][1] + (mv - CHARGE[i - 1][0]) * (CHARGE[i][1] - CHARGE[i - 1][1]) /
                   (CHARGE[i][0] - CHARGE[i - 1][0]);
    return 100;
}

void pw_init(pw *p, const pw_cfg *cfg, int latched) {
    for (unsigned i = 0; i < sizeof *p; i++) ((volatile char *)p)[i] = 0;
    p->cfg = *cfg;
    if (p->cfg.cal_q16 < 58000 || p->cfg.cal_q16 > 73000) p->cfg.cal_q16 = 65536;
    if (p->cfg.cap_mah > 20000) p->cfg.cap_mah = 0;
    p->cfg.ntc_off = p->cfg.ntc_off == 1;
    p->mohm = p->pct = -1;
    if (latched) p->state = PW_FAULT, p->why = latched == PW_SOURCE ? PW_SOURCE : PW_RAIL;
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

static void switch_off(pw *p, pw_why why) {
    go(p, PW_OFF, why);
    p->off_at = p->now;
    p->press_live = 0;
    p->armed = 0;                       /* a button still held does nothing more */
}

static void fault(pw *p, pw_why why) {
    go(p, PW_FAULT, why);
    p->off_at = p->now;
    p->press_live = 0;
    p->armed = 0;
}

/* Something to say to the host before the rails go; with no host there is nobody to say it to. */
static void halt(pw *p, pw_why why) {
    if (p->host) go(p, PW_HALTING, why);
    else switch_off(p, why);
}

static void begin(pw *p) {              /* a new attempt to start: forget the last run */
    p->host_seen = p->key_done = p->rail_seen = p->warn_low = 0;
    p->key_at = p->rail_bad = p->source_bad = p->low_warn_since = p->low_halt_since = 0;
    p->ntc = p->ntc_pulse = p->ntc_bad = p->steps = p->have_last = 0;
    p->ntc_at = p->now + 100;           /* after the pack's eFuse has come up */
    p->gauge_at = p->now;
    p->n = 0;
    p->sum_mv = p->sum_ma = p->sum_ina = 0;
    p->mohm = p->pct = -1;
    p->ma = 0;
    go(p, PW_CHECKING, PW_NONE);
}

/* one reading per PW_NTC_EVERY: the wire at rest, then loaded with 2.2k for PW_NTC_PULSE. Both
 * through the same divider, so its tolerance drops out and the pack voltage is not needed. */
static void thermistor(pw *p, const pw_in *in, pw_out *out, int32_t pack) {
    if (pack < PW_PACK_THERE) {
        p->ntc = p->ntc_pulse = p->ntc_bad = 0;
        p->ntc_at = p->now + 100;
        return;
    }
    if (!p->ntc_pulse) {
        if ((int32_t)(p->now - p->ntc_at) < 0) return;
        p->th_idle = in->th_mv;
        p->ntc_pulse = 1;
        p->ntc_at = p->now;
    } else if (p->now - p->ntc_at >= PW_NTC_PULSE) {
        const int32_t th = in->th_mv;
        int good = p->th_idle > pack / 2 && th > 100 && th < p->th_idle - p->th_idle / 32;
        int32_t ohm = good ? 2200 * (p->th_idle - th) / th : 0;
        if (ohm > 100000 || ohm < 500) good = 0;
        p->ntc = good ? 1 : 2;
        if (good) p->ntc_c = pw_celsius(ohm), p->ntc_bad = 0;
        else if (p->ntc_bad < 255) p->ntc_bad++;
        p->ntc_pulse = 0;
        p->ntc_at = p->now + PW_NTC_EVERY - PW_NTC_PULSE;
        return;
    }
    out->ntc_test = 1;
}

static void gauge(pw *p, const pw_in *in, int32_t pack) {
    p->sum_mv += pack;
    p->n++;
    if (in->ina_ok) p->sum_ma += in->ma, p->sum_ina++;
    if (p->now - p->gauge_at < PW_GAUGE_EVERY) return;
    const int32_t mv = p->sum_mv / (int32_t)p->n;
    const int ina = p->sum_ina * 2 > (int32_t)p->n;
    const int32_t ma = ina ? p->sum_ma / p->sum_ina : 0;
    p->gauge_at = p->now;
    p->n = 0;
    p->sum_mv = p->sum_ma = p->sum_ina = 0;
    if (mv < PW_PACK_THERE) {
        p->pct = p->mohm = -1;
        p->have_last = 0;
        return;
    }
    p->ma = ma;
    /* source resistance from a step of load, while the pack alone feeds */
    if (p->usb || !ina) p->have_last = 0;
    else {
        if (p->have_last) {
            const int32_t di = ma - p->last_ma, dv = mv - p->last_mv;
            if (di >= 300 || di <= -300) {
                const int32_t r = -dv * 1000 / di;
                if (r >= 0 && r < 5000) {
                    p->mohm = p->mohm < 0 ? r : (3 * p->mohm + r) / 4;
                    p->steps += p->steps < 255;
                }
            }
        }
        p->have_last = 1;
        p->last_ma = ma;
        p->last_mv = mv;
    }
    const int32_t rest = p->usb || !ina ? mv : mv + ma * (p->mohm < 0 ? 200 : p->mohm) / 1000;
    const int now = percent(rest);
    p->pct = p->pct < 0 ? now : (7 * p->pct + now + (now > p->pct ? 7 : 0)) / 8;
}

static int held_for(const pw *p, uint32_t ms) { return p->press_live && p->btn && p->btn_raw && p->now - p->btn_at >= ms; }

void pw_step(pw *p, const pw_in *in, pw_out *out, uint32_t now_ms) {
    p->now = now_ms;
    for (unsigned i = 0; i < sizeof *out; i++) ((volatile char *)out)[i] = 0;
    uint32_t *const kept[] = {&p->since, &p->off_at, &p->key_at, &p->btn_at, &p->btn_raw_at, &p->host_down_at,
                              &p->status_at};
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

    if (in->vbus_mv >= PW_USB_ON) p->usb = 1;
    else if (in->vbus_mv < PW_USB_OFF) p->usb = 0;
    /* The pack is seen behind its eFuse (PA5): the drop across that is added back while the pack
     * feeds. 0 with SHDN low. Without the INA226 it reads low by the drop, about 0.2 V. */
    p->raw_mv = in->out_mv < 0 ? 0 : in->out_mv > 40000 ? 40000 : in->out_mv;
    const int32_t fed = !p->usb && in->ina_ok && in->ma > 0 ? in->ma < 4000 ? in->ma : 4000 : 0;
    p->drop_mv = fed * PW_EFUSE_MOHM / 1000;
    const int32_t pack = (int32_t)((uint32_t)p->raw_mv * p->cfg.cal_q16 >> 16) + p->drop_mv;
    p->pack_mv = pack;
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
        if (held_for(p, PW_HOLD_OFF)) { switch_off(p, PW_BUTTON); break; }
        thermistor(p, in, out, pack);
        if (p->now - p->since < PW_CHECK) break;
        if (!p->usb) {
            if (pack < PW_PACK_START) { go(p, PW_REFUSED, PW_LOW); break; }
            if (!p->cfg.ntc_off) {
                if (p->ntc == 0) break;                 /* the first pulse is still running */
                if (p->ntc == 2) { go(p, PW_REFUSED, PW_NTC); break; }
                if (p->ntc_c >= PW_HOT_HALT) { go(p, PW_REFUSED, PW_HOT); break; }
            }
        }
        go(p, PW_ON, PW_NONE);
        break;

    case PW_ON:
    case PW_HALTING: {
        const uint32_t on_for = p->now - p->since;
        thermistor(p, in, out, pack);
        gauge(p, in, pack);
        if (p->host && !p->host_seen) p->host_seen = 1;

        if (!p->usb && in->out_mv < PW_OUT_UP) {        /* first: the rails follow it down */
            if (++p->source_bad >= PW_SOURCE_GONE) { fault(p, PW_SOURCE); break; }
        } else p->source_bad = 0;
        /* rail eFuses: from the start until halting ends, rail_seen survives the change of state */
        if (p->source_bad) {
        } else if (!p->rail_seen) {
            if (in->rail_ok && on_for >= PW_EN12_AFTER) p->rail_seen = 1;
            else if (on_for >= PW_EN12_AFTER + PW_RAIL_UP) { fault(p, PW_RAIL); break; }
        } else if (!in->rail_ok) {
            if (++p->rail_bad >= 2) { fault(p, PW_RAIL); break; }
        } else p->rail_bad = 0;

        if (held_for(p, PW_HOLD_OFF)) { switch_off(p, PW_BUTTON); break; }

        if (p->state == PW_HALTING) {
            if (p->host_seen && !p->host && p->now - p->host_down_at >= PW_HOST_OFF_HALTING - PW_HOST_ON)
                switch_off(p, p->why);
            else if (on_for >= PW_HALT_MOST) switch_off(p, p->why);
            break;
        }

        if (released && !p->press_used && held >= PW_PRESS) { halt(p, PW_BUTTON); break; }
        if (p->host_seen && !p->host && p->now - p->host_down_at >= PW_HOST_GONE - PW_HOST_ON) {
            switch_off(p, PW_NONE);                     /* it shut itself down */
            break;
        }
        if (!p->host_seen && !p->key_done && on_for >= PW_EN12_AFTER + PW_KEY_AFTER)
            p->key_done = 1, p->key_at = p->now;

        /* pack rules hold only while the pack feeds */
        if (!p->usb && pack < PW_PACK_WARN) {
            if (!p->low_warn_since) p->low_warn_since = p->now | 1;
            else if (p->now - p->low_warn_since >= PW_LOW_WARN_FOR) p->warn_low = 1;
        } else {
            p->low_warn_since = 0;
            if (p->usb || pack > PW_PACK_WARN + 200) p->warn_low = 0;
        }
        if (!p->usb && pack < PW_PACK_HALT) {
            if (!p->low_halt_since) p->low_halt_since = p->now | 1;
            else if (p->now - p->low_halt_since >= PW_LOW_HALT_FOR) { halt(p, PW_LOW); break; }
        } else p->low_halt_since = 0;
        if (!p->usb && !p->cfg.ntc_off) {
            if (p->ntc == 1 && p->ntc_c >= PW_HOT_HALT) { halt(p, PW_HOT); break; }
            if (p->ntc_bad >= PW_NTC_BAD_MOST) { halt(p, PW_NTC); break; }
        }
        if (!p->usb && p->steps >= 3 && p->mohm > PW_WEAK_HALT) { halt(p, PW_WEAK); break; }
        break;
    }

    case PW_REFUSED:
        if (p->now - p->since >= PW_REFUSE_SHOWN) switch_off(p, p->why);
        break;
    }

    /* outputs follow the state: nothing is on by memory */
    const int running = p->state == PW_ON || p->state == PW_HALTING;
    const uint32_t t = p->now - p->since;
    out->shdn_low = !(running || p->state == PW_CHECKING);
    out->en5 = running;
    out->en12 = running && (p->state == PW_HALTING || t >= PW_EN12_AFTER);
    out->cp2 = running;
    out->usb_off = p->state == PW_FAULT && p->why == PW_RAIL;
    if (out->shdn_low) out->ntc_test = 0;
    out->host_key = p->state == PW_ON && p->key_done && p->now - p->key_at < PW_KEY_PULSE;
    out->latched = p->state == PW_FAULT ? (uint8_t)p->why : 0;
    out->tx_on = in->host_on;

    const int warn = p->warn_low || (p->ntc == 1 && p->ntc_c >= PW_HOT_WARN && !p->usb) ||
                     (p->mohm > PW_WEAK_WARN && !p->usb);
    switch (p->state) {
    case PW_OFF: break;
    case PW_CHECKING: out->led_green = 1; break;
    case PW_ON: out->led_green = 1; out->led_red = warn; break;
    case PW_HALTING: out->led_green = (p->now >> 8) & 1; out->led_red = p->why != PW_BUTTON; break;
    case PW_REFUSED: out->led_red = (p->now >> 8) & 1; break;
    case PW_FAULT: out->led_red = t < PW_FAULT_SHOWN; break;    /* the pack may be nearly empty */
    }

    if (p->save_due) out->save = 1, p->save_due = 0;
    /* A second since the rails went off before the clocks stop, so that the wait is over on waking. */
    out->sleep = (p->state == PW_OFF || p->state == PW_FAULT) && !in->button && !p->btn_raw && p->armed &&
                 p->now - p->btn_raw_at >= PW_DEBOUNCE && p->now - p->off_at >= PW_RESTART && !p->reply_due &&
                 !out->led_red;          /* the time stands still in Stop: the red goes out first */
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
    if (word(&s, "cal ")) {                     /* the multimeter's reading of the pack input, mV */
        const int32_t mv = number(s);
        const int32_t behind = mv - p->drop_mv;      /* what PA5 should read */
        const int ok = p->state == PW_ON && p->raw_mv >= PW_PACK_THERE && behind >= p->raw_mv - p->raw_mv / 10 &&
                       behind <= p->raw_mv + p->raw_mv / 10;
        if (ok) p->cfg.cal_q16 = ((uint32_t)behind << 16) / (uint32_t)p->raw_mv, p->save_due = 1;
        answer(p, "cal", ok, (int32_t)p->cfg.cal_q16);
    } else if (word(&s, "cap ")) {
        const int32_t mah = number(s);
        const int ok = mah == 0 || (mah >= 500 && mah <= 20000);
        if (ok) p->cfg.cap_mah = (uint32_t)mah, p->save_due = 1;
        answer(p, "cap", ok, (int32_t)p->cfg.cap_mah);
    } else if (word(&s, "ntc ")) {
        const int off = s[0] == 'o' && s[1] == 'f' && s[2] == 'f' && !s[3];
        const int on = s[0] == 'o' && s[1] == 'n' && !s[2];
        if (off || on) p->cfg.ntc_off = (uint32_t)off, p->save_due = 1;
        answer(p, "ntc", off || on, !p->cfg.ntc_off);
    }
}

void pw_rx(pw *p, char c) {
    if (c == '\r' || c == '\n') {
        if (p->rx_n && !p->rx_bad) p->rx[p->rx_n] = 0, command(p, p->rx, p->rx_n);
        p->rx_n = p->rx_bad = 0;
    } else if (c < ' ' || c > '~' || p->rx_n >= sizeof p->rx - 1) p->rx_bad = 1;
    else p->rx[p->rx_n++] = c;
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
    static const char *const WHY[] = {"", "button", "low", "hot", "ntc", "weak", "rail", "source"};
    text t = {buf, buf + size - 5};
    str(&t, "$S state=");
    str(&t, STATE[p->state]);
    if (p->why != PW_NONE && p->state != PW_ON && p->state != PW_CHECKING) str(&t, " why="), str(&t, WHY[p->why]);
    if (p->state == PW_HALTING) {
        const uint32_t gone = p->now - p->since;
        field(&t, " left=", (int32_t)((PW_HALT_MOST - (gone < PW_HALT_MOST ? gone : PW_HALT_MOST) + 999) / 1000));
    }
    if (p->state == PW_ON || p->state == PW_HALTING) {
        str(&t, p->usb ? " src=usb" : " src=pack");
        if (p->pct >= 0) {
            field(&t, " mv=", p->pack_mv);
            field(&t, " batt=", p->pct);
        }
        if (p->ma > 0) field(&t, " ma=", p->ma);
        if (!p->usb) {
            if (p->pct >= 0 && p->cfg.cap_mah && p->ma > 50)
                field(&t, " min=", (int32_t)(p->cfg.cap_mah * (uint32_t)p->pct / 100 * 60 / (uint32_t)p->ma));
            if (p->mohm >= 0) field(&t, " mohm=", p->mohm);
        }
        if (p->ntc == 1) field(&t, " temp=", p->ntc_c);
        if (p->array_ok) field(&t, " array=", p->array_dc);
        const int low = p->warn_low, hot = !p->usb && p->ntc == 1 && p->ntc_c >= PW_HOT_WARN;
        const int weak = !p->usb && p->mohm > PW_WEAK_WARN;
        if (low || hot || weak) {
            str(&t, " warn=");
            if (low) str(&t, "low");
            if (hot) str(&t, low ? ",hot" : "hot");
            if (weak) str(&t, low || hot ? ",weak" : "weak");
        }
    }
    return seal(buf, &t);
}
