// Host tests for the RP2040 firmware's pure modules:  make -C firmware/rp2040/test
#include <math.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

#include "../src/lps22hh.h"
#include "../src/chanmap.h"
#include "../src/evbuild.h"
#include "../src/hvctl.h"
#include "../src/ina226.h"
#include "../src/ledpat.h"
#include "../src/link.h"
#include "../src/proto.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); fails++; } } while (0)

// The band order the schematic generator uses (readout_sch.channels()), rebuilt here.
static void band_names(char names[NCH][4]) {
    int n = 0;
    for (int k = 0; k < NX; k++) {
        sprintf(names[n++], "X%02d", k);
        if (k < NY) sprintf(names[n++], "Y%02d", NY - 1 - k);
    }
}

static int atoi_like(const char *s) { return (s[0] - '0') * 10 + (s[1] - '0'); }

// The 48 bits the PIO clocks out with the inputs in `low` pulled low (firing) and the rest high.
static uint64_t snap48(uint64_t low) {
    uint64_t inputs = ((1ull << SR_BITS) - 1) & ~low;
    return inputs << (SR_READ_BITS - SR_BITS);
}

static void test_chanmap(void) {
    char names[NCH][4];
    band_names(names);
    for (int i = 0; i < NCH; i++) {
        char b[4];
        band_name(i, b);
        CHECK(strcmp(b, names[i]) == 0);
        uint32_t x, y;
        band_to_xy(1ull << i, &x, &y);
        int strip = atoi_like(names[i] + 1);
        if (names[i][0] == 'X') CHECK(x == (1u << strip) && y == 0);
        else CHECK(y == (1u << strip) && x == 0);
    }
    // a snapshot as the PIO reads it: SR_READ_BITS bits, MSB first; input k is bit k + (SR_READ_BITS - SR_BITS)
    // (on the Mini's two registers the 32 bits after the chain's 16 read 0: its serial input is grounded)
    #define SNAP(low) snap_join((uint32_t)(snap48(low) >> 24), (uint32_t)(snap48(low) & 0xFFFFFFu))
    CHECK(snap_active(SNAP(0)) == 0);                                  // idle: every input high
    CHECK(snap_active(SNAP(1ull)) == 1);                               // input 0 low = band channel 0, X00
    const int top = SR_BITS - 1;                                       // the first bit the PIO reads
    CHECK(snap_active(SNAP(1ull << top)) == (top < NCH ? 1ull << top : 0));   // a spare where the chain has one
    const int mid = NCH / 2 + 4;
    CHECK(snap_active(SNAP(1ull << mid)) == (1ull << mid));
    // LED levels: all off = rows high, columns low
    CHECK(led_levels(0, 0) == (((1ull << NY) - 1) << LED_ROW0));
    uint64_t l = led_levels(1u << 3, 1u << 5);   // X03 on, Y05 on
    CHECK(((l >> 3) & 1) == 1 && ((l >> (LED_ROW0 + 5)) & 1) == 0 && ((l >> (LED_ROW0 + 4)) & 1) == 1);
    CHECK(LED_ROW0 >= NX && LED_ROW0 + NY <= LED_BITS && NCH <= SR_BITS);
}

static void test_proto(void) {
    char out[64];
    CHECK(proto_frame(out, sizeof out, "Q") == 5 && strcmp(out, "Q*51\n") == 0);
    proto_msg_t m;
    CHECK(proto_parse("Q*51", true, &m) && m.letter == 'Q' && m.nfields == 0);
    CHECK(!proto_parse("Q*52", true, &m));
    CHECK(!proto_parse("Q", true, &m));
    CHECK(proto_parse("Q", false, &m));
    proto_frame(out, sizeof out, "L 3fffff 1 50 250");
    out[strlen(out) - 1] = 0;
    CHECK(proto_parse(out, true, &m) && m.letter == 'L' && m.nfields == 4);
    uint32_t x;
    uint64_t hold;
    CHECK(proto_hex32(&m, 0, &x) && x == 0x3fffff);
    CHECK(proto_u64(&m, 2, &hold) && hold == 50);
    CHECK(!proto_hex32(&m, 9, &x));
    CHECK(proto_parse("espflash", false, &m) && m.letter == 0 && m.nfields == 1 && strcmp(m.field[0], "espflash") == 0);
    CHECK(proto_parse("V 10500\r", false, &m) && m.letter == 'V');
    float v;
    CHECK(proto_f(&m, 0, &v) && v == 10500.0f);
    CHECK(!proto_parse("\xF0\x13garbage*ZZ", true, &m));
}

