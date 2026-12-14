#include "chanmap.h"

void band_to_xy(uint64_t band, uint32_t *x, uint32_t *y) {
    uint32_t xs = 0, ys = 0;
    for (int i = 0; i < NCH; i++) {
        if (!((band >> i) & 1)) continue;
        if ((i & 1) == 0) xs |= 1u << (i / 2);
        else ys |= 1u << (NY - 1 - (i - 1) / 2);
    }
    *x = xs;
    *y = ys;
}

void band_name(int i, char *buf) {
    int n = (i & 1) == 0 ? i / 2 : NY - 1 - (i - 1) / 2;
    buf[0] = (i & 1) == 0 ? 'X' : 'Y';
    buf[1] = (char)('0' + n / 10);
    buf[2] = (char)('0' + n % 10);
    buf[3] = 0;
}

uint64_t led_levels(uint32_t x, uint32_t y) {
    uint64_t cols = (uint64_t)(x & ((1u << NX) - 1));
    uint64_t rows = (uint64_t)(~y & ((1u << NY) - 1));
    return cols | (rows << LED_ROW0);
}
