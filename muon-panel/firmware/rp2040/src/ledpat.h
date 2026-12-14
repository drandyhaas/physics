// The LED grid's patterns (command L, and the hits of mode a), and which lines to drive at each moment.
// Pure C (no SDK), so the host tests can check it.
//
// The grid is a plain row/column matrix: the LED at column i, row m lights while column line Xi and row
// line Ym are both driven. Whatever is driven at once shows as every chosen column x every chosen row,
// so two rectangles driven together show as one bigger one. Multiplexed (mode p: the fill gauge and its
// alarm), each pattern has the grid to itself for LEDPAT_SLOT_MS in turn, so each shows as itself.
// Otherwise (the hits of modes a and c) the patterns are OR-ed: two hits within the hold can light a
// stray "ghost" LED, which doesn't matter for a display, while multiplexing would dim busy hits and
// keep the lines switching over the pads with the HV on.
//
// Brightness: each line has its own 1k, so a c x r rectangle gives each of its LEDs ~1.5 mA / (c + r)
// while it is shown (0.75 mA for one LED, ~35 uA for the whole grid). Big patterns are dim; few lines
// at a time keep them bright.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define LEDPAT_N        16   // patterns at once; another replaces the oldest
// A multiplexed pattern's turn. The lines move through 1k/1uF (tau 1 ms): an LED lights ~1.5 ms into
// its turn and goes out ~0.3 ms into the next one's, so a 4 ms turn shows it for ~70 % of the turn.
// Two patterns cycle at 125 Hz, past flicker.
#define LEDPAT_SLOT_MS  4

typedef struct {
    bool used;
    uint32_t x, y;                 // columns (22 bits), rows (21 bits)
    uint32_t start_ms, until_ms;   // until_ms 0 = no expiry
    uint32_t blink_ms;             // half-period, 0 = steady
} ledpat_one_t;

typedef struct {
    ledpat_one_t p[LEDPAT_N];
    int slot;                      // multiplexed: whose turn it is
    uint32_t slot_ms;              // ... since when
} ledpat_t;

void ledpat_clear(ledpat_t *t);
// A pattern for hold_ms (0 = until cleared), flashing with half-period blink_ms if non-zero.
void ledpat_add(ledpat_t *t, uint32_t x, uint32_t y, uint32_t hold_ms, uint32_t blink_ms, uint32_t now_ms);
// The columns and rows to drive at now_ms: one pattern's (mux), or all of them OR-ed. Drops expired ones.
void ledpat_lines(ledpat_t *t, bool mux, uint32_t now_ms, uint32_t *x, uint32_t *y);