// The LPS22HH's output registers: 1013.25 hPa and 25.00 degC, then 256 hPa and -5.50 degC (TEMP_OUT is signed).
static void test_lps22hh(void) {
    uint8_t d[5] = {0x00, 0x54, 0x3F, 0xC4, 0x09};   // 1013.25 x 4096 = 0x3F5400; 2500 = 0x09C4
    int32_t pa, c;
    lps22hh_convert(d, &pa, &c);
    CHECK(pa == 101325 && c == 2500);
    uint8_t e[5] = {0x00, 0x00, 0x10, 0xDA, 0xFD};   // 0x100000 = 256 hPa; -550 = 0xFDDA
    lps22hh_convert(e, &pa, &c);
    CHECK(pa == 25600 && c == -550);
}

static hv_meas_t meas(float v) {
    hv_meas_t m = {.v = v, .i = v / (67 * 15e6f + 180.1e3f), .v12 = 11.9f, .gap_ok = true};
    return m;
}

// The supply off, its plane at v (bleeding down through the divider, not through the ladder: I_MON idle).
static hv_meas_t meas_off(float v) {
    hv_meas_t m = meas(0);
    m.v = v;
    return m;
}

// A crude plant (the ngspice runs, kicad/gen/hv_sim): VBUS = 3.0 V x duty; the oscillator runs from
// VBUS = 0.5 V up and gives ~6.6 kV per volt of VBUS less ~0.3 kV; the output settles in 0.3 s.
// gain and start scale it, for a unit unlike the model.
static float plant_v(float duty, float gain, float start) {
    float vbus = 3.0f * duty;
    return vbus < start ? 0.0f : fmaxf(0.0f, gain * (6600.0f * vbus - 300.0f));
}

// Ramp to `target` on a plant of this gain and start, for `secs`: the final voltage, the highest, and the
// most the output ran ahead of the ramping set-point. Here the oscillator, once started, runs on down to
// 60 % of its starting VBUS, as a real one does.
static float ramp_run(hvctl_t *h, float target, float gain, float start, float secs, float *vmax, float *ahead) {
    hv_meas_t m = meas(0);
    hvctl_init(h);
    CHECK(hvctl_set_target(h, target, &m) == 0);
    float v = 0, t = 0, dt = 1e-3f;
    int running = 0;
    *vmax = *ahead = 0;
    for (; t < secs; t += dt) {
        m = meas(v);
        hvctl_step(h, &m, dt, t);
        float vbus = 3.0f * h->duty;
        if (vbus >= start) running = 1;
        if (vbus < 0.6f * start) running = 0;
        v += ((running ? plant_v(h->duty, gain, 0) : 0) - v) * dt / 0.3f;
        if (v > *vmax) *vmax = v;
        if (v - h->sp > *ahead) *ahead = v - h->sp;
    }
    return v;
}

