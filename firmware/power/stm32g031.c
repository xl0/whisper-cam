/* SPDX-License-Identifier: MIT */
/* The layer under power.c for the STM32G031G8U6: pins, ADC, UART, I2C, watchdog, flash, Stop.
 * NEVER RUN. Register addresses and bits are from RM0444 rev 6 ("p" below is its page) and pins from
 * DS12992 rev 4. Clock: HSI16 as it comes out of reset. */
#include "power.h"

#define REG(a) (*(volatile uint32_t *)(a))

/* RCC, p62, p192-199 */
#define RCC_IOPENR REG(0x40021034u)
#define RCC_APBENR1 REG(0x4002103Cu)    /* 17 USART2, 21 I2C1, 28 PWR */
#define RCC_APBENR2 REG(0x40021040u)    /* 20 ADC */
/* GPIO, p63, p228-245 */
#define GPIOA 0x50000000u
#define GPIOB 0x50000400u
#define GPIOC 0x50000800u
#define MODER(g) REG((g) + 0x00)
#define OTYPER(g) REG((g) + 0x04)
#define PUPDR(g) REG((g) + 0x0C)
#define IDR(g) REG((g) + 0x10)
#define BSRR(g) REG((g) + 0x18)
#define AFRL(g) REG((g) + 0x20)
/* ADC, p345-348 (calibration, on and off), p379-396 */
#define ADC_ISR REG(0x40012400u)        /* 0 ADRDY, 2 EOC, 13 CCRDY */
#define ADC_CR REG(0x40012408u)         /* 0 ADEN, 1 ADDIS, 2 ADSTART, 28 ADVREGEN, 31 ADCAL */
#define ADC_CALFACT REG(0x400124B4u)    /* 6:0 */
#define ADC_CFGR2 REG(0x40012410u)      /* 31:30 CKMODE, 01 = PCLK/2 */
#define ADC_SMPR REG(0x40012414u)       /* 7 = 160.5 cycles */
#define ADC_CHSELR REG(0x40012428u)
#define ADC_DR REG(0x40012440u)
/* USART2, p1036-1067 */
#define USART_CR1 REG(0x40004400u)      /* 0 UE, 2 RE, 3 TE, 5 RXNEIE */
#define USART_BRR REG(0x4000440Cu)
#define USART_ISR REG(0x4000441Cu)      /* 5 RXNE, 6 TC, 7 TXE */
#define USART_ICR REG(0x40004420u)      /* 1 FE, 2 NE, 3 ORE */
#define USART_RDR REG(0x40004424u)
#define USART_TDR REG(0x40004428u)
/* I2C1, p950 (timing), p968-983 */
#define I2C_CR1 REG(0x40005400u)
#define I2C_CR2 REG(0x40005404u)        /* 10 RD_WRN, 13 START, 23:16 NBYTES, 25 AUTOEND */
#define I2C_TIMINGR REG(0x40005410u)
#define I2C_ISR REG(0x40005418u)        /* 1 TXIS, 2 RXNE, 4 NACKF, 5 STOPF, 6 TC, 15 BUSY */
#define I2C_ICR REG(0x4000541Cu)
#define I2C_RXDR REG(0x40005424u)
#define I2C_TXDR REG(0x40005428u)
/* IWDG, p851-855; LSI is about 32 kHz */
#define IWDG_KR REG(0x40003000u)
#define IWDG_PR REG(0x40003004u)
#define IWDG_RLR REG(0x40003008u)
/* FLASH, p77-103; 2 KB pages */
#define FLASH_KEYR REG(0x40022008u)
#define FLASH_SR REG(0x40022010u)       /* 16 BSY1, 18 CFGBSY */
#define FLASH_CR REG(0x40022014u)       /* 0 PG, 1 PER, 9:3 PNB, 16 STRT, 31 LOCK */
#define FLASH_ECCR REG(0x40022018u)     /* 31 ECCD, two bit errors: raises NMI, write 1 to clear (p77, p100) */
#define FLASH_OPTR REG(0x40022020u)     /* 17 IWDG_STOP: 0 = the watchdog holds still in Stop */
/* PWR, p132 (Stop 1), p137 */
#define PWR_CR1 REG(0x40007000u)        /* 2:0 LPMS, 001 = Stop 1 */
/* EXTI, p323-330 */
#define EXTI_FTSR1 REG(0x40021804u)
#define EXTI_RPR1 REG(0x4002180Cu)
#define EXTI_FPR1 REG(0x40021810u)
#define EXTI_IMR1 REG(0x40021880u)
/* Cortex-M0+ core (ARMv6-M ARM B3): SysTick, NVIC, SCB */
#define SYST_CSR REG(0xE000E010u)
#define SYST_RVR REG(0xE000E014u)
#define SYST_CVR REG(0xE000E018u)
#define NVIC_ISER REG(0xE000E100u)      /* 5 EXTI0_1, 28 USART2: RM0444 p313-314 */
#define NVIC_ICPR REG(0xE000E280u)
#define SCB_ICSR REG(0xE000ED04u)       /* 25 PENDSTCLR */
#define SCB_AIRCR REG(0xE000ED0Cu)
#define SCB_SCR REG(0xE000ED10u)        /* 2 SLEEPDEEP */

