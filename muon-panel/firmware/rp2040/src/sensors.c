#include "sensors.h"

#include "board.h"
#include "bme280_comp.h"
#include "hardware/i2c.h"
#include "ina226.h"
#include "pico/stdlib.h"

#define I2C            i2c0
#define I2C_HZ         100000     // the LPS22HH is on the other board, through the header
#define I2C_TIMEOUT_US 5000
#define BME280_ADDR    0x76       // SDO tied to GND
#define LPS22HH_ADDR   0x5C       // SA0 tied to GND

static bool bme_ok, lps_ok, ina_ok;
static bme280_calib_t cal;

static bool wr(uint8_t addr, uint8_t reg, uint8_t val) {
    uint8_t b[2] = {reg, val};
    return i2c_write_timeout_us(I2C, addr, b, 2, false, I2C_TIMEOUT_US) == 2;
}

static bool rd(uint8_t addr, uint8_t reg, uint8_t *buf, size_t n) {
    if (i2c_write_timeout_us(I2C, addr, &reg, 1, true, I2C_TIMEOUT_US) != 1) return false;
    return i2c_read_timeout_us(I2C, addr, buf, n, false, I2C_TIMEOUT_US) == (int)n;
}

static bool bme_setup(void) {
    uint8_t id, a[26], b[7];
    if (!rd(BME280_ADDR, 0xD0, &id, 1) || id != 0x60) return false;
    if (!rd(BME280_ADDR, 0x88, a, 26) || !rd(BME280_ADDR, 0xE1, b, 7)) return false;
    bme280_parse_calib(a, b, &cal);
    // humidity x1; then temperature x2, pressure x16, normal mode; standby 1000 ms, IIR filter 4
    return wr(BME280_ADDR, 0xF2, 0x01) && wr(BME280_ADDR, 0xF5, (5 << 5) | (2 << 2)) &&
           wr(BME280_ADDR, 0xF4, (2 << 5) | (5 << 2) | 3);
}

static bool lps_setup(void) {
    uint8_t id;
    if (!rd(LPS22HH_ADDR, 0x0F, &id, 1) || id != 0xB3) return false;
    // CTRL_REG2: register auto-increment (the default) ; CTRL_REG1: 1 Hz, low-pass on, block update
    return wr(LPS22HH_ADDR, 0x11, 0x10) && wr(LPS22HH_ADDR, 0x10, (1 << 4) | (1 << 3) | (1 << 1));
}

static bool rd16(uint8_t addr, uint8_t reg, uint16_t *v) {
    uint8_t b[2];
    if (!rd(addr, reg, b, 2)) return false;
    *v = (uint16_t)((b[0] << 8) | b[1]);   // the INA226 sends the high byte first
    return true;
}

static bool ina_setup(void) {
    uint16_t id;
    if (!rd16(INA226_ADDR, INA226_REG_MFR_ID, &id) || id != INA226_MFR_TI) return false;
    uint8_t b[3] = {INA226_REG_CONFIG, (uint8_t)(INA226_CONFIG >> 8), (uint8_t)INA226_CONFIG};
    return i2c_write_timeout_us(I2C, INA226_ADDR, b, 3, false, I2C_TIMEOUT_US) == 3;
}

void sensors_init(void) {
    i2c_init(I2C, I2C_HZ);
    gpio_set_function(PIN_I2C_SDA, GPIO_FUNC_I2C);
    gpio_set_function(PIN_I2C_SCL, GPIO_FUNC_I2C);   // pull-ups: 4.7k on the readout board
    bme_ok = bme_setup();
    lps_ok = lps_setup();
    ina_ok = ina_setup();
}

void sensors_read(sensors_t *s) {
    uint8_t d[8];
    if (!bme_ok) bme_ok = bme_setup();
    s->room_ok = bme_ok && rd(BME280_ADDR, 0xF7, d, 8);
    if (s->room_ok) {
        int32_t adc_p = (d[0] << 12) | (d[1] << 4) | (d[2] >> 4);
        int32_t adc_t = (d[3] << 12) | (d[4] << 4) | (d[5] >> 4);
        int32_t adc_h = (d[6] << 8) | d[7];
        int32_t tf;
        s->room_c100 = bme280_temp(&cal, adc_t, &tf);
        s->room_pa = (int32_t)(bme280_press(&cal, adc_p, tf) / 256);
        s->room_rh100 = (int32_t)((bme280_hum(&cal, adc_h, tf) * 100) / 1024);
    } else {
        bme_ok = false;
    }
    if (!lps_ok) lps_ok = lps_setup();
    s->gap_ok = lps_ok && rd(LPS22HH_ADDR, 0x28, d, 5);
    if (s->gap_ok) {
        int32_t p = (int32_t)((uint32_t)d[0] | ((uint32_t)d[1] << 8) | ((uint32_t)d[2] << 16) | ((d[2] & 0x80) ? 0xFF000000u : 0));
        s->gap_pa = (int32_t)(((int64_t)p * 100) / 4096);       // 4096 LSB per hPa
        s->gap_c100 = (int16_t)(d[3] | (d[4] << 8));             // 0.01 degC per LSB
    } else {
        lps_ok = false;
    }
    if (!ina_ok) ina_ok = ina_setup();
    uint16_t sh, bus;
    s->in_ok = ina_ok && rd16(INA226_ADDR, INA226_REG_SHUNT, &sh) && rd16(INA226_ADDR, INA226_REG_BUS, &bus);
    if (s->in_ok) {
        s->in_ma = ina226_ma(sh);
        s->in_mv = ina226_mv(bus);
    } else {
        ina_ok = false;
    }
}