static void test_hvctl(void) {
    hvctl_t h;
    hvctl_init(&h);
    hv_meas_t m = meas(0);
    m.v12 = 4.6f;                          // the boost not running: 5 V through its diode
    CHECK(strcmp(hvctl_set_target(&h, 10000, &m), "PG") == 0);
    m = meas(0);
    m.gap_ok = false;
    CHECK(strcmp(hvctl_set_target(&h, 10000, &m), "SN") == 0);
    m = meas(0);
    CHECK(hvctl_set_target(&h, 10000, &m) == 0 && h.state == HV_RAMP);
    float v = 0, t = 0, dt = 1e-3f, max_rate = 0, vmax = 0;
    float v_prev_sp = 0;
    for (int k = 0; k < 200000; k++) {     // 200 s
        m = meas(v);
        hvctl_step(&h, &m, dt, t);
        v += (plant_v(h.duty, 1, 0.5f) - v) * dt / 0.3f;
        t += dt;
        float rate = (h.sp - v_prev_sp) / dt;
        if (rate > max_rate) max_rate = rate;
        v_prev_sp = h.sp;
        if (v > vmax) vmax = v;
    }
    CHECK(h.state == HV_ON);
    CHECK(fabsf(v - 10000) < 20);
    CHECK(max_rate <= 100.5f);
    CHECK(vmax < 10300);          // overshoot under 3 %
    printf("  hvctl: settled at %.0f V, overshoot to %.0f V, duty %.3f\n", v, vmax, h.duty);
    // A unit unlike the model (gain 0.8-1.2, its oscillator starting at VBUS 0.4-0.8 V): it still settles,
    // never overshoots, and follows the ramp without running far ahead of it when the oscillator starts.
    {
        hvctl_t g;
        const float gains[] = {0.8f, 1.0f, 1.2f}, starts[] = {0.4f, 0.5f, 0.8f};
        float worst_ahead = 0, worst_over = 0;
        for (int i = 0; i < 3; i++)
            for (int j = 0; j < 3; j++) {
                float top, ahead;
                float end = ramp_run(&g, 12000, gains[i], starts[j], 200, &top, &ahead);
                CHECK(g.state == HV_ON && fabsf(end - 12000) < 20);
                CHECK(top < 12000 * 1.03f);
                if (ahead > worst_ahead) worst_ahead = ahead;
                if (top - 12000 > worst_over) worst_over = top - 12000;
            }
        CHECK(worst_ahead < 1000);
        printf("  hvctl: gain 0.8-1.2, start 0.4-0.8 V: overshoot %.0f V, ahead of the ramp by %.0f V at most\n",
               worst_over, worst_ahead);
    }
    // down at once
    m = meas(v);
    hvctl_set_target(&h, 9000, &m);
    CHECK(h.sp == 9000);
    // no response: plant dead (header unplugged); judged once the set-point is past the oscillator's start
    hvctl_init(&h);
    m = meas(0);
    hvctl_set_target(&h, 10000, &m);
    for (t = 0; t < 60 && h.state != HV_FAULT; t += dt) hvctl_step(&h, &m, dt, t);
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "NR") == 0 && h.duty == 0 && h.fault_new);
    CHECK(t > HV_NR_ARM_V / HV_RAMP_V_PER_S && t < HV_NR_ARM_V / HV_RAMP_V_PER_S + HV_NR_TIME_S + 0.1f);
    // stall: the oscillator locked in its fast mode, the HV stuck near 5 kV whatever the duty
    hvctl_init(&h);
    m = meas(0);
    hvctl_set_target(&h, 12000, &m);
    for (t = 0; t < 200 && h.state != HV_FAULT; t += dt) { m = meas(t < 50 ? 100.0f * t : 5000.0f); hvctl_step(&h, &m, dt, t); }
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "DS") == 0 && h.duty == 0);
    CHECK(hvctl_set_target(&h, 10000, &m) != 0);          // refused while in a fault
    CHECK(hvctl_set_target(&h, 0, &m) == 0 && h.state == HV_OFF);
    // over-voltage
    hvctl_init(&h);
    m = meas(0);
    CHECK(hvctl_set_target(&h, 12000, &m) == 0);
    m = meas(14700);
    for (t = 0; t < 0.2f && h.state != HV_FAULT; t += dt) hvctl_step(&h, &m, dt, t);
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "OV") == 0 && t < 0.06f);
    // leakage
    hvctl_init(&h);
    m = meas(0);
    CHECK(hvctl_set_target(&h, 10000, &m) == 0);
    m = meas(10000);
    m.i += 10e-6f;
    for (t = 0; t < 2 && h.state != HV_FAULT; t += dt) hvctl_step(&h, &m, dt, t);
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "OC") == 0);
    // sparks: six 10 % drops within a minute
    hvctl_init(&h);
    m = meas(0);
    CHECK(hvctl_set_target(&h, 10000, &m) == 0);
    t = 0;
    for (int s = 0; s < 6 && h.state != HV_FAULT; s++) {
        for (int k = 0; k < 2000; k++, t += dt) { m = meas(10000); hvctl_step(&h, &m, dt, t); }
        m = meas(9000);
        for (int k = 0; k < 20; k++, t += dt) hvctl_step(&h, &m, dt, t);
    }
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "SP") == 0);
    // the 12 V rail sags while on
    hvctl_init(&h);
    m = meas(0);
    CHECK(hvctl_set_target(&h, 10000, &m) == 0);
    m = meas(10000);
    m.v12 = 9.0f;
    for (t = 0; t < 1 && h.state != HV_FAULT; t += dt) hvctl_step(&h, &m, dt, t);
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "PG") == 0);
    // the limits: targets clamp to HV_MAX_TARGET_V, which leaves the OV trip 300 V above it
    hvctl_init(&h);
    m = meas(0);
    CHECK(hvctl_set_target(&h, 20000, &m) == 0 && h.target == HV_MAX_TARGET_V);
    CHECK(HV_OV_TRIP_V - HV_MAX_TARGET_V >= 300 && HV_OV_TRIP_V * 1.025f < 14930);
}