/* pins */
#define SHDN 6          /* PC6, open drain */
#define RAIL 14         /* PC14 */
#define BUTTON 0        /* PA0 */
#define HOST_ON 7       /* PA7 */
#define CP2 8           /* PA8 */
#define USB_OFF 15      /* PA15 */
#define EN12 0          /* PB0 */
#define EN5 1           /* PB1 */
#define NTC_TEST 3      /* PB3 */
#define HOST_KEY 4      /* PB4 */
#define LED_RED 5       /* PB5 */
#define LED_GREEN 8     /* PB8 */

extern uint32_t _estack, _sidata, _sdata, _edata, _sbss, _ebss;
void Reset_Handler(void);
static void NMI_Handler(void);
static void Fault_Handler(void);
static void SysTick_Handler(void);
static void EXTI0_1_Handler(void);
static void USART2_Handler(void);
int main(void);

__attribute__((section(".vectors"), used)) static void (*const vectors[16 + 32])(void) = {
    (void (*)(void))&_estack, Reset_Handler, NMI_Handler, Fault_Handler /* HardFault */,
    [11] = Fault_Handler, [14] = Fault_Handler, [15] = SysTick_Handler,
    [16 + 5] = EXTI0_1_Handler, [16 + 28] = USART2_Handler,
};

static void mode(uint32_t g, int pin, uint32_t m) {     /* 0 in, 1 out, 2 alternate, 3 analog */
    MODER(g) = (MODER(g) & ~(3u << 2 * pin)) | m << 2 * pin;
}
static void set(uint32_t g, int pin, int on) { BSRR(g) = 1u << (on ? pin : pin + 16); }
static int get(uint32_t g, int pin) { return IDR(g) >> pin & 1; }

/* Before anything else: a floating SHDN pin means the pack's eFuse is on. */
void Reset_Handler(void) {
    RCC_IOPENR = 7;                             /* GPIO A, B, C */
    (void)RCC_IOPENR;
    BSRR(GPIOC) = 1u << (SHDN + 16);            /* level first, */
    OTYPER(GPIOC) |= 1u << SHDN;                /* then open drain, */
    mode(GPIOC, SHDN, 1);                       /* then drive: low */
    for (uint32_t *s = &_sidata, *d = &_sdata; d < &_edata;) *d++ = *s++;
    for (uint32_t *d = &_sbss; d < &_ebss;) *d++ = 0;
    main();
    Fault_Handler();
}

static void Fault_Handler(void) {
    BSRR(GPIOC) = 1u << (SHDN + 16);
    __asm volatile("dsb");
    SCB_AIRCR = 0x05FA0004;                     /* system reset */
    for (;;) {}
}

/* A write cut off by a loss of power can leave a double word that no longer reads: the NMI it raises
 * must not end in a reset, which would read it again, for ever. The record is then dropped. */
