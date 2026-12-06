// BME280 compensation (Bosch BME280 datasheet, section 4.2.3: the integer formulas). Pure C.
#pragma once
#include <stdint.h>

typedef struct {
    uint16_t T1; int16_t T2, T3;
    uint16_t P1; int16_t P2, P3, P4, P5, P6, P7, P8, P9;
    uint8_t H1, H3; int16_t H2, H4, H5; int8_t H6;
} bme280_calib_t;

// Calibration from the chip's registers 0x88..0xA1 (26 bytes) and 0xE1..0xE7 (7 bytes).
void bme280_parse_calib(const uint8_t a[26], const uint8_t b[7], bme280_calib_t *c);

// Raw 20-bit temperature -> 0.01 degC; sets *t_fine for the other two.
int32_t bme280_temp(const bme280_calib_t *c, int32_t adc_T, int32_t *t_fine);
// Raw 20-bit pressure -> Pa in Q24.8 (divide by 256), 0 on a bad calibration.
uint32_t bme280_press(const bme280_calib_t *c, int32_t adc_P, int32_t t_fine);
// Raw 16-bit humidity -> %RH in Q22.10 (divide by 1024).
uint32_t bme280_hum(const bme280_calib_t *c, int32_t adc_H, int32_t t_fine);