// A refusal with this code (NULL = accepted).
static int refused(const char *r, const char *code) { return r && strcmp(r, code) == 0; }

// The monitor lines before a start (fault MN).
static void test_hvctl_monitors(void) {
    hvctl_t h;
    hvctl_init(&h);
    float t = 0, dt = 1e-3f;
    // I_MON under 90 % of full scale with the gate off (its pin open, or no +3V3 on the HV board)
    hv_meas_t m = meas(0);
    m.i = 5e-6f;                            // I_MON at 85 %
    CHECK(refused(hvctl_set_target(&h, 10000, &m), "MN"));
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "MN") == 0 && h.fault_new && h.duty == 0 && !hvctl_enabled(&h));
    m = meas(0);
    CHECK(refused(hvctl_set_target(&h, 10000, &m), "MN"));   // refused until V 0
    CHECK(hvctl_set_target(&h, 0, &m) == 0 && h.state == HV_OFF);
    CHECK(hvctl_set_target(&h, 10000, &m) == 0 && h.state == HV_RAMP);
    // V_MON floating high since the start-up: refused
    hvctl_init(&h);
    m = meas_off(900);
    CHECK(refused(hvctl_set_target(&h, 10000, &m), "MN") && h.state == HV_FAULT);
    m = meas_off(150);                      // under 200 V: fine
    hvctl_set_target(&h, 0, &m);
    CHECK(hvctl_set_target(&h, 10000, &m) == 0);
    // Off for a few seconds after running, the plane may still be charged: the ramp starts from it.
    for (int k = 0; k < 100; k++, t += dt) { m = meas(1000); hvctl_step(&h, &m, dt, t); }
    m = meas_off(3000);
    hvctl_set_target(&h, 0, &m);
    for (int k = 0; k < 5000; k++, t += dt) hvctl_step(&h, &m, dt, t);
    CHECK(hvctl_set_target(&h, 10000, &m) == 0 && h.state == HV_RAMP && h.sp == 3000);
    // Once it has had HV_BLEED_S to bleed down, V_MON must read near 0 again.
    hvctl_set_target(&h, 0, &m);
    for (int k = 0; k < 31000; k++, t += dt) hvctl_step(&h, &m, dt, t);
    CHECK(refused(hvctl_set_target(&h, 10000, &m), "MN"));
}