static volatile uint32_t bad_read;
static void NMI_Handler(void) {
    if (!(FLASH_ECCR & (1u << 31))) Fault_Handler();
    FLASH_ECCR = 1u << 31;
    bad_read = 1;
}

static volatile uint32_t ms;
static void SysTick_Handler(void) { ms++; }
static void EXTI0_1_Handler(void) { EXTI_FPR1 = 1; }

static volatile char ring[64];
static volatile uint32_t ring_in, ring_out;
static void USART2_Handler(void) {
    while (USART_ISR & (1u << 5)) {
        const char c = (char)USART_RDR;
        if (ring_in - ring_out < sizeof ring) ring[ring_in++ % sizeof ring] = c;
    }
    USART_ICR = 0xE;                            /* framing, noise, overrun: the checksum deals with them */
}

/* ---- ADC: a hang here ends in a watchdog reset ---- */
static void adc_on(void) {
    ADC_CFGR2 = 1u << 30;
    ADC_CR = 1u << 28;
    for (volatile int i = 0; i < 200; i++) {}   /* regulator: 20 us */
    ADC_CR |= 1u << 31;
    while (ADC_CR & (1u << 31)) {}
    const uint32_t factor = ADC_DR & 0x7F;      /* p346: it is to be written back one higher */
    for (volatile int i = 0; i < 20; i++) {}
    ADC_SMPR = 7;
    ADC_ISR = 1;
    ADC_CR |= 1;
    while (!(ADC_ISR & 1)) {}
    ADC_CALFACT = factor < 0x7F ? factor + 1 : 0x7F;
}
static void adc_off(void) {                     /* left on, it draws current in Stop */
    ADC_CR |= 1u << 1;
    while (ADC_CR & 1) {}
    ADC_CR = 0;                                 /* and its regulator */
}

/* mV at the node ahead of a divider whose full scale (3.3 V at the pin) is fs mV */
static int32_t adc_mv(int channel, uint32_t fs) {
    ADC_ISR = 1u << 13;
    ADC_CHSELR = 1u << channel;
    while (!(ADC_ISR & (1u << 13))) {}
    ADC_CR |= 1u << 2;
    while (!(ADC_ISR & (1u << 2))) {}
    return (int32_t)(ADC_DR * fs / 4095u);
}

/* ---- I2C: never waits for ever, a stuck bus must not take the host's power with it ---- */
static int i2c_wait(uint32_t flag) {
    for (int i = 0; i < 4000; i++) {
        const uint32_t s = I2C_ISR;
        if (s & (1u << 4)) return 0;            /* NACK */
        if (s & flag) return 1;
    }
    return 0;
}
static int i2c_abort(void) {
    I2C_CR1 = 0;
    (void)I2C_CR1;
    I2C_CR1 = 1;
    return 0;
}
static int i2c_read(uint32_t addr, uint8_t reg, uint16_t *value) {
    if (I2C_ISR & (1u << 15)) return i2c_abort();
    I2C_CR2 = addr << 1 | 1u << 16 | 1u << 13;
    if (!i2c_wait(1u << 1)) return i2c_abort();
    I2C_TXDR = reg;
    if (!i2c_wait(1u << 6)) return i2c_abort();
    I2C_CR2 = addr << 1 | 1u << 10 | 2u << 16 | 1u << 25 | 1u << 13;
    if (!i2c_wait(1u << 2)) return i2c_abort();
    const uint32_t high = I2C_RXDR;
    if (!i2c_wait(1u << 2)) return i2c_abort();
    *value = (uint16_t)(high << 8 | I2C_RXDR);
    if (!i2c_wait(1u << 5)) return i2c_abort();
    I2C_ICR = 1u << 5;
    return 1;
}

static int i2c_write(uint32_t addr, uint8_t reg, uint16_t value) {
    if (I2C_ISR & (1u << 15)) return i2c_abort();
    I2C_CR2 = addr << 1 | 3u << 16 | 1u << 25 | 1u << 13;
    const uint8_t bytes[3] = {reg, (uint8_t)(value >> 8), (uint8_t)value};
    for (int i = 0; i < 3; i++) {
        if (!i2c_wait(1u << 1)) return i2c_abort();
        I2C_TXDR = bytes[i];
    }
    if (!i2c_wait(1u << 5)) return i2c_abort();
    I2C_ICR = 1u << 5;
    return 1;
}

