#include "bme280_comp.h"

void bme280_parse_calib(const uint8_t a[26], const uint8_t b[7], bme280_calib_t *c) {
#define U16(i) ((uint16_t)(a[i] | (a[(i) + 1] << 8)))
#define S16(i) ((int16_t)U16(i))
    c->T1 = U16(0); c->T2 = S16(2); c->T3 = S16(4);
    c->P1 = U16(6); c->P2 = S16(8); c->P3 = S16(10); c->P4 = S16(12); c->P5 = S16(14);
    c->P6 = S16(16); c->P7 = S16(18); c->P8 = S16(20); c->P9 = S16(22);
    c->H1 = a[25];
#undef U16
#undef S16
    c->H2 = (int16_t)(b[0] | (b[1] << 8));
    c->H3 = b[2];
    c->H4 = (int16_t)(((int16_t)(int8_t)b[3] << 4) | (b[4] & 0x0F));
    c->H5 = (int16_t)(((int16_t)(int8_t)b[5] << 4) | (b[4] >> 4));
    c->H6 = (int8_t)b[6];
}

int32_t bme280_temp(const bme280_calib_t *c, int32_t adc_T, int32_t *t_fine) {
    int32_t var1 = ((((adc_T >> 3) - ((int32_t)c->T1 << 1))) * ((int32_t)c->T2)) >> 11;
    int32_t var2 = (((((adc_T >> 4) - ((int32_t)c->T1)) * ((adc_T >> 4) - ((int32_t)c->T1))) >> 12) *
                    ((int32_t)c->T3)) >> 14;
    *t_fine = var1 + var2;
    return (*t_fine * 5 + 128) >> 8;
}

uint32_t bme280_press(const bme280_calib_t *c, int32_t adc_P, int32_t t_fine) {
    int64_t var1 = ((int64_t)t_fine) - 128000;
    int64_t var2 = var1 * var1 * (int64_t)c->P6;
    var2 = var2 + ((var1 * (int64_t)c->P5) << 17);
    var2 = var2 + (((int64_t)c->P4) << 35);
    var1 = ((var1 * var1 * (int64_t)c->P3) >> 8) + ((var1 * (int64_t)c->P2) << 12);
    var1 = (((((int64_t)1) << 47) + var1)) * ((int64_t)c->P1) >> 33;
    if (var1 == 0) return 0;
    int64_t p = 1048576 - adc_P;
    p = (((p << 31) - var2) * 3125) / var1;
    var1 = (((int64_t)c->P9) * (p >> 13) * (p >> 13)) >> 25;
    var2 = (((int64_t)c->P8) * p) >> 19;
    p = ((p + var1 + var2) >> 8) + (((int64_t)c->P7) << 4);
    return (uint32_t)p;
}

uint32_t bme280_hum(const bme280_calib_t *c, int32_t adc_H, int32_t t_fine) {
    int32_t v = t_fine - ((int32_t)76800);
    v = (((((adc_H << 14) - (((int32_t)c->H4) << 20) - (((int32_t)c->H5) * v)) + ((int32_t)16384)) >> 15) *
         (((((((v * ((int32_t)c->H6)) >> 10) * (((v * ((int32_t)c->H3)) >> 11) + ((int32_t)32768))) >> 10) +
            ((int32_t)2097152)) * ((int32_t)c->H2) + 8192) >> 14));
    v = (v - (((((v >> 15) * (v >> 15)) >> 7) * ((int32_t)c->H1)) >> 4));
    v = v < 0 ? 0 : v;
    v = v > 419430400 ? 419430400 : v;
    return (uint32_t)(v >> 12);
}
