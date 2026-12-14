// Room sensor (LPS22HH, readout board, 0x5D), gap sensor (LPS22HH, HV board, through the header, 0x5C) and the input
// monitor (INA226, readout board: the current and voltage arriving on J1).
#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    bool gap_ok;          // LPS22HH answered this time
    int32_t gap_pa;       // Pa
    int32_t gap_c100;     // 0.01 degC (the chip's own temperature, in the gas)
    bool room_ok;         // the room LPS22HH answered
    int32_t room_pa;
    int32_t room_c100;    // 0.01 degC (the chip's own temperature)
    bool in_ok;           // INA226 answered
    int32_t in_mv;        // the input's voltage (mV) and current (mA), averaged over ~1.1 s
    int32_t in_ma;
} sensors_t;

void sensors_init(void);
void sensors_read(sensors_t *s);   // ~3 ms of I2C; call once a second
