// Channel bookkeeping: 74LV165A snapshot bits -> X/Y strips, and X/Y masks -> 74HC595 line levels.
// Pure C (no SDK), so the host tests can check it.
#pragma once
#include <stdint.h>
#include "board.h"

// The PIO reads the chain MSB-first into two 24-bit words. Joined as
//   v = (w0 << 24) | w1
// bit k of v is input k of readout_sch.py's `hits` list: k = 8*chip + i for 74LV165A U(20+chip),
// parallel input i (A..H). Inputs 0..42 are the comparator outputs in band order; 43..47 are
// spare, tied high. A comparator pulls its input LOW while its pad is above threshold.
static inline uint64_t snap_join(uint32_t w0, uint32_t w1) {
    return ((uint64_t)(w0 & 0xFFFFFFu) << 24) | (w1 & 0xFFFFFFu);
}

#define BAND_MASK ((1ull << NCH) - 1)

// Channels firing in a snapshot, as a band-order mask (bit i = band channel i).
static inline uint64_t snap_active(uint64_t v) { return ~v & BAND_MASK; }

// Band order (readout_sch.channels()): X00, Y20, X01, Y19, ... X20, Y00, X21.
// Even band index 2k is X strip k; odd index 2k+1 is Y strip 20-k.
void band_to_xy(uint64_t band, uint32_t *x, uint32_t *y);

// "X05" / "Y20" for band channel i. buf needs 4 bytes.
void band_name(int i, char *buf);

// The 48 output levels of the 74HC595 chain (bit p = output p, U30 QA = 0 ... U35 QH = 47).
// Outputs 0..21 drive LED columns X00..X21 (anodes: high = on); 24..44 drive rows Y00..Y20
// (cathodes: low = on); the rest are unused (low). With x = y = 0 every LED is off.
uint64_t led_levels(uint32_t x, uint32_t y);
