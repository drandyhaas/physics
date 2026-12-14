// Muon Panel readout board: RP2040 pin map and board constants.
// Source of truth for the wiring: kicad/gen/readout_sch.py (MCU sheet) and hv_sch.py.
#pragma once

// UART0 to the ESP32-C3 (firmware/PROTOCOL.md)
#define PIN_ESP_TX      0    // -> ESP32-C3 U0RXD
#define PIN_ESP_RX      1    // <- ESP32-C3 U0TXD
#define ESP_BAUD        921600

// 74LV165A hit-snapshot chain (PIO)
#define PIN_SR_CLK      2
#define PIN_SR_LOAD     3    // SH/LD, active low
#define PIN_SR_DATA     4    // QH of the last 74LV165A (U25)

// 74HC595 LED line chain (bit-banged)
#define PIN_LED_DATA    5
#define PIN_LED_CLK     6
#define PIN_LED_LATCH   7

// HV supply, through the 2x5 header (design doc 4.4)
#define PIN_HV_GATE     8    // PWM slice 4 A: its duty sets the HV board's drive level (VBUS = 3.0 V x duty)
#define PIN_HV_EN       9    // the HV board's enable: its buck and its oscillator's gate supply (100k pull-down)
#define PIN_VTH_PWM     10   // PWM slice 5 A -> 10k/1uF -> comparator threshold

#define PIN_I2C_SDA     12   // I2C0: LPS22HH (0x5D) here, LPS22HH (0x5C) on the HV board, INA226 (0x40)
#define PIN_I2C_SCL     13

#define PIN_ESP_EN      14   // ESP32-C3 EN (10k pull-up, 1uF)
#define PIN_ESP_BOOT    15   // ESP32-C3 IO9: low at reset = download mode

// Status RGB LED: anodes on +3V3, each cathode through its resistor to a GPIO, active low. Red through
// 330R, green and blue through 100R (~3-7 mA each), so leds.c sets these pads to 12 mA drive.
// Which colour each GPIO lights is not yet checked on a board: readout_sch.py wires the LED by the
// vendor's pinout ("cathodes 1 B, 2 R, 3 G") and the KiCad symbol's pin names disagree with it. If the
// first board shows the wrong colours, swap these three numbers: nothing else knows which is which.
#define PIN_STAT_R      16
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
// HV divider: 67 x 15M on top, 97.6k + 82.5k below (hv_sch.py).
#define DIV_TOP_OHM     (67.0f * 15e6f)
#define DIV_BOT_OHM     180.1e3f
#define HV_PER_VMON     ((DIV_TOP_OHM + DIV_BOT_OHM) / DIV_BOT_OHM)   // ~5581 V per volt
// The ADC's reference is the bare +3V3 rail (+-2.5 % worst case), and V_MON is not ratiometric, so
// the HV reads off by the rail's error. Each unit's reading is multiplied by its calibration factor
// (command G, saved by the ESP32 and sent at every start; 1.0 until then): the rail's measured
// voltage / 3.300, or, with an HV probe on the plane, the present factor x probe / reading.
#define HV_CAL_MIN      0.9f
#define HV_CAL_MAX      1.1f
// I_MON: the ladder's DC current enters at its cold end (LADDER_RET), which is fed from +3V3
// through 100k (hv_sch.py, Drive sheet). So I_MON = 3.3 V - I x 100k: 3.3 V at no current,
// ~2.1 V at 12 uA, 0 V at 33 uA. The ADC's reference is the same 3.3 V, so the reading is
// ratiometric: I = (4096 - code) / 4096 x 3.3 V / 100k.
#define I_MON_OHM       100e3f
// 12 V rail divider 100k / 22k: the boost's 11.9 V reads 2.15 V.
#define V12_PER_V       ((100e3f + 22e3f) / 22e3f)
// 5.2 V rail divider R206/R207, also 100k / 22k: 5.2 V reads 0.94 V.
#define V5_PER_V        ((100e3f + 22e3f) / 22e3f)