// The LED grid's patterns: OR-ed for hits, one at a time for the fill gauge.
static void test_ledpat(void) {
    ledpat_t t;
    uint32_t x, y;
    ledpat_clear(&t);
    // the gauge: a bar (inner columns, rows 0-9) and the band markers (edge columns, rows 9-13)
    const uint32_t bx = 0x049248, by = 0x3FF, ex = 0x200001, ey = 0x3E00;
    ledpat_add(&t, bx, by, 2500, 0, 1000);
    ledpat_add(&t, ex, ey, 2500, 0, 1000);
    int nb = 0, ne = 0, other = 0, switches = 0;
    uint32_t last = 0;
    for (uint32_t now = 1000; now < 1400; now++) {
        ledpat_lines(&t, true, now, &x, &y);
        if (x == bx && y == by) nb++;
        else if (x == ex && y == ey) ne++;
        else other++;
        if (now > 1000 && x != last) switches++;
        last = x;
    }
    CHECK(other == 0);                      // every moment shows exactly one of them
    CHECK(nb == 200 && ne == 200);          // in equal turns
    CHECK(switches == 99);                  // of LEDPAT_SLOT_MS each
    // OR-ed (modes a and c): both at once
    ledpat_lines(&t, false, 1400, &x, &y);
    CHECK(x == (bx | ex) && y == (by | ey));
    // a flashing pattern gives up its turns while it is dark; the other then has the grid to itself
    ledpat_clear(&t);
    ledpat_add(&t, bx, by, 0, 0, 0);
    ledpat_add(&t, ex, ey, 0, 250, 0);
    nb = ne = 0;
    for (uint32_t now = 250; now < 500; now++) {   // the flashing one's dark half
        ledpat_lines(&t, true, now, &x, &y);
        nb += x == bx && y == by;
    }
    CHECK(nb == 250);
    for (uint32_t now = 500; now < 750; now++) {   // its lit half: turns again
        ledpat_lines(&t, true, now, &x, &y);
        ne += x == ex && y == ey;
    }
    CHECK(ne >= 120 && ne <= 130);
    // expiry, and nothing left
    ledpat_clear(&t);
    ledpat_add(&t, bx, by, 50, 0, 0);
    ledpat_lines(&t, true, 49, &x, &y);
    CHECK(x == bx && y == by);
    ledpat_lines(&t, true, 50, &x, &y);
    CHECK(x == 0 && y == 0 && !t.p[0].used);
    // a 17th pattern replaces the oldest
    ledpat_clear(&t);
    for (uint32_t k = 0; k < LEDPAT_N + 1; k++) ledpat_add(&t, 1u << k, 1, 0, 0, k);
    ledpat_lines(&t, false, 100, &x, &y);
    CHECK(x == (((1u << (LEDPAT_N + 1)) - 1) & ~1u));
}

// Band index of X strip k and of Y strip m (band order: X00, Y20, X01, Y19, ...).
static uint64_t bx(int k) { return 1ull << (2 * k); }
static uint64_t by(int m) { return 1ull << (2 * (NY - 1 - m) + 1); }

// Feed snapshots 10 us apart, then idle ones until the event closes; returns how many events closed.
static int feed(const uint64_t *snaps, int n, hit_event_t *ev) {
    evbuild_t b = {0};
    int got = 0;
    hit_event_t e;
    for (int i = 0; i < n + 1; i++) {
        if (evbuild_step(&b, i < n ? snaps[i] : 0, 1000 + 10 * (uint64_t)i, &e)) ev[got++] = e;
    }
    return got;
}