/* INA226 (mode bits 000: power-down) and TMP102 (SD) are on the always-on rail. A reset does not
 * reach them, so they are also woken at boot; one that does not answer is left as it is. */
static void sensors(int on) {
    i2c_write(0x40, 0x00, on ? 0x4127 : 0x4120);
    i2c_write(0x48, 0x01, on ? 0x60A0 : 0x61A0);
}

/* ---- the settings, appended to the last flash page; the newest good record counts ---- */
#define PAGE 31u
#define PAGE_AT (0x08000000u + PAGE * 2048u)    /* kept free by the linker script */
#define SLOTS 128
typedef struct { uint32_t cal, cap, ntc_off, sum; } record;
static uint32_t sum_of(const record *r) { return 0x5AFEC0DEu + r->cal + 3 * r->cap + 7 * r->ntc_off; }

static void load(pw_cfg *cfg) {
    const record *r = (const record *)PAGE_AT;
    cfg->cal_q16 = 65536;
    cfg->cap_mah = cfg->ntc_off = 0;
    for (int i = 0; i < SLOTS; i++) {
        bad_read = 0;
        const record got = {r[i].cal, r[i].cap, r[i].ntc_off, r[i].sum};
        __asm volatile("dsb");                  /* the NMI, if any, has been taken */
        if (!bad_read && got.sum == sum_of(&got)) cfg->cal_q16 = got.cal, cfg->cap_mah = got.cap, cfg->ntc_off = got.ntc_off;
    }
}

static void flash_wait(void) { while (FLASH_SR & (5u << 16)) {} }

static void save(const pw_cfg *cfg) {
    const volatile uint32_t *word = (const volatile uint32_t *)PAGE_AT;
    int slot = 0;
    for (; slot < SLOTS; slot++) {
        bad_read = 0;
        const uint32_t all = word[4 * slot] & word[4 * slot + 1] & word[4 * slot + 2] & word[4 * slot + 3];
        __asm volatile("dsb");
        if (!bad_read && all == ~0u) break;     /* unreadable counts as used */
    }
    flash_wait();
    FLASH_KEYR = 0x45670123u;
    FLASH_KEYR = 0xCDEF89ABu;
    FLASH_SR = 0xC3FBu;                         /* clear old errors */
    if (slot == SLOTS) {
        FLASH_CR = 1u << 1 | PAGE << 3;
        FLASH_CR |= 1u << 16;
        flash_wait();
        slot = 0;
    }
    record r = {cfg->cal_q16, cfg->cap_mah, cfg->ntc_off, 0};
    r.sum = sum_of(&r);
    volatile uint32_t *to = (volatile uint32_t *)(PAGE_AT + 16u * (uint32_t)slot);
    const uint32_t from[4] = {r.cal, r.cap, r.ntc_off, r.sum};
    FLASH_CR = 1;
    for (int i = 0; i < 4; i += 2) {            /* double words */
        to[i] = from[i];
        to[i + 1] = from[i + 1];
        flash_wait();
    }
    FLASH_CR = 1u << 31;
}

/* a latched fault outlives a reset, not a loss of power */
__attribute__((section(".noinit"))) static volatile uint32_t latch_word;
#define LATCHED 0x4C415400u             /* | the fault's pw_why */

