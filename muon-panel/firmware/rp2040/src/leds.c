#include "leds.h"

#include <string.h>

#include "board.h"
#include "chanmap.h"
#include "ledpat.h"
#include "pico/stdlib.h"

static ledpat_t pats;                  // ledpat.h: OR-ed in modes a and c, one at a time in mode p
static char mode = 'a';
static uint64_t shown = ~0ull;

// Each line moves through 1k/1uF (~1 ms), so the shift itself can be slow and plain.
static void shift_out(uint64_t levels) {
    for (int p = LED_BITS - 1; p >= 0; p--) { // the first bit shifted ends at the last QH (output LED_BITS-1)
        gpio_put(PIN_LED_DATA, (levels >> p) & 1);
        busy_wait_at_least_cycles(30);
        gpio_put(PIN_LED_CLK, 1);
        busy_wait_at_least_cycles(30);
        gpio_put(PIN_LED_CLK, 0);
    }
    gpio_put(PIN_LED_LATCH, 1);
    busy_wait_at_least_cycles(30);
    gpio_put(PIN_LED_LATCH, 0);
}

void leds_init(void) {
    const uint lines[] = {PIN_LED_DATA, PIN_LED_CLK, PIN_LED_LATCH};
    for (unsigned k = 0; k < sizeof lines / sizeof lines[0]; k++) {
        gpio_init(lines[k]);
        gpio_put(lines[k], 0);
        gpio_set_dir(lines[k], GPIO_OUT);
    }
    // The status LED's cathodes (board.h): green and blue sink ~3-7 mA through their 100R (~13 mA if
    // the pinout puts red on one), so their pads get the strongest drive.
    const uint stat_pins[] = {PIN_STAT_R, PIN_STAT_G, PIN_STAT_B};
    for (unsigned k = 0; k < sizeof stat_pins / sizeof stat_pins[0]; k++) {
        gpio_init(stat_pins[k]);
        gpio_put(stat_pins[k], 1);             // cathode high = off
        gpio_set_drive_strength(stat_pins[k], GPIO_DRIVE_STRENGTH_12MA);
        gpio_set_dir(stat_pins[k], GPIO_OUT);
    }
    ledpat_clear(&pats);
    shown = ~0ull;
    leds_tick(0);
}

void leds_set_mode(char m) {
    if (m != 'a' && m != 'c' && m != 'p' && m != 'o') return;
    mode = m;
    ledpat_clear(&pats);
}

char leds_mode(void) { return mode; }

void leds_hit(uint32_t x, uint32_t y, uint32_t now) {
    if (mode == 'a') ledpat_add(&pats, x, y, LED_HOLD_MS, 0, now);
}

bool leds_pattern(uint32_t x, uint32_t y, uint32_t hold, uint32_t blink, uint32_t now) {
    if (mode != 'c' && mode != 'p') return false;
    if (!x && !y && !hold) {
        ledpat_clear(&pats);
        return true;
    }
    ledpat_add(&pats, x, y, hold, blink, now);
    return true;
}

void leds_tick(uint32_t now) {
    uint32_t x, y;
    ledpat_lines(&pats, mode == 'p', now, &x, &y);
    if (mode == 'o') x = y = 0;
    uint64_t lv = led_levels(x, y);
    if (lv != shown) {
        shift_out(lv);
        shown = lv;
    }
}

// ----------------------------------------------------------------------------- status LED
static stat_colour_t stat = STAT_OFF;
static bool stat_blink;

bool status_parse(const char *s, stat_colour_t *c) {
    static const char *names[] = {"off", "green", "blue", "amber", "red"};
    for (int k = 0; k < 5; k++)
        if (!strcmp(s, names[k])) { *c = (stat_colour_t)k; return true; }
    return false;
}

void status_set(stat_colour_t c, bool blink) {
    stat = c;
    stat_blink = blink;
}

void status_tick(uint32_t now) {
    bool on = !stat_blink || (now / 500) % 2 == 0;
    bool r = on && (stat == STAT_RED || stat == STAT_AMBER);
    bool g = on && (stat == STAT_GREEN || stat == STAT_AMBER);
    bool b = on && stat == STAT_BLUE;
    gpio_put(PIN_STAT_R, !r);                  // active low
    gpio_put(PIN_STAT_G, !g);
    gpio_put(PIN_STAT_B, !b);
}
