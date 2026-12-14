// LPS22HH output conversion (ST LPS22HH datasheet: PRESS_OUT is 24-bit two's complement at 4096 LSB per
// hPa, TEMP_OUT 16-bit two's complement at 100 LSB per degC). Pure C, so the host tests can check it.
#pragma once
#include <stdint.h>

// d = registers 0x28..0x2C: PRESS_OUT_XL, _L, _H, TEMP_OUT_L, _H.
static inline void lps22hh_convert(const uint8_t d[5], int32_t *pa, int32_t *c100) {
    int32_t p = (int32_t)((uint32_t)d[0] | ((uint32_t)d[1] << 8) | ((uint32_t)d[2] << 16) | ((d[2] & 0x80) ? 0xFF000000u : 0));
    *pa = (int32_t)(((int64_t)p * 100) / 4096);
    *c100 = (int16_t)(d[3] | (d[4] << 8));
}