static void pins_init(void) {
    static const uint8_t out_b[] = {EN12, EN5, NTC_TEST, HOST_KEY, LED_RED, LED_GREEN};
    for (unsigned i = 0; i < sizeof out_b; i++) set(GPIOB, out_b[i], 0), mode(GPIOB, out_b[i], 1);
    set(GPIOA, CP2, 0), mode(GPIOA, CP2, 1);
    set(GPIOA, USB_OFF, 0), mode(GPIOA, USB_OFF, 1);
    PUPDR(GPIOA) = (PUPDR(GPIOA) & ~(3u | 3u << 6)) | 1u | 2u << 6;     /* PA0 up, PA3 down */
    mode(GPIOA, BUTTON, 0);
    mode(GPIOA, HOST_ON, 0);
    mode(GPIOC, RAIL, 0);
    AFRL(GPIOA) |= 1u << 8 | 1u << 12;          /* PA2, PA3: AF1, USART2. PA2 stays analog until HOST_ON */
    mode(GPIOA, 3, 2);
    OTYPER(GPIOB) |= 3u << 6;                   /* PB6, PB7: AF6, I2C1; pull-ups on the board */
    AFRL(GPIOB) |= 6u << 24 | 6u << 28;
    mode(GPIOB, 6, 2);
    mode(GPIOB, 7, 2);
}

static void peripherals_on(void) {
    adc_on();
    I2C_CR1 = 1;
    USART_CR1 = 1u << 0 | 1u << 2 | 1u << 3 | 1u << 5;
    sensors(1);
}

/* Stop 1 with everything that draws current off; outputs hold their levels. */
static void sleep_until_button(void) {
    sensors(0);
    adc_off();
    I2C_CR1 = 0;
    while (!(USART_ISR & (1u << 6))) {}         /* the last byte is out */
    USART_CR1 = 0;
    __asm volatile("cpsid i");
    SYST_CSR = 0;
    SCB_ICSR = 1u << 25;
    EXTI_RPR1 = 0xFFFF;                         /* a pending bit would keep it out of Stop */
    EXTI_FPR1 = 0xFFFF;
    NVIC_ICPR = 1u << 5 | 1u << 28;
    if (get(GPIOA, BUTTON)) {                   /* still up: an edge from here on wakes the WFI */
        PWR_CR1 = (PWR_CR1 & ~7u) | 1u;
        SCB_SCR = 4;
        IWDG_KR = 0xAAAA;
        __asm volatile("dsb\n wfi");
        SCB_SCR = 0;
    }
    SYST_CSR = 7;
    __asm volatile("cpsie i");
    peripherals_on();
}

int main(void) {
    static pw p;
    static char line[160];
    static pw_cfg cfg;

    RCC_APBENR1 = 1u << 17 | 1u << 21 | 1u << 28;
    RCC_APBENR2 = 1u << 20;
    (void)RCC_APBENR2;
    pins_init();
    IWDG_KR = 0xCCCC;                           /* first: what follows may hang; 1 s */
    IWDG_KR = 0x5555;
    IWDG_PR = 3;                                /* /32 */
    IWDG_RLR = 1000;
    USART_BRR = 139;                            /* 16 MHz / 115200 */
    I2C_TIMINGR = 0x30420F13;                   /* 100 kHz from 16 MHz */
    peripherals_on();
    EXTI_FTSR1 |= 1;
    EXTI_IMR1 |= 1;
    NVIC_ISER = 1u << 5 | 1u << 28;
    SYST_RVR = 16000 - 1;
    SYST_CVR = 0;
    SYST_CSR = 7;

    load(&cfg);
    pw_init(&p, &cfg, (latch_word & ~0xFFu) == LATCHED ? (int)(latch_word & 0xFF) : 0);

    uint32_t done = 0, ina_at = 0, tmp_at = 500;
    int tx_n = 0, tx_i = 0;
    pw_in in = {0};
    for (;;) {
        __asm volatile("wfi");
        while (ring_out != ring_in) pw_rx(&p, ring[ring_out++ % sizeof ring]);
        const uint32_t now = ms;
        if (now == done) continue;
        done = now;
        IWDG_KR = 0xAAAA;

        in.button = !get(GPIOA, BUTTON);
        in.host_on = (uint8_t)get(GPIOA, HOST_ON);
        in.rail_ok = (uint8_t)get(GPIOC, RAIL);
        /* full scales: 3300 mV over the dividers of power.md 5 */
        in.th_mv = adc_mv(4, 22215);            /* PA4: 820/5520 */
        in.out_mv = adc_mv(5, 26109);           /* PA5: 68/538 */
        in.vbus_mv = adc_mv(6, 22137);          /* PA6: 82/552 */
        uint16_t v;
        if ((int32_t)(now - ina_at) >= 0) {
            ina_at = now + 10;
            in.ina_ok = (uint8_t)i2c_read(0x40, 0x01, &v);      /* shunt, 2.5 uV/bit on 10 mOhm */
            if (in.ina_ok) in.ma = (int16_t)v / 4;
        }
        if ((int32_t)(now - tmp_at) >= 0) {
            tmp_at = now + 1000;
            in.array_ok = (uint8_t)i2c_read(0x48, 0x00, &v);    /* TMP102, 0.0625 C/bit */
            if (in.array_ok) in.array_dc = ((int16_t)v >> 4) * 10 / 16;
        }

        pw_out out;
        pw_step(&p, &in, &out, now);

        if (out.shdn_low) set(GPIOC, SHDN, 0);  /* first, when switching off */
        set(GPIOB, EN12, out.en12);
        set(GPIOB, EN5, out.en5);
        set(GPIOA, CP2, out.cp2);
        set(GPIOA, USB_OFF, out.usb_off);
        set(GPIOB, NTC_TEST, out.ntc_test);
        set(GPIOB, HOST_KEY, out.host_key);
        set(GPIOB, LED_RED, out.led_red);
        set(GPIOB, LED_GREEN, out.led_green);
        if (!out.shdn_low) set(GPIOC, SHDN, 1);
        latch_word = out.latched ? LATCHED | out.latched : 0;
        if (out.save) save(&p.cfg);

        mode(GPIOA, 2, out.tx_on ? 2 : 3);      /* never drive an unpowered host */
        if (tx_i == tx_n) tx_i = 0, tx_n = pw_tx(&p, line, sizeof line);
        if (!out.tx_on) tx_i = tx_n = 0;        /* nobody to hear it */
        else if (tx_i < tx_n && (USART_ISR & (1u << 7))) USART_TDR = (uint8_t)line[tx_i++];

        if (out.sleep && tx_i == tx_n && !(FLASH_OPTR & (1u << 17))) sleep_until_button();
    }
}