static void test_evbuild(void) {
    uint64_t all_y = 0;
    for (int m = 0; m < NY; m++) all_y |= by(m);
    hit_event_t ev[4];

    // a plain hit: X05 and Y10 for 3 snapshots
    uint64_t s1[] = {bx(5) | by(10), bx(5) | by(10), bx(5)};
    CHECK(feed(s1, 3, ev) == 1);
    CHECK(ev[0].band == (bx(5) | by(10)) && ev[0].xtalk == 0 && ev[0].nsnap == 3 && ev[0].t_us == 1000);

    // a big X05 hit: its first snapshot also fires every Y strip (crosstalk), the real Y10 stays on
    uint64_t s2[] = {bx(5) | all_y, bx(5) | by(10), bx(5)};
    CHECK(feed(s2, 3, ev) == 1);
    CHECK(ev[0].band == (bx(5) | by(10)) && ev[0].xtalk == (all_y & ~by(10)));

    // the same, but Y10 lasted only the flooded snapshot: Y can't be told apart, so all of it is kept
    uint64_t s3[] = {bx(5) | all_y, bx(5), bx(5)};
    CHECK(feed(s3, 3, ev) == 1);
    CHECK(ev[0].band == (bx(5) | all_y) && ev[0].xtalk == 0);

    // a one-snapshot hit with a small cluster: kept whole
    uint64_t s4[] = {bx(4) | bx(5) | bx(6) | by(9) | by(10)};
    CHECK(feed(s4, 1, ev) == 1);
    CHECK(ev[0].band == s4[0] && ev[0].nsnap == 1);

    // a flood that lasts two snapshots is kept (the limit of this test)
    uint64_t s5[] = {bx(5) | all_y, bx(5) | all_y};
    CHECK(feed(s5, 2, ev) == 1);
    CHECK(ev[0].band == (bx(5) | all_y));

    // a channel on for 10 snapshots: closed after EV_MAX_SNAPS, then a second event
    uint64_t s6[10];
    for (int i = 0; i < 10; i++) s6[i] = bx(0);
    CHECK(feed(s6, 10, ev) == 2);
    CHECK(ev[0].nsnap == EV_MAX_SNAPS && ev[1].nsnap == 10 - EV_MAX_SNAPS && ev[1].t_us == 1000 + 10 * EV_MAX_SNAPS);

    // idle snapshots alone make no event
    uint64_t s7[] = {0, 0};
    CHECK(feed(s7, 2, ev) == 0);
}

// ---------------------------------------------------------------- the chain link (link.c)

// INA226 on the input: 10 mOhm shunt, register values as the datasheet scales them
static void test_ina226(void) {
    CHECK(INA226_CONFIG == 0x4D27);                 // AVG 512, 1.1 ms bus and shunt, continuous both
    CHECK(ina226_ma(0) == 0);
    CHECK(ina226_ma(4) == 1);                       // 4 x 2.5 uV = 10 uV over 10 mOhm = 1 mA
    CHECK(ina226_ma(10400) == 2600);                // 26 mV: 2.6 A, the first of four panels
    CHECK(ina226_ma(32767) == 8191);                // full scale, 81.9 mV
    CHECK(ina226_ma((uint16_t)-400) == -100);       // current back out of the input reads negative
    CHECK(ina226_mv(4000) == 5000);                 // 4000 x 1.25 mV
    CHECK(ina226_mv(3464) == 4330);
}

static void test_link_clock(void) {
    link_clock_t c;
    memset(&c, 0, sizeof c);
    // chain = local * (1 + 100 ppm) + 1e6, read with +-1 us of noise
    srand(7);
    uint64_t t = 5000000;
    for (int k = 0; k < LINK_CLK_PAIRS; k++, t += 100000) {
        double chain = (double)t * (1 + 100e-6) + 1e6 + (rand() % 3 - 1);
        CHECK(link_clock_add(&c, t, (uint64_t)chain));
    }
    double want = (double)t * 100e-6 + 1e6;   // chain - local at the next t
    CHECK(fabs((double)link_clock_offset(&c, t) - want) <= 1.5);
    CHECK(fabs(c.slope - 100e-6) < 5e-6);
    // one Y far off the line is dropped; the fit stands
    int64_t before = link_clock_offset(&c, t);
    CHECK(!link_clock_add(&c, t, t + (uint64_t)before + 500));
    CHECK(link_clock_offset(&c, t) == before && c.outliers == 1);
    CHECK(link_clock_add(&c, t, t + (uint64_t)before));          // a good one clears the run
    // two in a row: the clock jumped (a new head), so the fit starts again from the second
    t += 100000;
    CHECK(!link_clock_add(&c, t, t + 7000000));
    t += 100000;
    CHECK(link_clock_add(&c, t, t + 7000000) && c.n == 1 && c.resets == 1);
    CHECK(link_clock_offset(&c, t + 50000) == 7000000);
}

