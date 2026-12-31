/* SPDX-License-Identifier: MIT */
/* The layer under power.c for the STM32G031G8U6: pins, ADC, UART, I2C, watchdog, flash, Stop.
 * NEVER RUN. Register addresses and bits are from RM0444 rev 6 ("p" below is its page, "s" its
 * section) and pins from DS12992 rev 4 and the carrier's schematic (hardware/carrier). Clock: the PLL
 * at 64 MHz from HSI16, so that TIM2 / 70 is the converters' 914 kHz. */
#include "power.h"

#define REG(a) (*(volatile uint32_t *)(a))

/* RCC, s5.4, p62, p192-199 */
#define RCC_CR REG(0x40021000u)         /* 24 PLLON, 25 PLLRDY */
#define RCC_CFGR REG(0x40021008u)       /* 2:0 SW, 5:3 SWS; 010 = PLL R */
#define RCC_PLLCFGR REG(0x4002100Cu)    /* 1:0 PLLSRC, 6:4 PLLM, 14:8 PLLN, 28 PLLREN, 31:29 PLLR */
#define RCC_CCIPR REG(0x40021054u)      /* 13:12 I2C1SEL, 10 = HSI16 */
#define RCC_IOPENR REG(0x40021034u)
#define RCC_APBENR1 REG(0x4002103Cu)    /* 0 TIM2, 17 USART2, 21 I2C1, 28 PWR */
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
/* TIM2, s18.4 */
#define TIM_CR1 REG(0x40000000u)        /* 0 CEN */
#define TIM_EGR REG(0x40000014u)        /* 0 UG */
#define TIM_CCMR1 REG(0x40000018u)      /* 11 OC2PE, 14:12 OC2M, 110 = PWM 1 */
#define TIM_CCER REG(0x40000020u)       /* 4 CC2E */
#define TIM_ARR REG(0x4000002Cu)
#define TIM_CCR2 REG(0x40000038u)
/* ADC, p345-348 (calibration, on and off), p379-396 */
#define ADC_ISR REG(0x40012400u)        /* 0 ADRDY, 2 EOC, 13 CCRDY */
#define ADC_CR REG(0x40012408u)         /* 0 ADEN, 1 ADDIS, 2 ADSTART, 28 ADVREGEN, 31 ADCAL */
#define ADC_CALFACT REG(0x400124B4u)    /* 6:0 */
#define ADC_CFGR2 REG(0x40012410u)      /* 31:30 CKMODE, 10 = PCLK/4 */
#define ADC_SMPR REG(0x40012414u)       /* 7 = 160.5 cycles */
#define ADC_CHSELR REG(0x40012428u)
#define ADC_DR REG(0x40012440u)
#define ADC_CCR REG(0x40012708u)        /* 22 VREFEN */
/* VREFINT (channel 13) as read at the factory with VDDA 3.0 V, DS12992 table 6 */
#define VREFINT_CAL (*(const volatile uint16_t *)0x1FFF75AAu)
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
#define FLASH_ACR REG(0x40022000u)      /* 2:0 LATENCY: 2 wait states at 64 MHz */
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

/* pins (docs/boards/power.md 5) */
#define BUTTON 0        /* PA0 */
#define HOST_ON 7       /* PA7 */
#define OFF_B 8         /* PA8, open drain: low = input eFuse off */
#define LED_RED 11      /* PA11 */
#define LED_GREEN 12    /* PA12 */
#define OFF_USB 15      /* PA15, open drain */
#define CLK 3           /* PB3, TIM2_CH2, AF2 */
#define HOST_KEY 4      /* PB4 */
#define EN_VM 5         /* PB5 */
#define EN5 8           /* PB8 */
#define OFF_A 6         /* PC6, open drain */
#define RAIL 14         /* PC14 */
#define CLK_OEN 15      /* PC15: low = the clock's gates are on; 100k up */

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

/* Nothing to make safe first: with every pin high-impedance, as reset leaves them, the converters and
 * the clock's gates are off (their resistors) and the inputs are on. */
void Reset_Handler(void) {
    RCC_IOPENR = 7;                             /* GPIO A, B, C */
    (void)RCC_IOPENR;
    for (uint32_t *s = &_sidata, *d = &_sdata; d < &_edata;) *d++ = *s++;
    for (uint32_t *d = &_sbss; d < &_ebss;) *d++ = 0;
    main();
    Fault_Handler();
}

