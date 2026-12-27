/* SPDX-License-Identifier: MIT */
/* power.c in the circuit of test.c, in real time, its UART a pty: for `wcamd --mcu` without hardware.
 *   cc live.c power.c -lm -lutil -o live;  ./live DOWN
 * Prints the pty's name and presses the button. SIGUSR1: a short press. The host shuts down when the
 * file DOWN appears (wcamd --on-halt 'touch DOWN'). Ends when the rails go off: 0 if the host was
 * down by then, 1 if it still ran. */
#define _GNU_SOURCE
#define main tests_main
#include "test.c"
#undef main
#include <fcntl.h>
#include <pty.h>
#include <signal.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t pressed;
static void on_signal(int s) { (void)s; pressed = 1; }

int main(int argc, char **argv) {
    static world w0;
    world *w = &w0;
    int master, slave;
    char name[100], line[PW_LINE];
    struct termios raw;
    if (argc != 2 || openpty(&master, &slave, name, 0, 0)) return 2;
    tcgetattr(slave, &raw);
    cfmakeraw(&raw);
    tcsetattr(slave, TCSANOW, &raw);
    fcntl(master, F_SETFL, O_NONBLOCK);
    signal(SIGUSR1, on_signal);
    puts(name);
    fflush(stdout);

    new_world(w);
    w->live = 1;
    w->host_obeys = 0;                          /* to the file, not to the model's own reading */
    w->flash.cap_mah = 4000;
    reset_mcu(w, 0);
    struct timespec at;
    clock_gettime(CLOCK_MONOTONIC, &at);
    long press_until = 1700;
    int n = 0, i = 0, was_on = 0, up = 0;
    for (long t = 0;; t++) {
        if (pressed) pressed = 0, press_until = t + 500;
        w->button = t < press_until && t >= press_until - 500;
        if (w->host == 2 && t % 50 == 0 && access(argv[1], F_OK) == 0) w->host = 3, w->host_timer = 1500;
        if (was_on) up = w->host != 0;
        step(w);
        if (was_on && !w->out.en_vm) return up;
        was_on = w->out.en_vm;
        if (i == n) i = 0, n = pw_tx(&w->mcu, line, sizeof line);
        if (!w->out.tx_on) i = n = 0;
        else if (i < n && write(master, line + i, 1) == 1) i++;
        at.tv_nsec += 1000000;
        if (at.tv_nsec >= 1000000000) at.tv_nsec -= 1000000000, at.tv_sec++;
        clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &at, 0);
    }
}
