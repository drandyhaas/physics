#include "hvctl.h"

#include <string.h>

#include "board.h"

// Loop gains. The plant: the HV board's buck makes VBUS = 3.0 V x duty (filtered, ~10 ms), and the
// ladder gives ~6.6 kV per volt of VBUS into the 1 GOhm divider (board.h), settling in ~0.1-0.3 s
// (the ladder, and the 10 MOhm filter with the plane's 4.0 nF). A feed-forward term puts the duty
// where the model says the set-point needs it; the PI trims the model's error, closing at
// ~0.4 rad/s: slow and safe, and the 100 V/s ramp is slower still. Tune on the first unit
// (console "K <kp> <ki>").
#define KP_DEFAULT 2.0e-5f
#define KI_DEFAULT 4.0e-5f
#define INTEG_LIM  0.3f             // the PI's share of the duty, either way

#define DIV_TOTAL_OHM (DIV_TOP_OHM + DIV_BOT_OHM)

static void trip(hvctl_t *h, const char *code) {
    if (h->state == HV_FAULT) return;
    h->state = HV_FAULT;
    h->fault[0] = code[0];
    h->fault[1] = code[1];
    h->fault[2] = 0;
    h->duty = 0;
    h->integ = 0;
    h->sp = 0;
    h->fault_new = true;
}

void hvctl_init(hvctl_t *h) {
    memset(h, 0, sizeof *h);
    h->kp = KP_DEFAULT;
    h->ki = KI_DEFAULT;
    h->state = HV_OFF;
    h->t_off = HV_BLEED_S;            // V_MON is judged at the first start
}

static bool supply_ok(const hv_meas_t *m) { return m->v12 >= V12_MIN_V; }

// With the gate off, I_MON reads near full scale and V_MON near 0 (board.h). An open V_MON or I_MON
// floats instead, and a floating V_MON would blind both the loop and the NR trip. V_MON is let off
// while the plane may still be charged from the last run (a start then ramps from what is on it).
static bool monitors_ok(const hvctl_t *h, const hv_meas_t *m) {
    if (m->i > (1.0f - IMON_IDLE_MIN) * ADC_VREF / I_MON_OHM) return false;
    return h->t_off < HV_BLEED_S || m->v <= HV_IDLE_MAX_V;
}

const char *hvctl_set_target(hvctl_t *h, float target, const hv_meas_t *m) {
    if (target <= 0) {
        h->target = 0;
        h->sp = 0;
        h->duty = 0;
        h->integ = 0;
        h->state = HV_OFF;
        h->fault[0] = 0;
        h->t_ov = h->t_oc = h->t_nr = h->t_pg = h->t_sn = h->t_st = 0;
        return 0;
    }
    if (h->state == HV_FAULT) return h->fault;
    if (target > HV_MAX_TARGET_V) target = HV_MAX_TARGET_V;
    if (!supply_ok(m)) return "PG";
    if (!m->gap_ok) return "SN";
    if (h->state == HV_OFF) {
        if (!monitors_ok(h, m)) {
            trip(h, "MN");
            return h->fault;
        }
        // start the ramp from whatever is still on the plane
        h->sp = m->v > 0 ? (m->v < target ? m->v : target) : 0;
        h->integ = 0;
        h->t_nr = h->t_st = 0;
    }
    h->target = target;
    if (h->sp > target) h->sp = target;   // down at once
    h->state = h->sp < target - 1.0f ? HV_RAMP : HV_ON;
    return 0;
}

int hvctl_sparks(const hvctl_t *h, float now) {
    int n = 0;
    for (int k = 0; k < h->nspark && k < HV_SPARK_LOG; k++)
        if (now - h->spark_t[k] < 60.0f) n++;
    return n;
}

void hvctl_step(hvctl_t *h, const hv_meas_t *m, float dt, float now) {
    // spark detection: keep the last 10 ms of readings; count a drop only while driving
    float v10 = h->vring[h->vpos];          // the reading 10 ms ago
    h->vring[h->vpos] = m->v;
    h->vpos = (h->vpos + 1) % 10;
    if (v10 > 1000.0f && m->v < v10 * (1.0f - HV_SPARK_DROP) && hvctl_enabled(h)) {
        h->spark_t[h->nspark % HV_SPARK_LOG] = now;
        h->nspark++;
        for (int k = 0; k < 10; k++) h->vring[k] = m->v;   // count each drop once
        if (hvctl_sparks(h, now) > HV_SPARK_MAX) trip(h, "SP");
    }

    if (!hvctl_enabled(h)) {
        if (h->t_off < HV_BLEED_S) h->t_off += dt;   // the divider bleeding the plane down
        h->duty = 0;
        return;
    }
    h->t_off = 0;

    // over-voltage: above HV_OV_TRIP_V for 50 ms
    h->t_ov = m->v > HV_OV_TRIP_V ? h->t_ov + dt : 0;
    if (h->t_ov >= 0.05f) { trip(h, "OV"); return; }
    // leakage: ladder current beyond what the divider draws, for 0.5 s
    float i_div = m->v / DIV_TOTAL_OHM;
    h->t_oc = (m->i - i_div) > HV_LEAK_TRIP_A ? h->t_oc + dt : 0;
    if (h->t_oc >= 0.5f) { trip(h, "OC"); return; }
    // no response: the set-point past the oscillator's start and the HV still under the floor for 3 s
    h->t_nr = (h->sp > HV_NR_ARM_V && m->v < HV_NR_MIN_V) ? h->t_nr + dt : 0;
    if (h->t_nr >= HV_NR_TIME_S) { trip(h, "NR"); return; }
    // stall: the drive at its maximum and the HV still well under the set-point, for 5 s
    h->t_st = (h->duty >= 0.98f * HV_DUTY_MAX && m->v < h->sp - HV_STALL_V) ? h->t_st + dt : 0;
    if (h->t_st >= HV_STALL_S) { trip(h, "DS"); return; }
    // supply lost for 100 ms
    h->t_pg = supply_ok(m) ? 0 : h->t_pg + dt;
    if (h->t_pg >= 0.1f) { trip(h, "PG"); return; }
    // gap sensor gone for 10 s
    h->t_sn = m->gap_ok ? 0 : h->t_sn + dt;
    if (h->t_sn >= 10.0f) { trip(h, "SN"); return; }

    // ramp the set-point up at <= 100 V/s
    if (h->sp < h->target) {
        h->sp += HV_RAMP_V_PER_S * dt;
        if (h->sp >= h->target) h->sp = h->target;
    }
    h->state = h->sp < h->target - 1.0f ? HV_RAMP : HV_ON;

    // Feed-forward from the set-point, and a PI with a clamped (anti-windup) integral to trim it. The
    // integral waits while the HV board's oscillator hasn't started (no output yet, the set-point under
    // its start): wound up there, it would throw the output well past the ramp when it does start.
    float e = h->sp - m->v;
    if (m->v >= HV_NR_MIN_V || h->sp >= HV_NR_ARM_V) h->integ += h->ki * e * dt;
    if (h->integ < -INTEG_LIM) h->integ = -INTEG_LIM;
    if (h->integ > INTEG_LIM) h->integ = INTEG_LIM;
    float d = h->sp / HV_FF_V_PER_DUTY + h->kp * e + h->integ;
    if (d < 0) d = 0;
    if (d > HV_DUTY_MAX) d = HV_DUTY_MAX;
    h->duty = d;
}

const char *hvctl_state_name(hv_state_t s) {
    switch (s) {
    case HV_OFF: return "off";
    case HV_RAMP: return "ramp";
    case HV_ON: return "on";
    default: return "fault";
    }
}
