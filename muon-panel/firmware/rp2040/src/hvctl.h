// HV supply controller: ramp, PI loop on V_MON, and trips (design doc 4.4, 4.7; PROTOCOL.md).
// Pure C: the 1 kHz timer interrupt feeds it measurements and applies duty/enable. The duty sets the HV
// board's drive level (its buck: VBUS = 3.0 V x duty); the enable starts and stops its drive.
#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef enum { HV_OFF = 0, HV_RAMP, HV_ON, HV_FAULT } hv_state_t;

typedef struct {
    float v;        // measured HV (V)
    float i;        // ladder current (A)
    float v12;      // the HV board's 12 V rail, from the readout's 5 V -> 12 V boost (V)
    bool gap_ok;    // the gap pressure sensor answers
} hv_meas_t;

#define HV_SPARK_LOG 8

typedef struct {
    // settings
    float kp, ki;              // duty per volt, duty per volt-second (trimming the feed-forward)
    // state
    hv_state_t state;
    char fault[3];             // two-letter code, "" if none
    float target;              // requested (V)
    float sp;                  // ramping set-point (V)
    float integ;               // integral term (duty, +-0.3)
    float duty;                // output, 0..HV_DUTY_MAX
    // trip timers (s)
    float t_ov, t_oc, t_nr, t_pg, t_sn, t_st;
    float t_off;               // since the supply was last driven, up to HV_BLEED_S (judging V_MON at a start)
    // spark detection: the last 10 ms of readings at 1 kHz
    float vring[10];
    int vpos;
    float spark_t[HV_SPARK_LOG];   // times of recent sparks (s)
    int nspark;
    bool fault_new;            // set when a fault trips; the caller reports it and clears this
} hvctl_t;

void hvctl_init(hvctl_t *h);

// A new target from the ESP32 or the console. Returns NULL if accepted, else the fault code
// it was refused with ("PG", "SN", "MN"). Target 0 turns the supply off and clears a fault.
// A non-zero target while in a fault is refused with the fault's own code.
// Starting from off, the monitor lines must look right (board.h): if not, it trips "MN".
const char *hvctl_set_target(hvctl_t *h, float target_v, const hv_meas_t *m);

// One control step. dt in s, now in s.
void hvctl_step(hvctl_t *h, const hv_meas_t *m, float dt, float now);

// Whether HV_EN should be driven high.
static inline bool hvctl_enabled(const hvctl_t *h) { return h->state == HV_RAMP || h->state == HV_ON; }

// Sparks in the last 60 s at time now.
int hvctl_sparks(const hvctl_t *h, float now);

const char *hvctl_state_name(hv_state_t s);