static void Fault_Handler(void) {
    BSRR(GPIOB) = 1u << (EN_VM + 16) | 1u << (EN5 + 16);       /* EN low first; the reset stops the clock */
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
    ADC_CFGR2 = 2u << 30;                       /* 16 MHz */
    ADC_CCR = 1u << 22;                         /* VREFINT */
    ADC_CR = 1u << 28;
    for (volatile int i = 0; i < 800; i++) {}   /* regulator: 20 us */
    ADC_CR |= 1u << 31;
    while (ADC_CR & (1u << 31)) {}
    const uint32_t factor = ADC_DR & 0x7F;      /* p346: it is to be written back one higher */
    for (volatile int i = 0; i < 80; i++) {}
    ADC_SMPR = 7;                               /* 10 us a sample; VREFINT wants 4 */
    ADC_ISR = 1;
    ADC_CR |= 1;
    while (!(ADC_ISR & 1)) {}
    ADC_CALFACT = factor < 0x7F ? factor + 1 : 0x7F;
}
static void adc_off(void) {                     /* left on, it draws current in Stop */
    ADC_CR |= 1u << 1;
    while (ADC_CR & 1) {}
    ADC_CR = 0;                                 /* and its regulator */
    ADC_CCR = 0;                                /* and the reference's buffer */
}

static uint32_t adc_raw(int channel) {
    ADC_ISR = 1u << 13;
    ADC_CHSELR = 1u << channel;
    while (!(ADC_ISR & (1u << 13))) {}
    ADC_CR |= 1u << 2;
    while (!(ADC_ISR & (1u << 2))) {}
    return ADC_DR;
}

