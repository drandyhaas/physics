// The 22 x 21 LED grid (through six 74HC595s) and the RGB status LED.
#pragma once
#include <stdbool.h>
#include <stdint.h>

void leds_init(void);
void leds_set_mode(char mode);                 // 'a', 'c', 'p', 'o' (PROTOCOL.md, command M)
char leds_mode(void);
void leds_hit(uint32_t x, uint32_t y, uint32_t now_ms);   // mode 'a': show a hit for LED_HOLD_MS
// Command L: a pattern for hold_ms (0 = until cleared), flashing with blink_ms if non-zero.
// x = y = hold = 0 clears every pattern. Returns false if the mode ignores patterns.
// Mode p shows each pattern by itself in turn; mode c ORs them, like the hits of mode a (ledpat.h).
bool leds_pattern(uint32_t x, uint32_t y, uint32_t hold_ms, uint32_t blink_ms, uint32_t now_ms);
void leds_tick(uint32_t now_ms);               // expire, blink, take turns, and shift out when the lines change

typedef enum { STAT_OFF, STAT_GREEN, STAT_BLUE, STAT_AMBER, STAT_RED } stat_colour_t;
void status_set(stat_colour_t c, bool blink);
bool status_parse(const char *name, stat_colour_t *c);
void status_tick(uint32_t now_ms);
