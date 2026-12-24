/* SPDX-License-Identifier: MIT */
/* The power microcontroller's behaviour (docs/power.md 5), without a register in it: inputs and the
 * time in, outputs out. Call pw_step() every millisecond; feed received bytes to pw_rx(); send what
 * pw_tx() returns. Voltages are at the node named, in mV, not yet calibrated. */
#ifndef POWER_H
#define POWER_H
#include <stdint.h>

enum {                                  /* every limit; times in ms */
    PW_DEBOUNCE = 20, PW_PRESS = 300, PW_HOLD_OFF = 6000, PW_RESTART = 1000,
    PW_CHECK = 300,                     /* SHDN released, then this long before the sources are judged */
    PW_EN12_AFTER = 100, PW_RAIL_UP = 100,      /* rail eFuses must report good this long after EN12 */
    PW_KEY_AFTER = 3000, PW_KEY_PULSE = 200,
    PW_HOST_ON = 100, PW_HOST_GONE = 5000, PW_HOST_OFF_HALTING = 500,
    PW_HALT_MOST = 30000, PW_REFUSE_SHOWN = 3000,
    PW_LOW_WARN_FOR = 1000, PW_LOW_HALT_FOR = 5000,
    PW_NTC_EVERY = 2000, PW_NTC_PULSE = 50, PW_NTC_BAD_MOST = 5,
    PW_GAUGE_EVERY = 500, PW_STATUS_EVERY = 1000,
    PW_SOURCE_GONE = 5,
    PW_USB_ON = 13500, PW_USB_OFF = 13000,      /* mV at VBUS */
    PW_PACK_START = 16300, PW_PACK_WARN = 17000, PW_PACK_HALT = 16300, PW_PACK_THERE = 8000,
    PW_OUT_UP = 12000,                  /* mV after the pack's eFuse */
    PW_EFUSE_MOHM = 150,                /* typical, TPS26600 */
    PW_FAULT_SHOWN = 60000,             /* the red light of a latched fault */
    PW_LONG = 1 << 30,                  /* no time is kept as older than this */
    PW_HOT_WARN = 55, PW_HOT_HALT = 60,
    PW_WEAK_WARN = 500, PW_WEAK_HALT = 1000,    /* mOhm */
};

typedef enum { PW_OFF, PW_CHECKING, PW_ON, PW_HALTING, PW_REFUSED, PW_FAULT } pw_state;
typedef enum { PW_NONE, PW_BUTTON, PW_LOW, PW_HOT, PW_NTC, PW_WEAK, PW_RAIL, PW_SOURCE } pw_why;

typedef struct {
    uint32_t cal_q16;                   /* true pack voltage / measured; 65536 = 1 */
    uint32_t cap_mah;                   /* 0: unknown, then no minutes are told */
    uint32_t ntc_off;                   /* 1: a dock without a thermistor wire */
} pw_cfg;

typedef struct {
    uint8_t button;                     /* 1: held down */
    uint8_t host_on;                    /* the host's 3.3 V */
    uint8_t rail_ok;                    /* PC14 high: both rail eFuses content */
    uint8_t ina_ok, array_ok;
    int32_t th_mv;                      /* at the TH wire */
    int32_t out_mv;                     /* after the pack's eFuse (PA5): the pack's voltage is from here */
    int32_t vbus_mv;
    int32_t ma;                         /* INA226, from the mux */
    int32_t array_dc;                   /* TMP102, 0.1 C */
} pw_in;

typedef struct {
    uint8_t shdn_low, en5, en12, cp2, usb_off, ntc_test, host_key, led_red, led_green;
    uint8_t tx_on;                      /* the host is powered: PA2 may drive */
    uint8_t latched;                    /* a fault's pw_why, else 0: keep over a reset, give to pw_init */
    uint8_t save;                       /* cfg changed: store it (one step) */
    uint8_t sleep;                      /* nothing to do until the button: stop the clocks */
} pw_out;

typedef struct {
    pw_cfg cfg;
    pw_state state;
    pw_why why;                         /* of a halt, refusal or fault */
    uint32_t now, since, off_at;        /* since: of the state */
    /* button */
    uint8_t btn, btn_raw, armed, press_live, press_used;   /* used: it started the unit */
    uint32_t btn_raw_at, btn_at;        /* btn_at: when the press began */
    /* sources and host */
    uint8_t usb, host, host_seen, key_done, rail_seen;
    uint32_t host_at, host_down_at, rail_bad, source_bad, key_at;
    uint32_t low_warn_since, low_halt_since;    /* 0: not low */
    uint8_t warn_low;
    /* thermistor */
    uint32_t ntc_at;
    int32_t ntc_c;                      /* valid if ntc == 1 */
    int32_t th_idle;
    uint8_t ntc, ntc_pulse, ntc_bad;    /* ntc: 0 not yet, 1 good, 2 open or shorted */
    /* gauge */
    uint32_t gauge_at, n;
    int32_t sum_mv, sum_ma, sum_ina, last_mv, last_ma;
    int32_t mohm, pct, ma;              /* -1: unknown */
    uint8_t steps, have_last;           /* steps of load measured */
    /* serial */
    char rx[24];
    uint8_t rx_n, rx_bad, reply_due, save_due;
    char reply[40];
    uint32_t status_at;
    pw_state told_state;
    int32_t raw_mv, drop_mv, pack_mv, array_dc;  /* PA5; across the eFuse; the pack's */
    uint8_t array_ok;
} pw;

void pw_init(pw *p, const pw_cfg *cfg, int latched);
void pw_step(pw *p, const pw_in *in, pw_out *out, uint32_t now_ms);
void pw_rx(pw *p, char c);
/* A line to send, if one is due: writes it with CR LF and returns its length, else 0. */
int pw_tx(pw *p, char *buf, int size);
uint8_t pw_checksum(const char *s, int n);
int pw_celsius(int32_t ohm);            /* of the pack's 10k thermistor, beta 3435 */

#endif
