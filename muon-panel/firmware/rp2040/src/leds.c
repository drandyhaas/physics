#include "leds.h"

#include <string.h>

#include "board.h"
#include "chanmap.h"
#include "pico/stdlib.h"

#define NPAT 16

typedef struct {
    bool used;
    uint32_t x, y;
    uint32_t start_ms, until_ms;   // until_ms 0 = no expiry
    uint32_t blink_ms;
} pattern_t;

static pattern_t pats[NPAT];
static char mode = 'a';
static uint64_t shown = ~0ull;

// Each line moves through 1k/1uF (~1 ms), so the shift itself can be slow and plain.
static void shift_out(uint64_t levels) {
    for (int p = 47; p >= 0; p--) {           // the first bit shifted ends at U35 QH (output 47)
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
    const uint pins[] = {PIN_LED_DATA, PIN_LED_CLK, PIN_LED_LATCH, PIN_STAT_R, PIN_STAT_G, PIN_STAT_B};
    for (unsigned k = 0; k < sizeof pins / sizeof pins[0]; k++) {
        gpio_init(pins[k]);
        gpio_put(pins[k], k >= 3);             // status LED cathodes high = off
        gpio_set_dir(pins[k], GPIO_OUT);
    }
    memset(pats, 0, sizeof pats);
    shown = ~0ull;
    leds_tick(0);
}

static void add(uint32_t x, uint32_t y, uint32_t hold, uint32_t blink, uint32_t now) {
    int slot = -1;
    uint32_t oldest = 0;
    for (int k = 0; k < NPAT; k++) {
        if (!pats[k].used) { slot = k; break; }
        uint32_t age = now - pats[k].start_ms;
        if (slot < 0 || age > oldest) { slot = k; oldest = age; }
    }
    pats[slot] = (pattern_t){true, x, y, now, hold ? now + hold : 0, blink};
    if (hold && pats[slot].until_ms == 0) pats[slot].until_ms = 1;   // avoid the "no expiry" value
}

void leds_set_mode(char m) {
    if (m != 'a' && m != 'c' && m != 'p' && m != 'o') return;
    mode = m;
    memset(pats, 0, sizeof pats);
}

char leds_mode(void) { return mode; }

void leds_hit(uint32_t x, uint32_t y, uint32_t now) {
    if (mode == 'a') add(x, y, LED_HOLD_MS, 0, now);
}

bool leds_pattern(uint32_t x, uint32_t y, uint32_t hold, uint32_t blink, uint32_t now) {
    if (mode != 'c' && mode != 'p') return false;
    if (!x && !y && !hold) {
        memset(pats, 0, sizeof pats);
        return true;
    }
    add(x, y, hold, blink, now);
    return true;
}

void leds_tick(uint32_t now) {
    uint32_t x = 0, y = 0;
    for (int k = 0; k < NPAT; k++) {
        pattern_t *p = &pats[k];
        if (!p->used) continue;
        if (p->until_ms && (int32_t)(now - p->until_ms) >= 0) { p->used = false; continue; }
        if (p->blink_ms && ((now - p->start_ms) / p->blink_ms) % 2) continue;
        x |= p->x;
        y |= p->y;
    }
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