// A simulated chain: NP panels, each with its own drifting clock, panel i's OUT plugged into panel
// i+1's IN. Lines are handed over whole, stamped with the times their bytes would take on the wire.
#define NP 3
typedef struct { double ppm, off; } sclock_t;
static link_t P[NP];
static sclock_t C[NP];
static bool plugged[NP];                       // plugged[i]: P[i] OUT -> P[i+1] IN
static int deliv[NP][NP];                      // [at][from]: N packets delivered to a panel's ESP32
static uint32_t maxturn;                       // the longest turn on the wire (us)

static uint64_t loc(int i, double T) { return (uint64_t)floor(T * (1 + C[i].ppm * 1e-6) + C[i].off); }
static double tru(int i, uint64_t l) { return ((double)l - C[i].off) / (1 + C[i].ppm * 1e-6); }

static void deliver(const char *buf, size_t n, double T0, int to, link_port_t port) {
    if ((uint32_t)(n * LINK_US_PER_BYTE) > maxturn) maxturn = (uint32_t)(n * LINK_US_PER_BYTE);
    size_t at = 0;
    while (at < n) {
        const char *nl = memchr(buf + at, '\n', n - at);
        if (!nl) break;
        size_t len = (size_t)(nl - (buf + at));
        char line[PROTO_MAX_LINE + 8];
        memcpy(line, buf + at, len);
        line[len] = 0;
        double ts = T0 + (double)at * LINK_US_PER_BYTE, te = ts + (double)(len + 1) * LINK_US_PER_BYTE;
        const char *d = link_rx(&P[to], port, line, loc(to, ts), loc(to, te));
        if (d) {
            unsigned unit;
            char hex[PROTO_MAX_LINE];
            if (sscanf(d, "N %x %s", &unit, hex) == 2 && !strncmp(hex, "c0de0", 5)) deliv[to][hex[5] - '0']++;
        }
        at += len + 1;
    }
}

static void sim_step(double T) {
    char buf[1024];
    for (int i = 0; i < NP; i++) {
        uint64_t now = loc(i, T);
        link_tick(&P[i], now);
        if (link_out_due(&P[i], now)) {
            uint64_t at;
            size_t n = link_out_turn(&P[i], now, buf, sizeof buf, &at);
            if (i + 1 < NP && plugged[i]) deliver(buf, n, at ? tru(i, at) : T, i + 1, LINK_IN);
        }
        if (link_in_due(&P[i], now)) {
            size_t n = link_in_turn(&P[i], now, buf, sizeof buf);
            if (i > 0 && plugged[i - 1]) deliver(buf, n, T, i - 1, LINK_OUT);
        }
    }
}

static double sim_run(double T, double until) {
    for (; T < until; T += 10) sim_step(T);
    return T;
}

// |chain time at panel i - the head's clock| at true time T
static double clk_err(int i, int head, double T) {
    uint64_t ct;
    if (!link_chain_time(&P[i], loc(i, T), &ct)) return 1e9;
    return fabs((double)ct - (double)loc(head, T));
}