/* ---- what the compiler expects of a C library ---- */
static uint32_t udivmod(uint32_t n, uint32_t d, uint32_t *rem) {
    uint32_t q = 0, r = 0;
    for (int i = 31; i >= 0; i--) {
        r = r << 1 | (n >> i & 1);
        if (r >= d) r -= d, q |= 1u << i;
    }
    *rem = r;
    return q;
}
uint32_t __aeabi_uidiv(uint32_t n, uint32_t d) { uint32_t r; return udivmod(n, d, &r); }
int32_t __aeabi_idiv(int32_t n, int32_t d) {
    uint32_t r;
    const uint32_t q = udivmod(n < 0 ? 0u - (uint32_t)n : (uint32_t)n, d < 0 ? 0u - (uint32_t)d : (uint32_t)d, &r);
    return (int32_t)((n < 0) != (d < 0) ? 0u - q : q);
}
uint64_t __aeabi_uidivmod(uint32_t n, uint32_t d) {             /* r0 quotient, r1 remainder */
    uint32_t r;
    const uint32_t q = udivmod(n, d, &r);
    return (uint64_t)r << 32 | q;
}
uint64_t __aeabi_idivmod(int32_t n, int32_t d) {
    const int32_t q = __aeabi_idiv(n, d);
    return (uint64_t)(uint32_t)(n - q * d) << 32 | (uint32_t)q;
}
void *memcpy(void *d, const void *s, unsigned n) {
    volatile char *to = d;
    for (const char *from = s; n; n--) *to++ = *from++;
    return d;
}
void *memset(void *d, int c, unsigned n) {
    for (volatile char *to = d; n; n--) *to++ = (char)c;
    return d;
}
void __aeabi_memcpy(void *d, const void *s, unsigned n) { memcpy(d, s, n); }
void __aeabi_memcpy4(void *d, const void *s, unsigned n) { memcpy(d, s, n); }
void __aeabi_memclr(void *d, unsigned n) { memset(d, 0, n); }
void __aeabi_memclr4(void *d, unsigned n) { memset(d, 0, n); }
