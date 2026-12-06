// INA226 on the readout board's input (U10, I2C 0x40): the current through R208 (10 mOhm) and the input's
// voltage. Pure arithmetic here, so the host tests can check it; sensors.c does the I2C.
#pragma once
#include <stdint.h>

#define INA226_ADDR       0x40     // A0 and A1 tied to GND
#define INA226_REG_CONFIG 0x00
#define INA226_REG_SHUNT  0x01     // signed, 2.5 uV per count
#define INA226_REG_BUS    0x02     // unsigned, 1.25 mV per count
#define INA226_REG_MFR_ID 0xFE     // 0x5449, "TI"
#define INA226_MFR_TI     0x5449
#define INA226_SHUNT_MOHM 10

// Continuous shunt and bus conversions, 1.1 ms each, averaged 512 times: a new pair every ~1.13 s, the mean
// over all of it. Bit 14 always reads 1.
#define INA226_CONFIG     ((1u << 14) | (6u << 9) | (4u << 6) | (4u << 3) | 7u)

// The input's current in mA from the shunt register: 2.5 uV / 10 mOhm = 0.25 mA a count.
static inline int32_t ina226_ma(uint16_t shunt_reg) {
    int32_t uv_x10 = (int32_t)(int16_t)shunt_reg * 25;              // 0.1 uV
    return uv_x10 / (10 * INA226_SHUNT_MOHM);                       // uV / mOhm = mA
}

// The input's voltage in mV from the bus register: 1.25 mV a count.
static inline int32_t ina226_mv(uint16_t bus_reg) { return (int32_t)((bus_reg & 0x7FFFu) * 5u / 4u); }
