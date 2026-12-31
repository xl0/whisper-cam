/* SPDX-License-Identifier: MIT */
/* The power microcontroller's behaviour (docs/boards/power.md 5), without a register in it: inputs and the
 * time in, outputs out. Call pw_step() every millisecond; feed received bytes to pw_rx(); send what
 * pw_tx() returns. Voltages are at the eFuses' IN, in mV; currents in mA. */
#ifndef POWER_H
#define POWER_H
#include <stdint.h>

enum { PW_A, PW_B, PW_USB, PW_SOURCES, PW_BATTERIES = PW_USB };

enum {                                  /* every limit; times in ms */
    PW_DEBOUNCE = 20, PW_PRESS = 300, PW_HOLD_OFF = 6000, PW_RESTART = 1000,
    PW_CHECK = 100,                     /* inputs on, then this long before the sources are judged */
    PW_EN5_AFTER = 10,                  /* the clock, then 5 V */
    PW_VM_AFTER = 100,                  /* 5 V, then VM */
    PW_RAIL_UP = 200,                   /* both on this long before the rail signal is judged */
    PW_RAIL_BAD = 2,
    PW_KEY_AFTER = 3000, PW_KEY_PULSE = 200,
    PW_HOST_ON = 100, PW_HOST_GONE = 5000, PW_HOST_OFF_HALTING = 500,
    PW_HALT_MOST = 30000, PW_REFUSE_SHOWN = 3000,
    PW_LOW_WARN_FOR = 1000, PW_LOW_HALT_FOR = 5000, PW_DROP_FOR = 1000,
    PW_SOURCE_GONE = 5,
    PW_USB_OVER_FOR = 20, PW_USB_RETRY = 10000,
    PW_GAUGE_EVERY = 500, PW_STATUS_EVERY = 1000,
    PW_FAULT_SHOWN = 60000,             /* the red light of a latched fault */
    PW_LONG = 1 << 30,                  /* no time is kept as older than this */
    /* mV */
    PW_BATT_THERE = 5500,               /* less: no battery (an empty slot may show some volts); no eFuse is on */
    PW_BATT_DROP = 6500,                /* less, and the other can carry: switched off */
    PW_BATT_HALT = 6700,                /* less, the best one: halt. At least this: it can carry */
    PW_BATT_START = 7000,               /* to start on, or to take over from USB; less: warn */
    PW_BATT_CHANGED = 7800,             /* a switched-off one that reads this is another */
    PW_USB_ON = 8300, PW_USB_OFF = 7600, PW_USB_OVER = 10500,
    /* USB contract, mA: what HUSB238's ISET asks for, if it cannot be read; the eFuse's 3 A */
    PW_USB_MA = 2000, PW_USB_MA_MOST = 3000,
    /* what the host may draw on batteries, mW */
    PW_PMAX_ONE = 18000, PW_PMAX_TWO = 25000,
    PW_BATT_MOHM = 150,                 /* assumed, for the charge under load */
    PW_LINE = 256,                      /* every line of pw_tx() fits */
};

typedef enum { PW_OFF, PW_CHECKING, PW_ON, PW_HALTING, PW_REFUSED, PW_FAULT } pw_state;
typedef enum { PW_NONE, PW_BUTTON, PW_LOW, PW_RAIL, PW_SOURCE } pw_why;

typedef struct {
    uint32_t cap_mah;                   /* of one battery; 0: unknown, then no minutes are told */
} pw_cfg;

typedef struct {
    uint8_t button;                     /* 1: held down */
    uint8_t host_on;                    /* the host's 3.3 V */
    uint8_t rail_ok;                    /* PC14 high: both rail eFuses content; only with rail_pull */
    uint8_t array_ok;
    int32_t mv[PW_SOURCES], ma[PW_SOURCES];     /* at each input eFuse: IN, and its current */
    int32_t usb_ma;                     /* the contract at 9 V, from the HUSB238; 0: not read */
    int32_t array_dc;                   /* TMP102, 0.1 C */
} pw_in;

typedef struct {
    uint8_t off[PW_SOURCES];            /* pull the input eFuse's EN low */
    uint8_t clk;                        /* converter clock and its gates */
    uint8_t en5, en_vm;
    uint8_t rail_pull;                  /* pull-up on PC14 */
    uint8_t host_key, led_red, led_green;
    uint8_t tx_on;                      /* the host is powered: PA2 may drive */
    uint8_t latched;                    /* a fault's pw_why, else 0: keep over a reset, give to pw_init */
    uint8_t save;                       /* cfg changed: store it (one step) */
    uint8_t sleep;                      /* nothing to do until the button: stop the clocks */
} pw_out;

typedef struct {
    uint8_t there;                      /* debounced */
    uint8_t off;                        /* switched off as empty, until it is changed */
    uint32_t there_at;                  /* last time `there` agreed with the voltage */
    uint32_t low_at;                    /* since when it has been due to be switched off */
    int32_t sum_mv, sum_ma;             /* since the gauge's last round */
    int32_t mv, ma, pct;                /* the gauge's; pct -1: not yet */
    uint32_t mah, ma_ms;                /* drawn since it was put in: mAh and the remainder */
} pw_batt;

typedef struct {
    pw_cfg cfg;
    pw_state state;
    pw_why why;                         /* of a halt, refusal, fault or switching off */
    uint32_t now, since, off_at;        /* since: of the state */
    uint32_t run_at;                    /* when the converters' clock came on */
    /* button */
    uint8_t btn, btn_raw, armed, press_live, press_used;   /* used: it started the unit */
    uint32_t btn_raw_at, btn_at;        /* btn_at: when the press began */
    /* host */
    uint8_t host, host_seen, key_done;
    uint32_t host_at, host_down_at, key_at;
    /* sources */
    pw_batt batt[PW_BATTERIES];
    uint8_t usb;                        /* 9 V at VBUS */
    uint8_t usb_tripped;                /* over its contract: switched off for a while */
    uint8_t usb_held;                   /* the battery could not: not to be tripped for a while */
    uint32_t trip_at, held_at, over;    /* over: ms above the contract */
    int32_t usb_ma;                     /* the contract in use */
    uint8_t rail_bad, rail_src, source_bad, warn_low;
    uint32_t low_warn_since, low_halt_since;    /* 0: not low */
    /* gauge */
    uint32_t gauge_at, n;
    int32_t ma[PW_SOURCES];             /* as measured, for `src` */
    /* serial */
    char rx[24];
    uint8_t rx_n, rx_bad, save_due;
    uint8_t reply_due;                  /* length of `reply`, 0: none */
    char reply[32];
    uint32_t status_at;
    pw_state told_state;
    int32_t array_dc;
    uint8_t array_ok;
} pw;

void pw_init(pw *p, const pw_cfg *cfg, int latched);
void pw_step(pw *p, const pw_in *in, pw_out *out, uint32_t now_ms);
void pw_rx(pw *p, char c);
/* A line to send, if one is due: writes it with CR LF and returns its length, else 0. */
int pw_tx(pw *p, char *buf, int size);
uint8_t pw_checksum(const char *s, int n);

#endif