static void test_link_chain(void) {
    C[0] = (sclock_t){0, 1000};
    C[1] = (sclock_t){+40, 5e6};
    C[2] = (sclock_t){-35, 123456789};
    for (int i = 0; i < NP; i++) {
        link_init(&P[i], (uint16_t)(0x1111 * (i + 1)));
        plugged[i] = true;
    }
    double T = sim_run(0, 4e6);
    CHECK(P[0].pos == 0 && P[1].pos == 1 && P[2].pos == 2);
    for (int i = 0; i < NP; i++) CHECK(link_panels(&P[i]) == NP);
    CHECK(!P[0].up && P[0].down && P[1].up && P[1].down && P[2].up && !P[2].down);
    // the chain clock: the head's own counter, to a couple of microseconds two hops down
    uint64_t ct;
    CHECK(link_chain_time(&P[0], 777, &ct) && ct == 777);
    printf("  link: clock error 1 hop %.1f us, 2 hops %.1f us; fit %.1f ppm (true -40); %lu syncs; longest turn %u us\n",
           clk_err(1, 0, T), clk_err(2, 0, T), P[1].clk.slope * 1e6, (unsigned long)P[1].syncs, maxturn);
    CHECK(clk_err(1, 0, T) <= 2.0);
    CHECK(clk_err(2, 0, T) <= 3.0);
    CHECK(fabs(P[1].clk.slope - (-40e-6)) < 3e-6);
    CHECK(P[1].turns_missed == 0 && P[2].turns_missed == 0 && P[1].rx_bad == 0 && P[0].rx_bad == 0);
    CHECK(maxturn <= LINK_DOWN_US);

    // packets from each panel's ESP32 reach every other panel once, and never come back
    CHECK(link_local(&P[0], "c0de00") && link_local(&P[1], "c0de01") && link_local(&P[2], "c0de02"));
    CHECK(!link_local(&P[0], "xyz"));
    T = sim_run(T, T + 200000);
    for (int a = 0; a < NP; a++)
        for (int f = 0; f < NP; f++) CHECK(deliv[a][f] == (a == f ? 0 : 1));

    // a long line waits for a turn with room for it: one turn carries at most LINK_DOWN_US of bytes
    char big[LINK_MAX_HEX + 1];
    memset(big, 'a', LINK_MAX_HEX);
    big[LINK_MAX_HEX] = 0;
    for (int k = 0; k < 6; k++) CHECK(link_local(&P[0], big));
    maxturn = 0;
    T = sim_run(T, T + 100000);
    CHECK(maxturn <= LINK_DOWN_US && P[0].q[LINK_OUT].n == 0 && P[0].q[LINK_OUT].dropped == 0);

    // unplug the head: panel 1 becomes the head, panel 2 follows its clock
    plugged[0] = false;
    T = sim_run(T, T + 1.5e6);
    CHECK(!P[1].up && P[1].pos == 0 && P[2].pos == 1);
    CHECK(link_panels(&P[0]) == 1 && link_panels(&P[1]) == 2 && link_panels(&P[2]) == 2);
    CHECK(!P[0].down);
    T = sim_run(T, T + 2.5e6);
    CHECK(clk_err(2, 1, T) <= 2.0 && P[2].clk.resets >= 1);
}

static void test_link_turns(void) {
    link_t l;
    link_init(&l, 0x2222);
    char line[64];
    proto_frame(line, sizeof line, "B 0 1111");
    line[strlen(line) - 1] = 0;
    uint64_t t0 = 1000000;
    link_rx(&l, LINK_IN, line, t0, t0 + 100);
    uint64_t bend = t0 + (strlen(line) + 1) * LINK_US_PER_BYTE;
    CHECK(l.up && l.pos == 1 && l.turn_owed && l.b_end_us == bend);
    CHECK(!link_in_due(&l, bend + LINK_GAP_US - 5));                 // the other driver is still turning off
    CHECK(link_in_due(&l, bend + LINK_GAP_US + 5));
    CHECK(!link_in_due(&l, bend + LINK_REACT_US + 5) && l.turns_missed == 1);   // too late: skipped
    // our own B (an OUT looped into our own IN) is ignored
    link_init(&l, 0x1111);
    link_rx(&l, LINK_IN, line, t0, t0);
    CHECK(!l.up);
    // a bad checksum is counted and ignored
    line[2] = '7';
    link_rx(&l, LINK_IN, line, t0, t0);
    CHECK(l.rx_bad == 1 && !l.up);
}

int main(void) {
    test_chanmap();
    test_evbuild();
    test_proto();
    test_lps22hh();
    test_hvctl();
    test_hvctl_monitors();
    test_ledpat();
    test_ina226();
    test_link_clock();
    test_link_chain();
    test_link_turns();
    printf(fails ? "%d FAILED\n" : "all passed\n", fails);
    return fails != 0;
}