// --- channels -----------------------------------------------------------------
// The readout board's grid: 22 x 21 strips on the full unit's board, 8 x 8 on the Muon Panel Mini's
// (build with MUON_MINI defined: cmake -DMUON_MINI=ON). The rest follows from these two numbers.
#ifdef MUON_MINI
#define NX              8    // X strips (LED columns)
#define NY              8    // Y strips (LED rows)
#else
#define NX              22   // X strips (LED columns)
#define NY              21   // Y strips (LED rows)
#endif
#define NCH             (NX + NY)               // comparator channels: 43 (16)
#define SR_CHIPS        ((NCH + 7) / 8)         // 74LV165As: 6 (2)
#define SR_BITS         (8 * SR_CHIPS)          // their inputs: 48 (16); the last NCH..SR_BITS-1 are tied high
#define SR_READ_BITS    48                      // bits sr165.pio clocks out each pass, on either board
#define LED_COL_CHIPS   ((NX + 7) / 8)          // 74HC595s for the columns: 3 (1)
#define LED_ROW_CHIPS   ((NY + 7) / 8)          // and for the rows: 3 (1)
#define LED_ROW0        (8 * LED_COL_CHIPS)     // the 74HC595 output of row 0: 24 (8)
#define LED_BITS        (8 * (LED_COL_CHIPS + LED_ROW_CHIPS))   // the LED chain's outputs: 48 (16)
#if NX > 32 || NY > 32 || SR_BITS > SR_READ_BITS || LED_BITS > 64
#error "the grid doesn't fit the 32-bit strip masks or the 48-bit snapshot"
#endif

// --- HV limits (design doc 4.4, 4.7) ------------------------------------------
// The HV board's comparator stops the drive at ~14.93 kV (OV_TAP = 1.225 V, from its own reference). The
// firmware trip sits below it even if the reading is 2.5 % low (+3V3 high, uncalibrated): 14.76 kV.
#define HV_MAX_TARGET_V     14100.0f
#define HV_OV_TRIP_V        14400.0f
#define HV_RAMP_V_PER_S     100.0f
// HV_GATE's duty sets the HV board's buck: VBUS = 3.0 V x duty, filtered there (~10 ms). Its ZVS
// oscillator and 1:100 transformer give the ladder ~630 x VBUS peak to peak, and the ladder ~6.6 kV
// of HV per volt of VBUS (ngspice, kicad/gen/hv_sim): ~19.8 kV per unit of duty. The oscillator only
// starts near VBUS = 0.5 V (duty ~0.17, ~3.3 kV), so below that the output is 0.
#define HV_PWM_HZ           100000u
#define HV_DUTY_MAX         0.87f      // VBUS <= 2.6 V: ~17 kV open, under the hardware cap's reach
#define HV_FF_V_PER_DUTY    19800.0f   // the loop's feed-forward: duty = set-point / this, the PI trims it
#define HV_LEAK_TRIP_A      8e-6f      // ladder current above divider current
#define HV_NR_TIME_S        3.0f
#define HV_NR_MIN_V         300.0f
#define HV_NR_ARM_V         4000.0f    // NR is judged once the set-point is past the oscillator's start
// Stall: the drive at its maximum while the HV stays this far under the set-point. An oscillator that
// locks into its ~300 kHz mode (a start at full VBUS into an empty ladder; ngspice) draws ~0.6 A and
// stalls near 5 kV: trip DS, and the restart ramps VBUS up from zero, which starts it cleanly.
#define HV_STALL_V          1000.0f
#define HV_STALL_S          5.0f
#define HV_SPARK_DROP       0.05f      // fractional drop within 10 ms
#define HV_SPARK_MAX        5          // per 60 s
#define V12_MIN_V           10.5f      // the HV board's 12 V rail; the boost makes 11.9 V from USB's 5 V
// The monitor lines, checked before each start (fault MN). V_MON and I_MON reach the ADC through 1k to
// 1 nF only, so an open header pin (or no HV board) leaves them floating. With the drive off, I_MON
// sits at full scale (no ladder current through its 100k from the HV board's +3V3), and V_MON near 0
// once the divider has bled the plane down (tau ~4 s: 14.1 kV to under 10 V in 30 s).
#define IMON_IDLE_MIN       0.90f      // fraction of full scale (ratiometric)
#define HV_IDLE_MAX_V       200.0f
#define HV_BLEED_S          30.0f      // V_MON is judged only once the supply has been off this long
#define V5_LOW_V            5.0f       // the 5.2 V rail: below this the boost is at its current limit

#define VTH_DEFAULT_MV      100
#define LED_HOLD_MS         50
#define LINK_TIMEOUT_S      30
