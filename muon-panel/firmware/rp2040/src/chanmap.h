// Channel bookkeeping: 74LV165A snapshot bits -> X/Y strips, and X/Y masks -> 74HC595 line levels.
// Pure C (no SDK), so the host tests can check it.
#pragma once
#include <stdint.h>
#include "board.h"

// The PIO reads the chain MSB-first into two 24-bit words, SR_READ_BITS (48) bits a pass. Joined, and
// shifted down past the bits clocked out after the chain's SR_BITS (on a board with fewer registers
// those are the first register's grounded serial input), bit k is input k of readout_sch.py's `hits`
// list: k = 8*chip + i for 74LV165A U(20+chip), parallel input i (A..H). Inputs 0..NCH-1 are the
// comparator outputs in band order; any above are spare, tied high. A comparator pulls its input LOW
// while its pad is above threshold.
static inline uint64_t snap_join(uint32_t w0, uint32_t w1) {
    uint64_t v = ((uint64_t)(w0 & 0xFFFFFFu) << 24) | (w1 & 0xFFFFFFu);
    return v >> (SR_READ_BITS - SR_BITS);
}

#define BAND_MASK ((1ull << NCH) - 1)

// Channels firing in a snapshot, as a band-order mask (bit i = band channel i).
static inline uint64_t snap_active(uint64_t v) { return ~v & BAND_MASK; }

// Band order (readout_sch.channels()): X00, Y(NY-1), X01, Y(NY-2), ...: X00, Y20, X01, Y19, ... X20, Y00, X21
// on the full board, X00, Y07, ... X07, Y00 on the Mini's. Even band index 2k is X strip k; odd index 2k+1
// is Y strip NY-1-k.
void band_to_xy(uint64_t band, uint32_t *x, uint32_t *y);

// "X05" / "Y20" for band channel i. buf needs 4 bytes.
void band_name(int i, char *buf);

// The LED_BITS output levels of the 74HC595 chain (bit p = output p, U30 QA = 0 ...). Outputs 0..NX-1
// drive LED columns X00.. (anodes: high = on); LED_ROW0.. LED_ROW0+NY-1 drive rows Y00.. (cathodes: low
// = on); the rest are unused (low). With x = y = 0 every LED is off. Full board: columns 0..21, rows
// 24..44 of 48 (U30-U35); the Mini's: columns 0..7 (U30), rows 8..15 (U31).
uint64_t led_levels(uint32_t x, uint32_t y);
