#include "sensors.h"

#include "board.h"
#include "hardware/i2c.h"
#include "ina226.h"
#include "lps22hh.h"
#include "pico/stdlib.h"

#define I2C            i2c0
#define I2C_HZ         100000     // the gap sensor is on the other board, through the header
#define I2C_TIMEOUT_US 5000
#define LPS_GAP_ADDR   0x5C       // the HV board's LPS22HH, in the gas: SA0 tied to GND
#define LPS_ROOM_ADDR  0x5D       // this board's LPS22HH, in the room: SA0 tied to +3V3

static bool room_ok, gap_ok, ina_ok;

static bool wr(uint8_t addr, uint8_t reg, uint8_t val) {
    uint8_t b[2] = {reg, val};
    return i2c_write_timeout_us(I2C, addr, b, 2, false, I2C_TIMEOUT_US) == 2;
}

static bool rd(uint8_t addr, uint8_t reg, uint8_t *buf, size_t n) {
    if (i2c_write_timeout_us(I2C, addr, &reg, 1, true, I2C_TIMEOUT_US) != 1) return false;
    return i2c_read_timeout_us(I2C, addr, buf, n, false, I2C_TIMEOUT_US) == (int)n;
}

static bool lps_setup(uint8_t addr) {
    uint8_t id;
    if (!rd(addr, 0x0F, &id, 1) || id != 0xB3) return false;
    // CTRL_REG2: register auto-increment (the default) ; CTRL_REG1: 1 Hz, low-pass on, block update
    return wr(addr, 0x11, 0x10) && wr(addr, 0x10, (1 << 4) | (1 << 3) | (1 << 1));
}

// One LPS22HH's pressure (Pa) and chip temperature (0.01 degC); false if it didn't answer.
static bool lps_read(uint8_t addr, int32_t *pa, int32_t *c100) {
    uint8_t d[5];
    if (!rd(addr, 0x28, d, 5)) return false;
    lps22hh_convert(d, pa, c100);
    return true;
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
    room_ok = lps_setup(LPS_ROOM_ADDR);
    gap_ok = lps_setup(LPS_GAP_ADDR);
    ina_ok = ina_setup();
}

void sensors_read(sensors_t *s) {
    if (!room_ok) room_ok = lps_setup(LPS_ROOM_ADDR);
    s->room_ok = room_ok && lps_read(LPS_ROOM_ADDR, &s->room_pa, &s->room_c100);
    if (!s->room_ok) room_ok = false;
    if (!gap_ok) gap_ok = lps_setup(LPS_GAP_ADDR);
    s->gap_ok = gap_ok && lps_read(LPS_GAP_ADDR, &s->gap_pa, &s->gap_c100);
    if (!s->gap_ok) gap_ok = false;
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
