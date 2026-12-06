// Room sensor (BME280, readout board) and gap sensor (LPS22HH, HV board, through the header).
#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    bool gap_ok;          // LPS22HH answered this time
    int32_t gap_pa;       // Pa
    int32_t gap_c100;     // 0.01 degC (the chip's own temperature, in the gas)
    bool room_ok;         // BME280 answered
    int32_t room_pa;
    int32_t room_c100;
    int32_t room_rh100;   // 0.01 %RH
} sensors_t;

void sensors_init(void);
void sensors_read(sensors_t *s);   // ~2 ms of I2C; call once a second