/* IN of each eFuse through 1M / 330k, and its current: ILM gives 182 uA/A into 665 or 1100 ohm. */
static void measure(pw_in *in) {
    static const uint8_t volts[PW_SOURCES] = {4, 5, 6}, amps[PW_SOURCES] = {1, 8, 9};   /* PA4-6; PA1, PB0, PB1 */
    static const uint16_t ilm_ohm[PW_SOURCES] = {665, 665, 1100};
    const uint32_t vdda = 3000u * VREFINT_CAL / adc_raw(13);    /* mV */
    for (int k = 0; k < PW_SOURCES; k++) {
        in->mv[k] = (int32_t)(adc_raw(volts[k]) * (vdda * 133u / 33u) / 4095u);
        in->ma[k] = (int32_t)(adc_raw(amps[k]) * (vdda * 1000000u / (182u * ilm_ohm[k])) / 4095u);
    }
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
/* n of 1 or 2 bytes, the first one highest */
static int i2c_read(uint32_t addr, uint8_t reg, int n, uint16_t *value) {
    if (I2C_ISR & (1u << 15)) return i2c_abort();
    I2C_CR2 = addr << 1 | 1u << 16 | 1u << 13;
    if (!i2c_wait(1u << 1)) return i2c_abort();
    I2C_TXDR = reg;
    if (!i2c_wait(1u << 6)) return i2c_abort();
    I2C_CR2 = addr << 1 | 1u << 10 | (uint32_t)n << 16 | 1u << 25 | 1u << 13;
    uint32_t got = 0;
    for (int i = 0; i < n; i++) {
        if (!i2c_wait(1u << 2)) return i2c_abort();
        got = got << 8 | I2C_RXDR;
    }
    if (!i2c_wait(1u << 5)) return i2c_abort();
    I2C_ICR = 1u << 5;
    *value = (uint16_t)got;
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

/* The contract at 9 V in mA, else 0. HUSB238 (0x08) register 0, PD_STATUS0: voltage in 7:4 (2 = 9 V),
 * current in 3:0. The map is not in the datasheet we have (Rev 2.5): taken from Adafruit's driver. */
static int32_t usb_contract(void) {
    static const uint16_t ma[16] = {500,  700,  1000, 1250, 1500, 1750, 2000, 2250,
                                    2500, 2750, 3000, 3250, 3500, 4000, 4500, 5000};
    uint16_t v;
    return i2c_read(0x08, 0x00, 1, &v) && v >> 4 == 2 ? ma[v & 15] : 0;
}

/* The TMP102 (SD) is on the always-on rail. A reset does not reach it, so it is also woken at boot;
 * one that does not answer is left as it is. */
static void sensor(int on) { i2c_write(0x48, 0x01, on ? 0x60A0 : 0x61A0); }

/* ---- the settings, appended to the last flash page; the newest good record counts ---- */
#define PAGE 31u
#define PAGE_AT (0x08000000u + PAGE * 2048u)    /* kept free by the linker script */
#define SLOTS 256
typedef struct { uint32_t cap, sum; } record;
static uint32_t sum_of(uint32_t cap) { return 0x5AFEC0DEu + 3 * cap; }

static void load(pw_cfg *cfg) {
    const record *r = (const record *)PAGE_AT;
    cfg->cap_mah = 0;
    for (int i = 0; i < SLOTS; i++) {
        bad_read = 0;
        const record got = {r[i].cap, r[i].sum};
        __asm volatile("dsb");                  /* the NMI, if any, has been taken */
        if (!bad_read && got.sum == sum_of(got.cap)) cfg->cap_mah = got.cap;
    }
}

static void flash_wait(void) { while (FLASH_SR & (5u << 16)) {} }

static void save(const pw_cfg *cfg) {
    const volatile uint32_t *word = (const volatile uint32_t *)PAGE_AT;
    int slot = 0;
    for (; slot < SLOTS; slot++) {
        bad_read = 0;
        const uint32_t all = word[2 * slot] & word[2 * slot + 1];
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
    volatile uint32_t *to = (volatile uint32_t *)(PAGE_AT + 8u * (uint32_t)slot);
    FLASH_CR = 1;
    to[0] = cfg->cap_mah;                       /* a double word */
    to[1] = sum_of(cfg->cap_mah);
    flash_wait();
    FLASH_CR = 1u << 31;
}

/* a latched fault outlives a reset, not a loss of power */
__attribute__((section(".noinit"))) static volatile uint32_t latch_word;
#define LATCHED 0x4C415400u             /* | the fault's pw_why */

static void pull(uint32_t g, int pin, uint32_t p) {    /* 0 none, 1 up, 2 down */
    PUPDR(g) = (PUPDR(g) & ~(3u << 2 * pin)) | p << 2 * pin;
}
static void output(uint32_t g, int pin, int on) { set(g, pin, on), mode(g, pin, 1); }

/* ADC pins (PA1, PA4-6, PB0, PB1) are analog, as reset leaves them. */
static void pins_init(void) {
    output(GPIOB, EN_VM, 0);
    output(GPIOB, EN5, 0);
    output(GPIOB, HOST_KEY, 0);
    output(GPIOC, CLK_OEN, 1);
    output(GPIOB, CLK, 0);
    AFRL(GPIOB) |= 2u << 4 * CLK;               /* for when the clock runs */
    output(GPIOA, LED_RED, 0);
    output(GPIOA, LED_GREEN, 0);
    OTYPER(GPIOC) |= 1u << OFF_A;               /* open drain, released: the first step decides */
    output(GPIOC, OFF_A, 1);
    OTYPER(GPIOA) |= 1u << OFF_B | 1u << OFF_USB;
    output(GPIOA, OFF_B, 1);
    output(GPIOA, OFF_USB, 1);
    pull(GPIOA, BUTTON, 1);
    mode(GPIOA, BUTTON, 0);
    pull(GPIOA, 3, 2);
    mode(GPIOA, HOST_ON, 0);
    mode(GPIOC, RAIL, 0);
    AFRL(GPIOA) |= 1u << 8 | 1u << 12;          /* PA2, PA3: AF1, USART2. PA2 stays analog until HOST_ON */
    mode(GPIOA, 3, 2);
    OTYPER(GPIOB) |= 3u << 6;                   /* PB6, PB7: AF6, I2C1; pull-ups on the board */
    AFRL(GPIOB) |= 6u << 24 | 6u << 28;
    mode(GPIOB, 6, 2);
    mode(GPIOB, 7, 2);
}

static void clocks_on(void) {                   /* at boot and after Stop, which leaves HSI16 */
    FLASH_ACR = (FLASH_ACR & ~7u) | 2u;
    while ((FLASH_ACR & 7u) != 2u) {}
    RCC_PLLCFGR = 2u | 8u << 8 | 1u << 28 | 1u << 29;   /* 16 MHz x 8 / 2 */
    RCC_CR |= 1u << 24;
    while (!(RCC_CR & (1u << 25))) {}
    RCC_CFGR = (RCC_CFGR & ~7u) | 2u;
    while ((RCC_CFGR >> 3 & 7u) != 2u) {}
}

/* 64 MHz / 70 = 914 kHz, 50 %. The timer first, then the gates; off in the other order. */
static void converter_clock(int on) {
    if (on) {
        if (TIM_CR1 & 1) return;
        TIM_ARR = 70 - 1;
        TIM_CCR2 = 35;
        TIM_CCMR1 = 6u << 12 | 1u << 11;
        TIM_CCER = 1u << 4;
        TIM_EGR = 1;
        TIM_CR1 = 1;
        mode(GPIOB, CLK, 2);
        set(GPIOC, CLK_OEN, 0);
    } else {
        set(GPIOC, CLK_OEN, 1);
        mode(GPIOB, CLK, 1);                    /* low */
        TIM_CR1 = 0;
    }
}

static void peripherals_on(void) {
    adc_on();
    I2C_CR1 = 1;
    USART_CR1 = 1u << 0 | 1u << 2 | 1u << 3 | 1u << 5;
    sensor(1);
}

/* Stop 1 with everything that draws current off; outputs hold their levels. */
static void sleep_until_button(void) {
    sensor(0);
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
    clocks_on();
    SYST_CSR = 7;
    __asm volatile("cpsie i");
    peripherals_on();
}

int main(void) {
    static pw p;
    static char line[PW_LINE];
    static pw_cfg cfg;

    RCC_APBENR1 = 1u << 0 | 1u << 17 | 1u << 21 | 1u << 28;
    RCC_APBENR2 = 1u << 20;
    (void)RCC_APBENR2;
    pins_init();
    IWDG_KR = 0xCCCC;                           /* first: what follows may hang; 1 s */
    IWDG_KR = 0x5555;
    IWDG_PR = 3;                                /* /32 */
    IWDG_RLR = 1000;
    clocks_on();
    RCC_CCIPR = 2u << 12;                       /* I2C1 stays on HSI16 */
    USART_BRR = 556;                            /* 64 MHz / 115200 */
    I2C_TIMINGR = 0x30420F13;                   /* 100 kHz from 16 MHz */
    peripherals_on();
    EXTI_FTSR1 |= 1;
    EXTI_IMR1 |= 1;
    NVIC_ISER = 1u << 5 | 1u << 28;
    SYST_RVR = 64000 - 1;
    SYST_CVR = 0;
    SYST_CSR = 7;

    load(&cfg);
    pw_init(&p, &cfg, (latch_word & ~0xFFu) == LATCHED ? (int)(latch_word & 0xFF) : 0);

    uint32_t done = 0, usb_at = 0, tmp_at = 500;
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
        measure(&in);
        /* the HUSB238 is powered by VBUS alone */
        if (in.mv[PW_USB] < PW_USB_ON) in.usb_ma = 0, usb_at = now;
        else if ((int32_t)(now - usb_at) >= 0) usb_at = now + 100, in.usb_ma = usb_contract();
        if ((int32_t)(now - tmp_at) >= 0) {
            tmp_at = now + 1000;
            uint16_t v;
            in.array_ok = (uint8_t)i2c_read(0x48, 0x00, 2, &v);     /* TMP102, 0.0625 C/bit */
            if (in.array_ok) in.array_dc = ((int16_t)v >> 4) * 10 / 16;
        }

        pw_out out;
        pw_step(&p, &in, &out, now);

        if (!out.en_vm) set(GPIOB, EN_VM, 0);   /* EN low first, then the clock */
        if (!out.en5) set(GPIOB, EN5, 0);
        converter_clock(out.clk);
        set(GPIOB, EN5, out.en5);
        set(GPIOB, EN_VM, out.en_vm);
        set(GPIOC, OFF_A, !out.off[PW_A]);
        set(GPIOA, OFF_B, !out.off[PW_B]);
        set(GPIOA, OFF_USB, !out.off[PW_USB]);
        pull(GPIOC, RAIL, out.rail_pull);
        set(GPIOB, HOST_KEY, out.host_key);
        set(GPIOA, LED_RED, out.led_red);
        set(GPIOA, LED_GREEN, out.led_green);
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
