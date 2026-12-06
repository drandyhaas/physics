// Muon Panel readout board: RP2040 pin map and board constants.
// Source of truth for the wiring: kicad/gen/readout_sch.py (MCU sheet) and hv_sch.py.
#pragma once

// UART0 to the ESP32-C3 (firmware/PROTOCOL.md)
#define PIN_ESP_TX      0    // -> ESP32-C3 U0RXD
#define PIN_ESP_RX      1    // <- ESP32-C3 U0TXD
#define ESP_BAUD        921600

// 74HC165 hit-snapshot chain (PIO)
#define PIN_SR_CLK      2
#define PIN_SR_LOAD     3    // SH/LD, active low
#define PIN_SR_DATA     4    // QH of the last 74HC165 (U25)

// 74HC595 LED line chain (bit-banged)
#define PIN_LED_DATA    5
#define PIN_LED_CLK     6
#define PIN_LED_LATCH   7

// HV supply, through the 2x5 header (design doc 4.4)
#define PIN_HV_GATE     8    // PWM slice 4 A -> UCC27511 IN+
#define PIN_HV_EN       9    // through the reed switch (rail 4's magnet) to the HV board
#define PIN_VTH_PWM     10   // PWM slice 5 A -> 10k/1uF -> comparator threshold

#define PIN_I2C_SDA     12   // I2C0: BME280 (0x76) here, LPS22HH (0x5C) on the HV board
#define PIN_I2C_SCL     13

#define PIN_ESP_EN      14   // ESP32-C3 EN (10k pull-up, 1uF)
#define PIN_ESP_BOOT    15   // ESP32-C3 IO9: low at reset = download mode

#define PIN_STAT_R      16   // status LED cathodes through 330R: active low
#define PIN_STAT_G      17
#define PIN_STAT_B      18
#define PIN_SYNC        19   // <- ESP32-C3 IO4, once-a-second sync pulse

// The chain link (src/link.h): J1's D+/D- through U7 (IN, the panel before this one, or a computer's USB)
// and J3's through U8 (OUT, the next panel). SP3485s, receivers always on; DE has a 100k pull-down.
#define PIN_LINK_IN_TX  20   // PIO1 -> U7 DI
#define PIN_LINK_IN_RX  21   // UART1 RX <- U7 RO
#define PIN_LINK_IN_DE  22   // PIO1 side-set -> U7 DE
#define PIN_LINK_OUT_TX 23   // PIO1 -> U8 DI
#define PIN_LINK_OUT_RX 24   // PIO1 <- U8 RO
#define PIN_LINK_OUT_DE 25   // PIO1 side-set -> U8 DE

#define ADC_V_MON       0    // GP26: V_MON through 1k/1nF
#define ADC_I_MON       1    // GP27: I_MON
#define ADC_V12         2    // GP28: the 12 V rail (the readout's boost, for the HV board) through 100k/22k
#define ADC_V5          3    // GP29: the 5.2 V rail (U9's output: this board and J3) through 100k/22k

// --- analogue scale factors -------------------------------------------------
#define ADC_VREF        3.3f
#define ADC_COUNTS      4096.0f
// HV divider: 67 x 15M on top, 127k + 93.1k below (hv_sch.py).
#define DIV_TOP_OHM     (67.0f * 15e6f)
#define DIV_BOT_OHM     220.1e3f
#define HV_PER_VMON     ((DIV_TOP_OHM + DIV_BOT_OHM) / DIV_BOT_OHM)   // ~4567 V per volt
// I_MON: the ladder's DC current enters at its cold end (LADDER_RET), which is fed from +3V3
// through 100k (hv_sch.py, Boost sheet). So I_MON = 3.3 V - I x 100k: 3.3 V at no current,
// ~2.1 V at 12 uA, 0 V at 33 uA. The ADC's reference is the same 3.3 V, so the reading is
// ratiometric: I = (4096 - code) / 4096 x 3.3 V / 100k.
#define I_MON_OHM       100e3f
// 12 V rail divider 100k / 22k: the boost's 11.9 V reads 2.15 V.
#define V12_PER_V       ((100e3f + 22e3f) / 22e3f)
// 5.2 V rail divider R206/R207, also 100k / 22k: 5.2 V reads 0.94 V.
#define V5_PER_V        ((100e3f + 22e3f) / 22e3f)

// --- channels -----------------------------------------------------------------
#define NX              22   // X strips (LED columns)
#define NY              21   // Y strips (LED rows)
#define NCH             (NX + NY)      // 43 comparator channels
#define SR_BITS         48             // six 74HC165s

// --- HV limits (design doc 4.4, 4.7) ------------------------------------------
#define HV_MAX_TARGET_V     12500.0f
#define HV_OV_TRIP_V        12800.0f   // the HV board's comparator cuts the gate at ~13.2 kV (OV_TAP = 1.225 V)
#define HV_RAMP_V_PER_S     100.0f
#define HV_PWM_HZ           100000u
#define HV_DUTY_MAX         0.45f      // peak inductor current 12 V * 4.5 us / 470 uH = 0.11 A
#define HV_LEAK_TRIP_A      8e-6f      // ladder current above divider current
#define HV_NR_TIME_S        3.0f
#define HV_NR_MIN_V         300.0f
#define HV_SPARK_DROP       0.05f      // fractional drop within 10 ms
#define HV_SPARK_MAX        5          // per 60 s
#define V12_MIN_V           10.5f      // the HV board's 12 V rail; the boost makes 11.9 V from USB's 5 V
#define V5_LOW_V            5.0f       // the 5.2 V rail: below this the boost is at its current limit

#define VTH_DEFAULT_MV      100
#define LED_HOLD_MS         50
#define LINK_TIMEOUT_S      30
