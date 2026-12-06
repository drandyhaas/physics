// Host tests for the RP2040 firmware's pure modules:  make -C firmware/rp2040/test
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "../src/bme280_comp.h"
#include "../src/chanmap.h"
#include "../src/evbuild.h"
#include "../src/hvctl.h"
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
    // an idle snapshot: every input high
    CHECK(snap_active(snap_join(0xFFFFFF, 0xFFFFFF)) == 0);
    // the first bit the PIO reads (bit 23 of w0) is input 47, a spare; the last (bit 0 of w1) is input 0
    CHECK(snap_active(snap_join(0xFFFFFF, 0xFFFFFE)) == 1);          // input 0 low = X00
    CHECK(snap_active(snap_join(0x7FFFFF, 0xFFFFFF)) == 0);          // input 47 is a spare
    CHECK(snap_active(snap_join(0xFFFFFB, 0xFFFFFF)) == (1ull << 26)); // input 26
    // LED levels: all off = rows high, columns low
    CHECK(led_levels(0, 0) == (((1ull << NY) - 1) << 24));
    uint64_t l = led_levels(1u << 3, 1u << 5);   // X03 on, Y05 on
    CHECK(((l >> 3) & 1) == 1 && ((l >> (24 + 5)) & 1) == 0 && ((l >> (24 + 4)) & 1) == 1);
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

// Bosch's worked example (BMP280 datasheet 3.12; the BME280 uses the same T and P formulas).
static void test_bme280(void) {
    bme280_calib_t c = {.T1 = 27504, .T2 = 26435, .T3 = -1000, .P1 = 36477, .P2 = -10685, .P3 = 3024,
                        .P4 = 2855, .P5 = 140, .P6 = -7, .P7 = 15500, .P8 = -14600, .P9 = 6000};
    int32_t tf;
    int32_t t = bme280_temp(&c, 519888, &tf);
    CHECK(tf == 128422);
    CHECK(t == 2508);
    uint32_t p = bme280_press(&c, 415148, tf);
    CHECK(fabs(p / 256.0 - 100653.27) < 0.05);   // the integer formula gives 100653.254 Pa
    // calibration parsing: H4/H5 share register 0xE5
    uint8_t a[26] = {0}, b[7] = {0x6A, 0x01, 0x00, 0x13, 0x25, 0x03, 0x1E};
    bme280_calib_t d;
    bme280_parse_calib(a, b, &d);
    CHECK(d.H2 == 362 && d.H3 == 0 && d.H4 == (0x13 << 4 | 0x5) && d.H5 == (0x03 << 4 | 0x2) && d.H6 == 30);
}

static hv_meas_t meas(float v) {
    hv_meas_t m = {.v = v, .i = v / (67 * 15e6f + 220.1e3f), .vbus = 12.0f, .pg = true, .gap_ok = true};
    return m;
}

// A crude plant: output relaxes towards 39 kV x duty with a 0.7 s time constant.
static void test_hvctl(void) {
    hvctl_t h;
    hvctl_init(&h);
    hv_meas_t m = meas(0);
    m.pg = false;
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
        v += (39000.0f * h.duty - v) * dt / 0.7f;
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
    // down at once
    m = meas(v);
    hvctl_set_target(&h, 9000, &m);
    CHECK(h.sp == 9000);
    // no response: plant dead (interlock open)
    hvctl_init(&h);
    m = meas(0);
    hvctl_set_target(&h, 10000, &m);
    for (t = 0; t < 20 && h.state != HV_FAULT; t += dt) hvctl_step(&h, &m, dt, t);
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "NR") == 0 && h.duty == 0 && h.fault_new);
    CHECK(hvctl_set_target(&h, 10000, &m) != 0);          // refused while in a fault
    CHECK(hvctl_set_target(&h, 0, &m) == 0 && h.state == HV_OFF);
    // over-voltage
    hvctl_init(&h);
    m = meas(5000);
    hvctl_set_target(&h, 12000, &m);
    m = meas(12900);
    for (t = 0; t < 0.2f && h.state != HV_FAULT; t += dt) hvctl_step(&h, &m, dt, t);
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "OV") == 0 && t < 0.06f);
    // leakage
    hvctl_init(&h);
    m = meas(10000);
    hvctl_set_target(&h, 10000, &m);
    m.i += 10e-6f;
    for (t = 0; t < 2 && h.state != HV_FAULT; t += dt) hvctl_step(&h, &m, dt, t);
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "OC") == 0);
    // sparks: six 10 % drops within a minute
    hvctl_init(&h);
    m = meas(10000);
    hvctl_set_target(&h, 10000, &m);
    t = 0;
    for (int s = 0; s < 6 && h.state != HV_FAULT; s++) {
        for (int k = 0; k < 2000; k++, t += dt) { m = meas(10000); hvctl_step(&h, &m, dt, t); }
        m = meas(9000);
        for (int k = 0; k < 20; k++, t += dt) hvctl_step(&h, &m, dt, t);
    }
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "SP") == 0);
    // charger drops to 5 V while on
    hvctl_init(&h);
    m = meas(10000);
    hvctl_set_target(&h, 10000, &m);
    m.vbus = 5.0f;
    for (t = 0; t < 1 && h.state != HV_FAULT; t += dt) hvctl_step(&h, &m, dt, t);
    CHECK(h.state == HV_FAULT && strcmp(h.fault, "PG") == 0);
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

int main(void) {
    test_chanmap();
    test_evbuild();
    test_proto();
    test_bme280();
    test_hvctl();
    printf(fails ? "%d FAILED\n" : "all passed\n", fails);
    return fails != 0;
}
