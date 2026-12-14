// Host tests for the ESP32-C3 firmware's pure logic.
//
//   cd firmware/esp32c3/test && ./run_tests.sh
//
// The controller tests drive mp::Controller with a simulated RP2040
// (FakeRp) that speaks the real line protocol: every command the
// controller sends is framed with its checksum and parsed back, and every
// line the fake sends is framed and goes through mp::parseLine.
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <deque>
#include <functional>
#include <string>
#include <vector>

#include "coinc.h"
#include "config.h"
#include "controller.h"
#include "gas.h"
#include "proto.h"
#include "scan.h"
#include "tsfit.h"

// ---------------------------------------------------------------- tiny framework

static int g_checks = 0, g_fails = 0;
static const char* g_test = "";

#define CHECK(c)                                                               \
  do {                                                                         \
    ++g_checks;                                                                \
    if (!(c)) {                                                                \
      ++g_fails;                                                               \
      printf("  FAIL %s:%d [%s]: %s\n", __FILE__, __LINE__, g_test, #c);      \
    }                                                                          \
  } while (0)

#define CHECK_NEAR(a, b, tol)                                                          \
  do {                                                                                 \
    ++g_checks;                                                                        \
    double _a = (a), _b = (b);                                                         \
    if (!(fabs(_a - _b) <= (tol))) {                                                   \
      ++g_fails;                                                                       \
      printf("  FAIL %s:%d [%s]: %s = %g, expected %g +- %g\n", __FILE__, __LINE__, g_test, #a, _a, _b, \
             (double)(tol));                                                           \
    }                                                                                  \
  } while (0)

#define TEST(name) static void name()
#define RUN(name)          \
  do {                     \
    g_test = #name;        \
    int before = g_fails;  \
    name();                \
    printf("%s %s\n", g_fails == before ? "ok  " : "FAIL", #name); \
  } while (0)

static std::string strf(const char* fmt, ...) {
  char b[512];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(b, sizeof b, fmt, ap);
  va_end(ap);
  return b;
}

static std::string u64s(uint64_t v) {
  char b[24];
  mp::fmtU64(b, sizeof b, v);
  return b;
}

static std::string framed(const std::string& body) {
  char b[256];
  size_t n = mp::frameLine(body.c_str(), b, sizeof b);
  return std::string(b, n);
}

static mp::ParseResult parse(const std::string& line, mp::Message& m) {
  std::string l = line;
  if (!l.empty() && l.back() == '\n') l.pop_back();
  return mp::parseLine(l.c_str(), l.size(), m);
}

// Deterministic random numbers.
struct Rng {
  uint32_t s;
  explicit Rng(uint32_t seed) : s(seed ? seed : 1) {}
  uint32_t next() {
    s ^= s << 13;
    s ^= s >> 17;
    s ^= s << 5;
    return s;
  }
  double uniform() { return (next() + 0.5) / 4294967296.0; }
  int poisson(double lambda) {
    if (lambda <= 0) return 0;
    if (lambda > 30) {  // normal approximation
      double u1 = uniform(), u2 = uniform();
      double z = sqrt(-2 * log(u1)) * cos(2 * M_PI * u2);
      int k = (int)lround(lambda + z * sqrt(lambda));
      return k < 0 ? 0 : k;
    }
    double l = exp(-lambda), p = 1;
    int k = 0;
    do {
      ++k;
      p *= uniform();
    } while (p > l);
    return k - 1;
  }
};

// ================================================================ proto

TEST(proto_checksum_and_frame) {
  CHECK(mp::xorChecksum("Q", 1) == 0x51);
  CHECK(framed("Q") == "Q*51\n");
  // XOR of "V 0": 'V'^' '^'0' = 0x56^0x20^0x30 = 0x46
  CHECK(framed("V 0") == "V 0*46\n");
  char big[300];
  memset(big, 'x', sizeof big);
  big[198] = 0;  // 198 + "*XX" = 201 > 200
  char out[400];
  CHECK(mp::frameLine(big, out, sizeof out) == 0);
  big[197] = 0;  // 197 + 3 = 200: fits
  CHECK(mp::frameLine(big, out, sizeof out) == 201);
  CHECK(mp::frameLine("Q", out, 5) == 0);  // no room for the NUL
  CHECK(mp::frameLine("Q", out, 6) == 5);
}

TEST(proto_fmt64) {
  char b[24];
  mp::fmtU64(b, sizeof b, 0);
  CHECK(!strcmp(b, "0"));
  mp::fmtU64(b, sizeof b, 18446744073709551615ull);
  CHECK(!strcmp(b, "18446744073709551615"));
  mp::fmtI64(b, sizeof b, -9223372036854775807ll - 1);
  CHECK(!strcmp(b, "-9223372036854775808"));
  mp::fmtI64(b, sizeof b, -42);
  CHECK(!strcmp(b, "-42"));
  CHECK(mp::fmtU64(b, 3, 12345) == 0);
}

TEST(proto_parse_lines) {
  mp::Message m;
  CHECK(parse(framed("I rp-0.1 por 0123456789ABCDEF"), m) == mp::ParseResult::Ok);
  CHECK(m.kind == mp::MsgKind::Info && !strcmp(m.info.ver, "rp-0.1") && !strcmp(m.info.reset, "por") &&
        !strcmp(m.info.uid, "0123456789ABCDEF"));

  char hl[64];
  snprintf(hl, sizeof hl, "H 123456789012345 %x %X 3", (unsigned)cfg::kAllColumns, (unsigned)cfg::kAllRows);
  CHECK(parse(framed(hl), m) == mp::ParseResult::Ok);
  CHECK(m.kind == mp::MsgKind::Hit && m.hit.t == 123456789012345ull && m.hit.x == cfg::kAllColumns &&
        m.hit.y == cfg::kAllRows && m.hit.n == 3);
  CHECK(parse(framed("H 1 7fffff ffffff 1"), m) == mp::ParseResult::Ok);  // stray high bits masked
  CHECK(m.hit.x == cfg::kAllColumns && m.hit.y == cfg::kAllRows);
  CHECK(parse(framed("H 5 20 40 3 0 1ffbff"), m) == mp::ParseResult::Ok);  // crosstalk fields: read past
  CHECK(m.hit.t == 5 && m.hit.x == 0x20 && m.hit.y == 0x40 && m.hit.n == 3);

  CHECK(parse(framed("S 18446744073709551615"), m) == mp::ParseResult::Ok);
  CHECK(m.kind == mp::MsgKind::Sync && m.sync.t == 18446744073709551615ull);
  CHECK(parse(framed("S 18446744073709551616"), m) == mp::ParseResult::BadFields);  // overflow

  CHECK(parse(framed("T 5000000 on 10500 10500 10498 11850 412000 100 12010 1 - 0"), m) == mp::ParseResult::Ok);
  CHECK(m.kind == mp::MsgKind::Telemetry && m.tel.state == mp::HvState::On && m.tel.set == 10500 &&
        m.tel.ramp == 10500 && m.tel.hv == 10498 && m.tel.i_na == 11850 && m.tel.duty == 412000 && m.tel.vth == 100 &&
        m.tel.v12 == 12010 && m.tel.pg && m.tel.fault[0] == 0 && m.tel.sparks == 0 && !m.tel.inOk && m.tel.v5 == -1);
  // the input (INA226) and the 5.2 V rail
  CHECK(parse(framed("T 5000000 on 10500 10500 10498 11850 412000 100 12010 1 - 0 4330 2600 5208"), m) ==
        mp::ParseResult::Ok);
  CHECK(m.tel.inOk && m.tel.vin == 4330 && m.tel.iin == 2600 && m.tel.v5 == 5208 && m.tel.sparks == 0);
  CHECK(parse(framed("T 5000000 on 10500 10500 10498 11850 412000 100 12010 1 - 0 - - 5208"), m) ==
        mp::ParseResult::Ok);
  CHECK(!m.tel.inOk && m.tel.v5 == 5208);
  CHECK(parse(framed("T 5000000 on 10500 10500 10498 11850 412000 100 12010 1 - 0 4.3 2600 5208"), m) ==
        mp::ParseResult::BadFields);
  CHECK(parse(framed("T 1 fault 10500 0 12 -3 0 100 12010 0 OC 2"), m) == mp::ParseResult::Ok);
  CHECK(m.tel.state == mp::HvState::Fault && !strcmp(m.tel.fault, "OC") && m.tel.i_na == -3 && !m.tel.pg);
  CHECK(parse(framed("T 1 sideways 0 0 0 0 0 100 12010 0 - 0"), m) == mp::ParseResult::BadFields);
  CHECK(parse(framed("T 1 on 0 0 0 0 0 100 12010 0 -"), m) == mp::ParseResult::BadFields);  // field missing

  CHECK(parse(framed("P 7 111300 2150 101325 2100 4550"), m) == mp::ParseResult::Ok);
  CHECK(m.kind == mp::MsgKind::Pressure && m.pres.gapOk && m.pres.gapPa == 111300 && m.pres.gapC100 == 2150 &&
        m.pres.roomOk && m.pres.roomPa == 101325 && m.pres.roomC100 == 2100 && m.pres.rhOk && m.pres.roomRh100 == 4550);
  CHECK(parse(framed("P 7 - - 101325 -150 4550"), m) == mp::ParseResult::Ok);
  CHECK(!m.pres.gapOk && m.pres.roomOk && m.pres.roomC100 == -150);
  CHECK(parse(framed("P 7 111300 2150 - - -"), m) == mp::ParseResult::Ok);
  CHECK(m.pres.gapOk && !m.pres.roomOk && !m.pres.rhOk);

  CHECK(parse(framed("F OC ladder current 9.1 uA over the divider"), m) == mp::ParseResult::Ok);
  CHECK(m.kind == mp::MsgKind::Fault && !strcmp(m.fault.code, "OC") &&
        !strcmp(m.fault.text, "ladder current 9.1 uA over the divider"));
  CHECK(parse(framed("F NR"), m) == mp::ParseResult::Ok);
  CHECK(!strcmp(m.fault.code, "NR") && m.fault.text[0] == 0);

  CHECK(parse(framed("A V ok"), m) == mp::ParseResult::Ok);
  CHECK(m.kind == mp::MsgKind::Ack && m.ack.letter == 'V' && m.ack.ok && m.ack.text[0] == 0);
  CHECK(parse(framed("A L err pattern table  full"), m) == mp::ParseResult::Ok);
  CHECK(!m.ack.ok && !strcmp(m.ack.text, "pattern table  full"));
  CHECK(parse(framed("A V maybe"), m) == mp::ParseResult::BadFields);
}

TEST(proto_rejects) {
  mp::Message m;
  CHECK(parse("", m) == mp::ParseResult::Empty);
  CHECK(parse("Q", m) == mp::ParseResult::NoChecksum);
  CHECK(parse("S 5*", m) == mp::ParseResult::NoChecksum);
  CHECK(parse("S 5*ZZ", m) == mp::ParseResult::NoChecksum);
  std::string good = framed("S 5");
  good.pop_back();
  std::string bad = good;
  bad[2] = '6';  // payload changed, checksum not
  CHECK(parse(bad, m) == mp::ParseResult::BadChecksum);
  std::string lower = good;
  for (auto& c : lower) c = (char)tolower(c);  // "s 5*.." is a different letter, but check case of the hex
  CHECK(parse(framed("Z 1 2"), m) == mp::ParseResult::UnknownLetter);
  CHECK(parse(framed("HH 1 2 3 4"), m) == mp::ParseResult::UnknownLetter);
  CHECK(parse(framed("H 1 xyz 0 1"), m) == mp::ParseResult::BadFields);
  CHECK(parse(framed("H -1 1 1 1"), m) == mp::ParseResult::BadFields);
  // Lower-case checksum digits are accepted.
  std::string lc = framed("A V ok");  // checksum of this happens to contain letters?
  lc.pop_back();
  for (size_t i = lc.size() - 2; i < lc.size(); ++i) lc[i] = (char)tolower(lc[i]);
  CHECK(parse(lc, m) == mp::ParseResult::Ok);
  // CRLF tolerated.
  CHECK(parse(framed("S 5").substr(0, 6) + "\r\n", m) == mp::ParseResult::Ok);
  // Over 200 bytes.
  std::string longBody = "F OC " + std::string(200, 'x');
  char b[400];
  size_t n = 0;
  {
    uint8_t cs = mp::xorChecksum(longBody.c_str(), longBody.size());
    n = (size_t)snprintf(b, sizeof b, "%s*%02X", longBody.c_str(), cs);
  }
  CHECK(mp::parseLine(b, n, m) == mp::ParseResult::TooLong);
  // The ROM boot log at the wrong baud rate: garbage.
  const char garbage[] = "\xff\xfe\x80rst:0x1 (POWERON),boot:0xc (SPI_FAST_FLASH_BOOT)";
  CHECK(mp::parseLine(garbage, strlen(garbage), m) != mp::ParseResult::Ok);
}

TEST(proto_line_assembler) {
  mp::LineAssembler la;
  std::vector<std::string> lines;
  auto feed = [&](const std::string& s) {
    for (char c : s)
      if (la.push(c)) lines.push_back(std::string(la.line(), la.length()));
  };
  feed("Q*51\r\nS 5");
  CHECK(lines.size() == 1 && lines[0] == "Q*51");
  feed("*30\n\n\n");
  CHECK(lines.size() == 2 && lines[1] == "S 5*30");
  feed(std::string(500, 'x') + "\nA V ok*00\n");  // the long line is swallowed whole
  CHECK(lines.size() == 3 && lines[2] == "A V ok*00");
  CHECK(la.overflows() == 1);
  feed(std::string(201, 'y') + "\n");  // 201 chars: still kept (one spare for '\r'), the parser rejects it
  CHECK(lines.size() == 4 && lines[3].size() == 201);
  feed(std::string(202, 'y') + "\n");
  CHECK(lines.size() == 4 && la.overflows() == 2);
}

TEST(proto_commands) {
  char b[64];
  mp::cmdV(b, sizeof b, 10500);
  CHECK(!strcmp(b, "V 10500"));
  mp::cmdV(b, sizeof b, 20000);
  CHECK(!strcmp(b, "V 14100") && cfg::kHvMaxV == 14100);
  mp::cmdG(b, sizeof b, 1.0f);
  CHECK(!strcmp(b, "G 1.0000"));
  mp::cmdG(b, sizeof b, 1.0237f);
  CHECK(!strcmp(b, "G 1.0237"));
  mp::cmdG(b, sizeof b, 1.5f);
  CHECK(!strcmp(b, "G 1.1000"));
  mp::cmdG(b, sizeof b, 0.5f);
  CHECK(!strcmp(b, "G 0.9000"));
  mp::cmdG(b, sizeof b, NAN);
  CHECK(!strcmp(b, "G 1.0000"));
  mp::cmdV(b, sizeof b, -5);
  CHECK(!strcmp(b, "V 0"));
  mp::cmdD(b, sizeof b, 5);
  CHECK(!strcmp(b, "D 10"));
  mp::cmdD(b, sizeof b, 100);
  CHECK(!strcmp(b, "D 100"));
  mp::cmdM(b, sizeof b, 'c');
  CHECK(!strcmp(b, "M c"));
  mp::cmdL(b, sizeof b, 0x81, 0x38, 2500, 0);
  CHECK(!strcmp(b, "L 81 38 2500"));
  mp::cmdL(b, sizeof b, 0xFFFFFFFF, 0xFFFFFFFF, 2500, 250);   // masked to the grid
  char want[48];
  snprintf(want, sizeof want, "L %x %x 2500 250", (unsigned)cfg::kAllColumns, (unsigned)cfg::kAllRows);
  CHECK(!strcmp(b, want));
  mp::cmdL(b, sizeof b, 0, 0, 0, 0);
  CHECK(!strcmp(b, "L 0 0 0"));
  mp::cmdC(b, sizeof b, "amber", true);
  CHECK(!strcmp(b, "C amber 1"));
  mp::cmdC(b, sizeof b, "green", false);
  CHECK(!strcmp(b, "C green"));
  mp::cmdQ(b, sizeof b);
  CHECK(!strcmp(b, "Q"));
}

// ================================================================ gas

TEST(gas_density_and_scaling) {
  double rho = mp::gapDensity(111300, 2000);
  CHECK_NEAR(rho, 111300 / 293.15, 1e-9);
  // Weather: warmer gap, pressure up in proportion -> same density -> same HV.
  double rhoWarm = mp::gapDensity((int32_t)lround(111300 * 298.15 / 293.15), 2500);
  CHECK_NEAR(rhoWarm / rho, 1.0, 1e-5);
  CHECK(mp::scaleHv(10500, rhoWarm, rho, 3000, 12300) == 10500);
  // 2 % less gas -> 2 % less HV.
  CHECK(mp::scaleHv(10500, rho * 0.98, rho, 3000, 12300) == 10290);
  CHECK(mp::scaleHv(12000, rho * 1.10, rho, 3000, 12300) == 12300);  // clamped
  CHECK(mp::scaleHv(10500, 0, rho, 3000, 12300) == 10500);            // no reading: unscaled
}

// The gauge's lines on each board (config.h derives them from the grid): band markers, bar columns, the
// alarm lattice, and the bar's rows at 12 mbar, 50 mbar, the 1.5 psi target and 2.5 psi.
#ifndef MUON_MINI
constexpr uint32_t kBandX = 0x200001, kBandY = 0x3E00, kBarX = 0x049248, kAlarmX = 0x222111, kAlarmY = 0x108421;
constexpr int kRows12 = 1, kRows50 = 5, kRowsTarget = 10, kRows172 = 17;
#else
constexpr uint32_t kBandX = 0x81, kBandY = 0x38, kBarX = 0x48, kAlarmX = 0x81, kAlarmY = 0x81;
constexpr int kRows12 = 0, kRows50 = 2, kRowsTarget = 4, kRows172 = 7;
#endif

TEST(gas_gauge) {
  mp::GaugeParams p = mp::defaultGaugeParams();
  CHECK(cfg::kGaugeBarColumns == kBarX && cfg::kGaugeBandColumns == kBandX);
  const int32_t room = 101325;
  // Vented: no lead, only the band markers (the outer columns; rows 9-13 of 21, 3-5 of 8).
  mp::GaugeView g = mp::gaugeView(true, room + 200, true, room, p);
  CHECK(g.zone == mp::GaugeZone::Below && !g.flash && g.rows == 0 && g.nPatterns == 1);
  CHECK(g.pat[0].x == kBandX && g.pat[0].y == kBandY && g.pat[0].blinkMs == 0);
  // 50 mbar: the bar from the front in every third column; the markers as a second pattern.
  g = mp::gaugeView(true, room + 5000, true, room, p);
  CHECK(g.zone == mp::GaugeZone::Below && g.rows == kRows50 && g.nPatterns == 2);
  CHECK(g.pat[0].x == kBarX && g.pat[0].y == (1u << kRows50) - 1 && g.pat[1].x == kBandX && g.pat[1].y == kBandY);
  // 1.5 psi target: green.
  g = mp::gaugeView(true, room + 10300, true, room, p);
  CHECK(g.zone == mp::GaugeZone::Band && g.rows == kRowsTarget && g.leadPa == 10300);
  CHECK(mp::gaugeView(true, room + 9000, true, room, p).zone == mp::GaugeZone::Band);
  CHECK(mp::gaugeView(true, room + 8999, true, room, p).zone == mp::GaugeZone::Below);
  CHECK(mp::gaugeView(true, room + 13800, true, room, p).zone == mp::GaugeZone::Band);
  CHECK(mp::gaugeView(true, room + 13801, true, room, p).zone == mp::GaugeZone::Above);
  // 2.5 psi: above the band, not yet flashing; the bar can't exceed the grid's rows.
  g = mp::gaugeView(true, room + 17200, true, room, p);
  CHECK(g.zone == mp::GaugeZone::Above && !g.flash && g.rows == kRows172);
  // 3 psi and above: the alarm flashes, a lattice of dots spread over the whole grid (corners included).
  g = mp::gaugeView(true, room + 20700, true, room, p);
  CHECK(g.zone == mp::GaugeZone::Over && g.flash && g.nPatterns == 1);
  CHECK(g.pat[0].x == kAlarmX && g.pat[0].y == kAlarmY && g.pat[0].blinkMs == cfg::kGaugeBlinkMs);
  // Brightness: a c x r pattern gives each LED ~1.5 mA / (c + r) (config.h). The alarm's LEDs get over
  // 3.5x what the whole grid gave (c + r = all the strips); the bar's at the target over 2.5x.
  CHECK(__builtin_popcount(cfg::kAlarmColumns) + __builtin_popcount(cfg::kAlarmRows) <= cfg::kStrips / 3.5);
  CHECK(__builtin_popcount(cfg::kGaugeBarColumns) + kRowsTarget <= cfg::kStrips / 2.5);
  // Off scale (sensor saturates near 1260 hPa), sensor missing, or no room reading: flash.
  CHECK(mp::gaugeView(true, 126000, true, 110000, p).flash);
  CHECK(mp::gaugeView(true, 20000, true, 20000, p).flash);
  CHECK(mp::gaugeView(false, 0, true, room, p).flash);
  CHECK(mp::gaugeView(true, room + 10300, false, 0, p).flash);
  // Under the room (cold day): no bar.
  g = mp::gaugeView(true, room - 3000, true, room, p);
  CHECK(g.zone == mp::GaugeZone::Below && g.rows == 0 && g.leadPa == -3000);
}

TEST(gas_jump_detector) {
  mp::JumpDetector j(1500, 10000);
  uint64_t t = 0;
  bool any = false;
  // Weather: 3.9 mbar per degree, slowly. Ten minutes of a 2 mbar/min drift.
  for (int i = 0; i < 600; ++i) any |= j.add(111300 + i * 3, t += 1000);
  CHECK(!any);
  // A vent coupler: -100 mbar within a few seconds.
  CHECK(!j.add(111300 + 1800, t += 1000));
  CHECK(!j.add(111300 + 1000, t += 1000));
  CHECK(j.add(105000, t += 1000));
  j.reset();
  CHECK(!j.add(101500, t += 1000));
  // A fill hose tap without a vent: +50 mbar in a second.
  CHECK(j.add(106500, t += 1000));
  // Samples older than the window are forgotten.
  j.reset();
  j.add(100000, t += 1000);
  CHECK(!j.add(101400, t += 11000));
}

TEST(gas_lead_watch) {
  mp::LeadWatch w(200, 500);
  uint64_t t = 0;
  w.add(9000, t);
  CHECK(!w.lost());
  w.add(100, t += 1000);
  CHECK(w.lost() && w.lostForMs(t + 5000) == 5000);
  w.add(400, t += 1000);  // inside the hysteresis: still lost
  CHECK(w.lost() && w.lostForMs(t) == 1000);
  w.add(600, t += 1000);
  CHECK(!w.lost() && w.lostForMs(t) == 0);
}

TEST(gas_history_leak) {
  mp::History h;
  uint64_t t = 0;
  h.tick(t, 0);
  // Two days: the gap loses 1 mbar/day at 20 degC while the temperature swings.
  for (int s = 0; s < 2 * 86400; s += 10) {
    t = (uint64_t)s * 1000;
    double days = s / 86400.0;
    double tc = 20.0 + 3.0 * sin(days * 2 * M_PI);
    double p20 = 111300 - 100.0 * days;
    double p = p20 * (tc + 273.15) / 293.15;
    h.addPressure(true, (int32_t)lround(p), (int32_t)lround(tc * 100), true, 101325, 2000, true, 4000);
    for (int k = 0; k < 400; ++k) h.addHit();
    h.tick(t, 10500);
  }
  CHECK(h.size() == 287);
  CHECK_NEAR(h.at(1).rate_cHz, 4000, 1);  // 40 Hz (bin 0 also holds the batch at t = 0)
  CHECK(h.at(0).hvV == 10500);
  double leak;
  CHECK(h.leakPaPerDay(12.0, leak));
  CHECK_NEAR(leak, -100.0, 10.0);
  // Not enough time since a fill: no estimate.
  h.markFill(t - 3600 * 1000);
  CHECK(!h.leakPaPerDay(12.0, leak));
}

// ================================================================ scan

static double sigmoidRate(double v, double v50, double w, double plateau, double floorHz) {
  return plateau / (1 + exp(-(v - v50) / w)) + floorHz;
}
// Noise turning on above some voltage.
static double noiseRate(double v, double v0) { return v0 > 0 ? 2.0 * exp((v - v0) / 250.0) : 0; }

// The 95 % knee of the total rate (plateau + floor), by bisection.
static double trueKnee(double v50, double w, double plateau, double floorHz) {
  double top = plateau + floorHz, lo = v50 - 10 * w, hi = v50 + 20 * w;
  for (int i = 0; i < 100; ++i) {
    double mid = (lo + hi) / 2;
    if (sigmoidRate(mid, v50, w, plateau, floorHz) < 0.95 * top) lo = mid;
    else hi = mid;
  }
  return lo;
}

TEST(scan_find_knee_clean) {
  mp::ScanParams sp = mp::defaultScanParams();
  mp::ScanPoint pts[mp::kMaxScanPoints];
  int n = 0;
  for (int v = 8000; v <= 12000; v += 100) {
    double r = sigmoidRate(v, 9800, 150, 40, 1);
    pts[n++] = {v, (float)r, (uint32_t)lround(r * 20), 20.0f};
  }
  float pl;
  CHECK(mp::tailIsFlat(pts, n, sp, &pl));
  CHECK_NEAR(pl, 41, 0.1);
  mp::KneeResult k = mp::findKnee(pts, n, sp);
  CHECK(k.ok);
  CHECK_NEAR(k.kneeV, trueKnee(9800, 150, 40, 1), 40);
  // Still rising: no plateau.
  CHECK(!mp::tailIsFlat(pts, 22, sp, nullptr));  // up to 10100 V
  CHECK(!mp::findKnee(pts, 22, sp).ok);
  // Too few counts for a plateau.
  mp::ScanPoint low[8];
  for (int i = 0; i < 8; ++i) low[i] = {9000 + 100 * i, 2.0f, 40, 20.0f};
  CHECK(!mp::tailIsFlat(low, 8, sp, nullptr));
  // Already on the plateau from the first point: knee below the range.
  CHECK(!mp::findKnee(pts + 25, n - 25, sp).ok);
}

// Drives a Scanner against a model supply and detector.
struct ScanSim {
  mp::Scanner sc;
  double v50, w, plateau, floorHz, maxHv;
  double noiseV0 = 0;
  Rng rng;
  uint64_t now = 0;
  double ramp = 0, hv = 0;
  int set = 0;
  ScanSim(double v50_, double w_, double plateau_, double floor_, double maxHv_, uint32_t seed)
      : v50(v50_), w(w_), plateau(plateau_), floorHz(floor_), maxHv(maxHv_), rng(seed) {}
  // Returns the scan duration in ms.
  uint64_t run(int startV) {
    sc.start(startV, now);
    uint64_t t0 = now, nextT = now;
    while (!sc.done() && now - t0 < 4 * 3600 * 1000ull) {
      now += 10;
      set = sc.targetV();
      if (ramp < set) ramp = fmin(set, ramp + 1.0);  // 100 V/s
      else ramp = set;
      hv = fmin(ramp, maxHv);
      int k = rng.poisson((sigmoidRate(hv, v50, w, plateau, floorHz) + noiseRate(hv, noiseV0)) * 0.01);
      for (int i = 0; i < k; ++i) sc.onHit();
      if (now >= nextT) {
        nextT += 500;
        sc.onTelemetry(set, (int)lround(ramp), (int)lround(hv), ramp == set && set > 0, now);
      }
      sc.tick(now);
    }
    return now - t0;
  }
};

TEST(scan_full_simulation) {
  const double kTrue = trueKnee(9800, 150, 40, 1);
  int good = 0;
  double worst = 0;
  for (uint32_t seed = 1; seed <= 12; ++seed) {
    ScanSim s(9800, 150, 40, 1, 14600, seed * 7919);
    uint64_t ms = s.run(8000);
    mp::KneeResult r = s.sc.result();
    CHECK(r.ok);
    if (!r.ok) continue;
    double err = fabs(r.kneeV - kTrue);
    if (err > worst) worst = err;
    if (err <= 150) ++good;
    CHECK(ms > 8 * 60000 && ms < 25 * 60000);  // the design doc says ~10-20 min
    CHECK_NEAR(r.plateauHz, 41, 3);
  }
  printf("       12 seeded scans: worst knee error %.0f V (true knee %.0f V)\n", worst, kTrue);
  CHECK(good == 12);
}

TEST(scan_low_rate_and_noisy_plateau) {
  // 70 % efficiency, gammas: plateau 25 Hz, floor 4 Hz, a broad rise.
  const double kTrue = trueKnee(10300, 250, 21, 4);
  for (uint32_t seed = 1; seed <= 6; ++seed) {
    ScanSim s(10300, 250, 21, 4, 14600, seed * 104729);
    s.run(8000);
    mp::KneeResult r = s.sc.result();
    CHECK(r.ok);
    if (r.ok) CHECK_NEAR(r.kneeV, kTrue, 250);
  }
}

TEST(scan_noise_above_the_plateau) {
  // Noise turns on ~800 V above the knee: the knee is still found, and the
  // scan stops without climbing far into the noise.
  const double kTrue = trueKnee(9800, 150, 40, 1);
  for (uint32_t seed = 1; seed <= 6; ++seed) {
    ScanSim s(9800, 150, 40, 1, 14600, seed * 31);
    s.noiseV0 = 11000;
    s.run(8000);
    CHECK(s.sc.result().ok);
    if (s.sc.result().ok) CHECK_NEAR(s.sc.result().kneeV, kTrue, 200);
    CHECK(s.sc.points()[s.sc.count() - 1].v <= 11800);
  }
  // A wall of noise and no plateau: the up-sweep stops at the rate cut, not the supply's top.
  ScanSim w(13000, 150, 40, 1, 14600, 5);
  w.noiseV0 = 10000;
  w.run(8000);
  CHECK(!w.sc.result().ok);
  CHECK(w.sc.points()[w.sc.count() - 1].rate > cfg::kScanMaxHz);
  CHECK(w.sc.points()[w.sc.count() - 1].v < 12000);
}

TEST(scan_floor_is_not_a_plateau) {
  // A 5 Hz noise floor wandering above kPlateauMinHz below the rise must
  // not be taken for the plateau (it once sent the down-sweep to 3.8 kV).
  const double kTrue = trueKnee(10300, 250, 21, 5);
  for (uint32_t seed = 1; seed <= 8; ++seed) {
    ScanSim s(10300, 250, 21, 5, 14600, seed * 1009);
    s.run(8000);
    CHECK(s.sc.result().ok);
    if (s.sc.result().ok) CHECK_NEAR(s.sc.result().kneeV, kTrue, 300);
    CHECK(s.sc.points()[0].v >= 7000);
  }
}

TEST(scan_down_sweep) {
  // Started above the knee (e.g. the last knee was higher): it must sweep down.
  const double kTrue = trueKnee(9000, 150, 40, 1);
  ScanSim s(9000, 150, 40, 1, 14600, 4242);
  s.run(9600);
  mp::KneeResult r = s.sc.result();
  CHECK(r.ok);
  CHECK_NEAR(r.kneeV, kTrue, 150);
  CHECK(s.sc.points()[0].v < 9000);
  for (int i = 1; i < s.sc.count(); ++i) CHECK(s.sc.points()[i].v > s.sc.points()[i - 1].v);
}

TEST(scan_no_plateau_and_unreachable) {
  // The gas needs more than the supply can give: rising to the end.
  ScanSim a(13500, 200, 40, 1, 14600, 77);
  uint64_t ms = a.run(8000);
  CHECK(a.sc.done() && !a.sc.result().ok);
  CHECK(a.sc.points()[a.sc.count() - 1].v == cfg::kScanMaxV);
  CHECK(ms < 4 * 3600 * 1000ull);
  // The supply tops out at 10.3 kV, mid-rise: the scan ends there, no plateau.
  ScanSim b(10000, 150, 40, 1, 10300, 78);
  ms = b.run(8000);
  CHECK(b.sc.done() && !b.sc.result().ok);
  CHECK(b.sc.points()[b.sc.count() - 1].v == 10300);  // 10.4 kV never arrived
  CHECK(!strcmp(b.sc.endReason(), "no plateau"));
  CHECK(ms < 30 * 60000);
  // The supply tops out on the plateau, short of knee + 800 V: the knee is still found.
  ScanSim c(9000, 150, 40, 1, 10050, 79);
  c.run(8000);
  CHECK(c.sc.result().ok);
  CHECK(c.sc.points()[c.sc.count() - 1].v == 10100);
  CHECK_NEAR(c.sc.result().kneeV, trueKnee(9000, 150, 40, 1), 150);
}

// ================================================================ tsfit

TEST(tsfit_basic) {
  mp::TsfFit f;
  CHECK(!f.ready());
  // RP2040 crystal 30 ppm fast relative to the TSF; offsets arbitrary.
  const double ppm = 30e-6;
  const uint64_t t0 = 5000000;
  const int64_t s0 = 1700000000000000ll;
  Rng rng(9);
  for (int k = 0; k < 15; ++k) {
    uint64_t t = t0 + (uint64_t)llround(k * 1e6 * (1 + ppm));
    int64_t tsf = s0 + k * 1000000ll + (int64_t)lround((rng.uniform() - 0.5) * 4);  // +-2 us read jitter
    CHECK(f.add(t, tsf));
  }
  CHECK(f.count() == 10);
  CHECK_NEAR(f.ppm(), -30, 2);
  // A hit half a second after the last pulse.
  uint64_t th = t0 + (uint64_t)llround(14.5e6 * (1 + ppm));
  CHECK_NEAR((double)(f.toTsf(th) - (s0 + 14500000)), 0, 3);
  // ... and 30 s later (missed pulses): the slope carries it.
  th = t0 + (uint64_t)llround(44e6 * (1 + ppm));
  CHECK_NEAR((double)(f.toTsf(th) - (s0 + 44000000)), 0, 5);
  CHECK(f.rmsUs() < 3);
}

TEST(tsfit_outliers_and_jumps) {
  mp::TsfFit f;
  uint64_t t = 1000000;
  int64_t s = 900000000;
  for (int k = 0; k < 5; ++k) f.add(t + k * 1000000ull, s + k * 1000000ll);
  // One bad pair (a TSF read that went wrong) is rejected and changes nothing.
  CHECK(!f.add(t + 5000000, s + 5000000 + 3000));
  CHECK(f.count() == 5 && f.outliers() == 1);
  CHECK(f.add(t + 6000000, s + 6000000));
  CHECK(f.count() == 6);
  // The TSF jumps (re-associated to another AP): two in a row restart the fit.
  CHECK(!f.add(t + 7000000, s + 7000000 + 250000));
  CHECK(f.add(t + 8000000, s + 8000000 + 250000));
  CHECK(f.count() == 1 && f.resets() == 1);
  CHECK(f.toTsf(t + 8500000) == s + 8500000 + 250000);
  // The RP2040 rebooted: its counter went back. Restart at once.
  CHECK(f.add(2000000, s + 9000000 + 250000));
  CHECK(f.count() == 1 && f.resets() == 2);
  CHECK(f.toTsf(2000100) == s + 9000100 + 250000);
}

// ================================================================ coinc

TEST(coinc_packets) {
  mp::NetHit h[20];
  for (int i = 0; i < 20; ++i)
    h[i] = {1700000000000000ll + i * 1234, (uint32_t)(1u << (i % cfg::kColumns)), (uint32_t)(1u << (i % cfg::kRows)), (uint8_t)(i + 1),
            (uint8_t)(mp::kHitSynced | mp::kHitCoinc)};
  uint8_t buf[mp::kPktMax];
  size_t len = mp::encodeHits(513, h, 20, buf, sizeof buf);
  CHECK(len == 8 + 15 * 16 && len <= 250);
  uint16_t seq;
  mp::NetHit out[mp::kHitsPerPkt];
  size_t n;
  mp::UnitStatus st;
  CHECK(mp::decodePacket(buf, len, seq, out, n, st) == mp::kPktHits);
  CHECK(seq == 513 && n == 15);
  bool same = true;
  for (size_t i = 0; i < n; ++i)
    same &= out[i].tsf == h[i].tsf && out[i].x == h[i].x && out[i].y == h[i].y && out[i].n == h[i].n &&
            out[i].flags == mp::kHitSynced;  // the coincidence flag is not sent
  CHECK(same);
  CHECK(mp::decodePacket(buf, len - 1, seq, out, n, st) == 0);  // truncated
  buf[0] = 'X';
  CHECK(mp::decodePacket(buf, len, seq, out, n, st) == 0);  // not ours

  mp::UnitStatus s;
  s.mode = 3;
  s.light = 1;
  s.flags = 5;
  s.hvV = 10520;
  s.rateHz = 47.25f;
  s.coincHz = 3.5f;
  s.ip = 0x0104A8C0;
  s.leadPa = -1234;
  s.unitId = 0x3F2A;
  s.vinMv = 4330;
  s.iinMa = 2600;
  len = mp::encodeStatus(7, s, buf, sizeof buf);
  CHECK(len == 36);
  CHECK(mp::decodePacket(buf, len, seq, out, n, st) == mp::kPktStatus);
  CHECK(seq == 7 && st.mode == 3 && st.light == 1 && st.flags == 5 && st.hvV == 10520 && st.rateHz == 47.25f &&
        st.coincHz == 3.5f && st.ip == 0x0104A8C0 && st.leadPa == -1234 && st.unitId == 0x3F2A && st.vinMv == 4330 &&
        st.iinMa == 2600);
  // a unit on the older firmware sends 24 bytes: still read, its input unknown
  CHECK(mp::decodePacket(buf, len - 4, seq, out, n, st) == mp::kPktStatus);
  CHECK(st.unitId == 0x3F2A && st.leadPa == -1234 && st.vinMv == 0 && st.iinMa == 0);
  CHECK(mp::decodePacket(buf, len - 5, seq, out, n, st) == 0);
}

TEST(coinc_cells) {
  CHECK(mp::dilate(1u << 5, 1, 22) == (7u << 4));
  CHECK(mp::dilate(1u, 1, 22) == 3u);
  CHECK(mp::dilate(1u << 21, 1, 22) == (3u << 20));
  CHECK(mp::dilate(1u << 20, 2, 21) == (7u << 18));
  mp::NetHit a{0, 1u << 4, 1u << 4, 1, mp::kHitSynced};
  mp::NetHit b{0, 1u << 5, 1u << 3, 1, mp::kHitSynced};
  mp::NetHit c{0, 1u << 6, 1u << 4, 1, mp::kHitSynced};
  CHECK(mp::cellsMatch(a, b, 1));
  CHECK(!mp::cellsMatch(a, c, 1));
  CHECK(mp::cellsMatch(a, c, 2));
}

TEST(coinc_engine) {
  mp::CoincEngine e;
  mp::CoincOptions o;
  o.windowUs = 100;
  o.holdMs = 20;
  e.setOptions(o);
  const uint8_t macA[6] = {1, 2, 3, 4, 5, 6}, macB[6] = {1, 2, 3, 4, 5, 7};
  uint64_t now = 1000;
  int pa = e.peerFor(macA, now, 10000), pb = e.peerFor(macB, now, 10000);
  CHECK(pa == 0 && pb == 1 && e.peerFor(macA, now, 10000) == 0);
  const int64_t T = 1700000000000000ll;
  // Ours at T; A has one 60 us later, B one 150 us earlier (outside).
  e.addLocal({T, 1u << 3, 1u << 3, 1, mp::kHitSynced}, now);
  e.addRemote(pb, {T - 150, 1u << 3, 1u << 3, 1, mp::kHitSynced}, now + 5);
  mp::CoincEngine::Decided d[8];
  CHECK(e.poll(now + 19, d, 8) == 0);  // still held
  e.addRemote(pa, {T + 60, 1u << 15, 1u << 15, 1, mp::kHitSynced}, now + 12);
  CHECK(e.poll(now + 20, d, 8) == 1);
  CHECK((d[0].hit.flags & mp::kHitCoinc) && d[0].peer == pa && d[0].dtUs == 60);
  CHECK(e.peer(pa).coinc == 1 && e.peer(pb).coinc == 0 && e.matched() == 1);
  // The histogram got it: bin of +60 us.
  int64_t bw = e.dtBinUs();
  CHECK(e.dtHistogram()[(60 + 100) / bw] == 1);
  // With X-Y matching on, A's hit (column 15) no longer matches ours (column 3).
  o.xyMatch = true;
  e.setOptions(o);
  e.addLocal({T, 1u << 3, 1u << 3, 1, mp::kHitSynced}, now + 30);
  CHECK(e.poll(now + 60, d, 8) == 1 && !(d[0].hit.flags & mp::kHitCoinc));
  // A neighbouring cell does.
  e.addRemote(pa, {T + 10, 1u << 4, 1u << 2, 1, mp::kHitSynced}, now + 61);
  e.addLocal({T, 1u << 3, 1u << 3, 1, mp::kHitSynced}, now + 61);
  CHECK(e.poll(now + 90, d, 8) == 1 && (d[0].hit.flags & mp::kHitCoinc) && d[0].dtUs == 10);
  // The RP2040 counter rides along with a local hit.
  mp::NetHit lt{T, 1u, 1u, 1, mp::kHitSynced};
  lt.t = 123456789;
  e.addLocal(lt, now + 95);
  CHECK(e.poll(now + 200, d, 8) == 1 && d[0].hit.t == 123456789);
  // Unsynced hits never match.
  e.addLocal({T, 1u << 4, 1u << 2, 1, 0}, now + 100);
  CHECK(e.poll(now + 200, d, 8) == 1 && !(d[0].hit.flags & mp::kHitCoinc));
  // A timed-out peer's slot is reused.
  const uint8_t macs[8][6] = {{9, 0, 0, 0, 0, 1}, {9, 0, 0, 0, 0, 2}, {9, 0, 0, 0, 0, 3}, {9, 0, 0, 0, 0, 4},
                              {9, 0, 0, 0, 0, 5}, {9, 0, 0, 0, 0, 6}, {9, 0, 0, 0, 0, 7}, {9, 0, 0, 0, 0, 8}};
  for (int i = 0; i < 6; ++i) CHECK(e.peerFor(macs[i], now + 200, 10000) == i + 2);
  CHECK(e.peerFor(macs[6], now + 200, 10000) == -1);  // all 8 in use
  CHECK(e.peerFor(macs[6], now + 20000, 10000) >= 0);  // after the timeout
}

// The wired chain's lines (PROTOCOL.md "The chain").
TEST(proto_chain_lines) {
  mp::Message m;
  // H with the chain clock after the crosstalk fields; without it, not chained
  CHECK(parse(framed("H 1000 3f 1 2 0 0 123456789012"), m) == mp::ParseResult::Ok);
  CHECK(m.kind == mp::MsgKind::Hit && m.hit.t == 1000 && m.hit.chained && m.hit.ct == 123456789012ull);
  CHECK(parse(framed("H 1000 3f 1 2 0 0"), m) == mp::ParseResult::Ok && !m.hit.chained && m.hit.ct == 0);
  CHECK(parse(framed("H 1000 3f 1 2"), m) == mp::ParseResult::Ok && !m.hit.chained);
  // W <pos> <panels> <in> <out> <clk>
  CHECK(parse(framed("W 1 3 1 1 1"), m) == mp::ParseResult::Ok);
  CHECK(m.kind == mp::MsgKind::Chain && m.chain.pos == 1 && m.chain.panels == 3 && m.chain.in && m.chain.out &&
        m.chain.clk);
  CHECK(parse(framed("W 0 1 0 0 0"), m) == mp::ParseResult::Ok && !m.chain.in && !m.chain.out && !m.chain.clk);
  CHECK(parse(framed("W -1 3 1 1 1"), m) == mp::ParseResult::BadFields);
  CHECK(parse(framed("W 0 0 0 0 0"), m) == mp::ParseResult::BadFields);
  CHECK(parse(framed("W 0 1 0 0"), m) == mp::ParseResult::BadFields);
  // N <unit> <hex>
  CHECK(parse(framed("N 1a2b 00ff10"), m) == mp::ParseResult::Ok);
  CHECK(m.kind == mp::MsgKind::Net && m.net.unit == 0x1a2b && m.net.len == 3 && m.net.data[0] == 0 &&
        m.net.data[1] == 0xff && m.net.data[2] == 0x10);
  CHECK(parse(framed("N 1a2b 0f1"), m) == mp::ParseResult::BadFields);      // odd
  CHECK(parse(framed("N 1a2b 0g"), m) == mp::ParseResult::BadFields);       // not hex
  CHECK(parse(framed("N 1a2b"), m) == mp::ParseResult::BadFields);
  CHECK(parse(framed("N 12345 00"), m) == mp::ParseResult::BadFields);     // unit > 16 bits
  // the longest the RP2040 sends: "N xxxx " and 188 digits, framed, within a line
  std::string big(2 * mp::kNetMax, 'a');
  CHECK(framed("N abcd " + big).size() <= mp::kMaxLine + 1);
  CHECK(parse(framed("N abcd " + big), m) == mp::ParseResult::Ok && m.net.len == mp::kNetMax);
  CHECK(parse(framed("N abcd " + big + "aa"), m) == mp::ParseResult::BadFields);
  // our N: lower-case hex, no checksum (frameLine adds it)
  char b[256];
  const uint8_t d[3] = {0xde, 0xad, 0x01};
  CHECK(mp::cmdN(b, sizeof b, d, 3) == 8 && std::string(b) == "N dead01");
  uint8_t full[mp::kNetMax + 1] = {};
  CHECK(mp::cmdN(b, sizeof b, full, mp::kNetMax) == 2 + 2 * mp::kNetMax);
  CHECK(mp::cmdN(b, sizeof b, full, mp::kNetMax + 1) == 0 && mp::cmdN(b, sizeof b, full, 0) == 0);
  CHECK(mp::cmdN(b, 9, d, 3) == 8 && mp::cmdN(b, 8, d, 3) == 0);  // room for the NUL
  // a chain packet of hits (MAC + header + kChainHitsPerPkt hits) fits in one N
  CHECK(6 + mp::kPktHeader + cfg::kChainHitsPerPkt * mp::kPktHitSize <= mp::kNetMax);
  CHECK(6 + mp::kPktHeader + mp::kPktStatusBody <= mp::kNetMax);
}

// Hits on the chain clock match only hits on the chain clock.
TEST(coinc_chain_clock) {
  mp::NetHit h{5000, 1u, 1u, 2, (uint8_t)(mp::kHitSynced | mp::kHitChain | mp::kHitCoinc)};
  uint8_t buf[mp::kPktMax];
  size_t len = mp::encodeHits(1, &h, 1, buf, sizeof buf);
  uint16_t seq;
  mp::NetHit out[mp::kHitsPerPkt];
  size_t n;
  mp::UnitStatus st;
  CHECK(mp::decodePacket(buf, len, seq, out, n, st) == mp::kPktHits && n == 1);
  CHECK(out[0].flags == (mp::kHitSynced | mp::kHitChain));  // the clock travels, the coincidence flag doesn't

  mp::CoincEngine e;
  mp::CoincOptions o;
  o.windowUs = cfg::kCoincWindowChainUs;
  o.holdMs = cfg::kCoincHoldChainMs;
  e.setOptions(o);
  const uint8_t macC[6] = {2, 0, 0, 0, 0, 1}, macW[6] = {2, 0, 0, 0, 0, 2};
  uint64_t now = 1000;
  int pc = e.peerFor(macC, now, 10000), pw = e.peerFor(macW, now, 10000);
  e.noteChain(pc, now);
  CHECK(e.peer(pc).chainMs == now && e.peer(pw).chainMs == 0);
  CHECK(e.peerWithMac(macC) == pc && e.peerWithMac(macW) == pw);
  const uint8_t other[6] = {7, 7, 7, 7, 7, 7};
  CHECK(e.peerWithMac(other) == -1);
  mp::UnitStatus us;
  us.unitId = 0x4B11;
  e.setStatus(pc, us, now);
  CHECK(e.peerWithUnit(0x4B11, now, 10000) == pc && e.peerWithUnit(0x4B12, now, 10000) == -1);
  CHECK(e.peerWithUnit(0x4B11, now + 20000, 10000) == -1);  // timed out

  const int64_t T = 123456789;
  const uint8_t CH = mp::kHitSynced | mp::kHitChain;
  // the Wi-Fi unit's hit at the very same time is on another clock: no match
  e.addRemote(pw, {T, 1u, 1u, 1, mp::kHitSynced}, now);
  e.addLocal({T, 1u, 1u, 1, CH}, now);
  mp::CoincEngine::Decided d[8];
  CHECK(e.poll(now + o.holdMs, d, 8) == 1 && !(d[0].hit.flags & mp::kHitCoinc));
  // the chain unit's, 15 us later, matches; 25 us is outside the chain's window
  e.addRemote(pc, {T + 15, 1u, 1u, 1, CH}, now + 30);
  e.addLocal({T, 1u, 1u, 1, CH}, now + 30);
  CHECK(e.poll(now + 30 + o.holdMs, d, 8) == 1 && (d[0].hit.flags & mp::kHitCoinc) && d[0].peer == pc &&
        d[0].dtUs == 15);
  e.addLocal({T + 40, 1u, 1u, 1, CH}, now + 200);
  CHECK(e.poll(now + 200 + o.holdMs, d, 8) == 1 && !(d[0].hit.flags & mp::kHitCoinc));
  // and a Wi-Fi hit never matches a chain hit either way round
  e.addRemote(pc, {T + 1000, 1u, 1u, 1, CH}, now + 400);
  e.addLocal({T + 1000, 1u, 1u, 1, mp::kHitSynced}, now + 400);
  CHECK(e.poll(now + 400 + o.holdMs, d, 8) == 1 && !(d[0].hit.flags & mp::kHitCoinc));
}

TEST(coinc_two_units_end_to_end) {
  // Two units' hits through the packet codec: 30 Hz of shared muons with
  // +-30 us clock error, plus 40 Hz of uncorrelated singles each.
  mp::CoincEngine a, b;
  const uint8_t macA[6] = {0xA, 0, 0, 0, 0, 1}, macB[6] = {0xB, 0, 0, 0, 0, 2};
  Rng rng(31337);
  uint64_t now = 0;
  int64_t tsf = 1000000000;
  std::vector<mp::NetHit> outA, outB;
  int muons = 0, coincA = 0, singlesA = 0;
  for (int ms = 0; ms < 20000; ++ms) {
    now = ms;
    tsf += 1000;
    if (rng.uniform() < 0.030) {
      ++muons;
      uint32_t x = 1u << (rng.next() % cfg::kColumns), y = 1u << (rng.next() % cfg::kRows);
      mp::NetHit ha{tsf + (int64_t)(rng.uniform() * 1000), x, y, 1, mp::kHitSynced};
      mp::NetHit hb = ha;
      hb.tsf += (int64_t)lround((rng.uniform() - 0.5) * 60);
      a.addLocal(ha, now);
      b.addLocal(hb, now);
      outA.push_back(ha);
      outB.push_back(hb);
    }
    if (rng.uniform() < 0.040) {
      ++singlesA;
      mp::NetHit h{tsf + (int64_t)(rng.uniform() * 1000), 1u << (rng.next() % cfg::kColumns), 1u << (rng.next() % cfg::kRows), 1,
                   mp::kHitSynced};
      a.addLocal(h, now);
      outA.push_back(h);
    }
    if (rng.uniform() < 0.040) {
      mp::NetHit h{tsf + (int64_t)(rng.uniform() * 1000), 1u << (rng.next() % cfg::kColumns), 1u << (rng.next() % cfg::kRows), 1,
                   mp::kHitSynced};
      b.addLocal(h, now);
      outB.push_back(h);
    }
    if (ms % 10 == 0) {  // ESP-NOW batches every 10 ms, delivered at once
      uint8_t buf[mp::kPktMax];
      mp::NetHit got[mp::kHitsPerPkt];
      size_t n;
      uint16_t seq;
      mp::UnitStatus st;
      for (size_t i = 0; i < outB.size(); i += mp::kHitsPerPkt) {
        size_t len = mp::encodeHits(0, &outB[i], outB.size() - i, buf, sizeof buf);
        mp::decodePacket(buf, len, seq, got, n, st);
        int p = a.peerFor(macB, now, 10000);
        for (size_t k = 0; k < n; ++k) a.addRemote(p, got[k], now);
      }
      for (size_t i = 0; i < outA.size(); i += mp::kHitsPerPkt) {
        size_t len = mp::encodeHits(0, &outA[i], outA.size() - i, buf, sizeof buf);
        mp::decodePacket(buf, len, seq, got, n, st);
        int p = b.peerFor(macA, now, 10000);
        for (size_t k = 0; k < n; ++k) b.addRemote(p, got[k], now);
      }
      outA.clear();
      outB.clear();
    }
    mp::CoincEngine::Decided d[16];
    int k = a.poll(now, d, 16);
    for (int i = 0; i < k; ++i) coincA += (d[i].hit.flags & mp::kHitCoinc) ? 1 : 0;
    b.poll(now, d, 16);
  }
  // Every shared muon matched; chance ones: 2 * 70 Hz * 70 Hz * 100 us ~ 1/s.
  double chance = (coincA - muons) / 20.0;
  printf("       20 s, %d shared muons, %d singles: %d matched in A (%.2f/s by chance)\n", muons, singlesA, coincA,
         chance);
  CHECK(coincA >= muons);
  CHECK(chance < 2.5);
}

TEST(coinc_logs) {
  mp::HitLog log;
  for (int i = 0; i < 600; ++i) log.push(0, 0, 1, i, i, 1, 1);
  CHECK(log.lastSeq() == 600);
  static mp::LoggedHit out[mp::HitLog::kCap];
  uint32_t first;
  int n = log.since(0, out, mp::HitLog::kCap, &first);
  CHECK(n == 512 && first == 89 && out[0].seq == 89 && out[511].seq == 600);
  n = log.since(590, out, 4, &first);
  CHECK(n == 4 && out[0].seq == 591 && out[3].seq == 594);
  CHECK(log.since(600, out, 4, &first) == 0);

  mp::HitMap m;
  m.add(0x3, 0x1);  // a 2 x 1 patch
  const int lc = cfg::kColumns - 1, lr = cfg::kRows - 1;   // the last column and row
  m.add(1u << lc, 1u << lr);
  CHECK(m.at(0, 0) == 1 && m.at(0, 1) == 1 && m.at(1, 0) == 0 && m.at(lr, lc) == 1 && m.total() == 2);
  m.add(1u << 5, 0);  // only an X strip fired: on the X histogram, not the map
  CHECK(m.onX(0) == 1 && m.onX(1) == 1 && m.onX(lc) == 1 && m.onX(5) == 1 && m.onY(0) == 1 && m.onY(lr) == 1 &&
        m.onY(1) == 0 && m.at(0, 5) == 0 && m.total() == 3);
  m.clear();
  CHECK(m.onX(5) == 0 && m.onY(0) == 0 && m.total() == 0);

  mp::RateMeter r;
  r.tick(0);
  for (int s = 0; s < 15; ++s) {
    r.add(s < 10 ? 30 : 60);
    r.tick((uint64_t)(s + 1) * 1000);
  }
  CHECK_NEAR(r.rate(5), 60, 1e-6);
  CHECK_NEAR(r.rate(15), 40, 1e-6);
  CHECK_NEAR(r.rate(60), 40, 1e-6);  // only 15 bins so far
  r.tick(200000);                    // a long stall: no runaway loop
  CHECK(r.rate(5) == 0);
}

// ================================================================ controller

// A simulated RP2040, from PROTOCOL.md.
struct FakeRp : public mp::Controller::Out {
  // HV
  int set = 0;
  double ramp = 0, hv = 0;
  bool faulted = false;
  int gridC = cfg::kColumns, gridR = cfg::kRows;   // the grid its I line reports
  std::string faultCode = "-";
  double maxHv = 12600;
  // the rest of its state
  char mode = 'a';
  std::string colour = "off";
  bool blink = false;
  int vth = 100;
  double cal = 1.0;  // its V_MON calibration (command G)
  struct Pat {
    uint32_t x, y, hold, blink;
  };
  std::vector<Pat> pats;
  // sensors
  bool gapOk = true, roomOk = true;
  double gapPa = 101325 + 10300, gapC = 20.0, roomPa = 101325, roomC = 20.0, rh = 45.0;
  // detector
  double v50 = 9800, width = 150, plateauHz = 40, floorHz = 1.0;
  // link
  bool silent = false;
  std::deque<std::string> outbox;
  std::vector<std::string> sent, notes, lost;  // lost = sent while the link was cut
  uint64_t us = 7000000;  // its microsecond counter
  uint64_t nextT = 0, nextP = 0;
  Rng rng{2024};
  int badFrames = 0;

  void send(const char* body) override {
    // Round trip through the real framing: what the UART would carry.
    char buf[256];
    size_t n = mp::frameLine(body, buf, sizeof buf);
    if (!n || buf[n - 1] != '\n') {
      ++badFrames;
      return;
    }
    std::string line(buf, n - 1);
    size_t star = line.rfind('*');
    unsigned cs = (unsigned)strtoul(line.c_str() + star + 1, nullptr, 16);
    if (star == std::string::npos || cs != mp::xorChecksum(line.c_str(), star)) {
      ++badFrames;
      return;
    }
    std::string b = line.substr(0, star);
    if (silent) {
      lost.push_back(b);
      return;
    }
    sent.push_back(b);
    apply(b);
  }
  void note(const char* t) override { notes.push_back(t); }

  void apply(const std::string& b) {
    switch (b[0]) {
      case 'V': {
        int v = atoi(b.c_str() + 2);
        if (v == 0) {
          faulted = false;
          faultCode = "-";
          set = 0;
          ramp = 0;
        } else if (!faulted) {
          set = v;
        }
        reply("A V ok");
        break;
      }
      case 'M':
        mode = b[2];
        if (mode != 'p') pats.clear();
        reply("A M ok");
        break;
      case 'L': {
        unsigned long x, y, hold, bl = 0;
        int k = sscanf(b.c_str() + 2, "%lx %lx %lu %lu", &x, &y, &hold, &bl);
        if (k >= 3) {
          if (x == 0 && y == 0 && hold == 0) pats.clear();
          else if (mode == 'p' || mode == 'c') pats.push_back({(uint32_t)x, (uint32_t)y, (uint32_t)hold, (uint32_t)bl});
        }
        reply("A L ok");
        break;
      }
      case 'C': {
        char c[16] = "";
        int bl = 0;
        sscanf(b.c_str() + 2, "%15s %d", c, &bl);
        colour = c;
        blink = bl == 1;
        reply("A C ok");
        break;
      }
      case 'D':
        vth = atoi(b.c_str() + 2);
        reply("A D ok");
        break;
      case 'G':
        cal = atof(b.c_str() + 2);
        reply("A G ok");
        break;
      case 'Q':
        reply(strf("I rp-0.1 por 0123456789ABCDEF %d %d", gridC, gridR));
        emitT();
        emitP();
        break;
    }
  }
  void reply(const std::string& body) {
    if (!silent) outbox.push_back(framed(body));
  }
  const char* state() const {
    if (faulted) return "fault";
    if (set == 0) return "off";
    return ramp < set ? "ramp" : "on";
  }
  void emitT() {
    reply("T " + u64s(us) + strf(" %s %d %d %d 1200 400000 %d 12010 1 %s 0", state(), set, (int)lround(ramp),
                                 (int)lround(hv), vth, faultCode.c_str()));
  }
  void emitP() {
    std::string g = gapOk ? strf("%d %d", (int)lround(gapPa), (int)lround(gapC * 100)) : "- -";
    std::string r = roomOk ? strf("%d %d %d", (int)lround(roomPa), (int)lround(roomC * 100), (int)lround(rh * 100))
                           : "- - -";
    reply("P " + u64s(us) + " " + g + " " + r);
  }
  void trip(const char* code) {
    faulted = true;
    faultCode = code;
    reply(strf("F %s simulated", code));
  }
  void advance(uint64_t dtMs, uint64_t nowMs) {
    us += dtMs * 1000;
    if (faulted) {
      ramp = 0;
      hv = 0;
    } else {
      if (ramp < set) ramp = fmin(set, ramp + 0.1 * dtMs);
      else ramp = set;
      hv = fmin(ramp, maxHv);
    }
    double rate = hv > 0 ? sigmoidRate(hv, v50, width, plateauHz, floorHz) : 0;
    int k = rng.poisson(rate * dtMs / 1000.0);
    for (int i = 0; i < k; ++i) {
      uint64_t t = us - (uint64_t)(rng.uniform() * dtMs * 1000);
      reply("H " + u64s(t) + strf(" %x %x 2", 1u << (rng.next() % cfg::kColumns), 1u << (rng.next() % cfg::kRows)));
    }
    if (nowMs >= nextT) {
      nextT = nowMs + 500;
      emitT();
    }
    if (nowMs >= nextP) {
      nextP = nowMs + 1000;
      emitP();
    }
  }
  int countSent(const std::string& prefix) const {
    int c = 0;
    for (auto& s : sent) c += s.compare(0, prefix.size(), prefix) == 0;
    return c;
  }
  bool hasPat(uint32_t x, uint32_t y, uint32_t blink_) const {
    for (auto& p : pats)
      if (p.x == x && p.y == y && p.blink == blink_) return true;
    return false;
  }
};

struct Sim {
  mp::Persist persist;
  FakeRp rp;
  mp::Controller ctl{rp, persist};
  uint64_t now = 1000;
  int parsed = 0, rejected = 0;

  void begin() {
    ctl.begin(now);
    pump();
  }
  void pump() {
    while (!rp.outbox.empty()) {
      std::string l = rp.outbox.front();
      rp.outbox.pop_front();
      mp::Message m;
      if (parse(l, m) == mp::ParseResult::Ok) {
        ++parsed;
        ctl.onMessage(m, now);
      } else {
        ++rejected;
      }
    }
  }
  void step(uint64_t dt) {
    now += dt;
    rp.advance(dt, now);
    if (rp.silent) rp.outbox.clear();
    pump();
    ctl.tick(now);
    pump();
  }
  void run(uint64_t ms, uint64_t dt = 10) {
    for (uint64_t t = 0; t < ms; t += dt) step(dt);
  }
  bool runUntil(const std::function<bool()>& cond, uint64_t maxMs, uint64_t dt = 10) {
    for (uint64_t t = 0; t < maxMs; t += dt) {
      if (cond()) return true;
      step(dt);
    }
    return cond();
  }
  // Moves the gap pressure linearly to `to` over `ms`.
  void moveGap(double to, uint64_t ms, uint64_t dt = 10) {
    double from = rp.gapPa;
    for (uint64_t t = dt; t <= ms; t += dt) {
      rp.gapPa = from + (to - from) * (double)t / ms;
      step(dt);
    }
  }
  // A unit filled and scanned before (knee 10240 V at this density).
  void preparePersisted() {
    persist.filled = true;
    persist.fills = 1;
    persist.scanOk = true;
    persist.kneeV = 10240;
    persist.workV = 10740;
    persist.rhoRef = (float)mp::gapDensity((int32_t)lround(rp.gapPa), (int32_t)lround(rp.gapC * 100));
    persist.kneeFillV = 10240;
    persist.rhoFill = persist.rhoRef;
    persist.plateauHz = 41;
    persist.rateRefHz = 41;
    persist.scanAgeS = 3600;
  }
  bool noted(const char* needle) const {
    for (auto& n : rp.notes)
      if (n.find(needle) != std::string::npos) return true;
    return false;
  }
};

// Muons spread evenly: hit i fires X strip i % columns and Y strip (i * 5) % rows.
static void evenHits(mp::StripWatch& w, uint32_t n, uint32_t deadX = 0, uint32_t deadY = 0, uint32_t extraX = 0) {
  for (uint32_t i = 0; i < n; ++i) {
    uint32_t x = (1u << (i % cfg::kColumns)) & ~deadX, y = (1u << ((i * 5) % cfg::kRows)) & ~deadY;
    if (extraX && i % 5 < 3) x = extraX;  // a noisy strip: three fifths of all hits, alone
    w.add(x, y);
  }
}

TEST(strip_watch) {
  mp::StripWatch w;
  CHECK(!w.judged() && w.windows() == 0);
  evenHits(w, cfg::kStripWindowHits - 1);
  CHECK(w.windows() == 0 && w.count() == cfg::kStripWindowHits - 1);
  evenHits(w, 1);
  CHECK(w.windows() == 1 && w.count() == 0 && w.judged());
  // the busier layer's strips each get about kStripWindowHits / its strip count
  const uint32_t per = cfg::kStripWindowHits / (cfg::kColumns < cfg::kRows ? cfg::kColumns : cfg::kRows);
  CHECK(w.median() >= per * 9 / 10 && w.median() <= per + 2);
  CHECK(!w.quietX() && !w.quietY() && !w.noisyX() && !w.noisyY());
  // two dead strips and a noisy one
  evenHits(w, cfg::kStripWindowHits, 1u << 5, 1u << 6, 1u << 3);
  CHECK(w.windows() == 2 && w.quietX() == (1u << 5) && w.quietY() == (1u << 6) && w.noisyX() == (1u << 3) &&
        !w.noisyY());
  char b[64];
  CHECK(mp::stripNames(w.quietX(), w.quietY(), b, sizeof b) == 8 && strcmp(b, "X05, Y06") == 0);
  CHECK(mp::stripNames(0, 0, b, sizeof b) == 0 && b[0] == 0);
  CHECK(mp::stripNames(0x3, 0, b, 6) == 5 && strcmp(b, "X00, ") == 0);  // cut to fit
  // a dead layer: the other one is the yardstick
  evenHits(w, cfg::kStripWindowHits, 0, cfg::kAllRows);
  CHECK(w.judged() && w.quietY() == cfg::kAllRows && !w.quietX());
  // a partial window is dropped when the unit leaves run mode; the verdict stands
  evenHits(w, 100);
  w.restartWindow();
  CHECK(w.count() == 0 && w.quietY() == cfg::kAllRows && w.windows() == 3);
  // too few strips fired to judge (hits with no strip): no verdict
  for (uint32_t i = 0; i < cfg::kStripWindowHits; ++i) w.add(0, 0);
  CHECK(w.windows() == 4 && !w.judged() && !w.quietX() && !w.quietY());
}

TEST(start_kinds) {
  mp::Persist p;
  CHECK(!mp::countStart(p, mp::StartKind::PowerOn) && !mp::countStart(p, mp::StartKind::Restart));
  CHECK(mp::countStart(p, mp::StartKind::Brownout) && mp::countStart(p, mp::StartKind::Brownout));
  CHECK(mp::countStart(p, mp::StartKind::Crash));
  CHECK(p.brownouts == 2 && p.crashes == 1);
  CHECK(strcmp(mp::startName(mp::StartKind::Brownout), "brownout") == 0 &&
        strcmp(mp::startName(mp::StartKind::Reset), "reset by the RP2040") == 0);
}

TEST(ctl_first_fill_scan_run) {
  Sim s;
  s.rp.gapPa = s.rp.roomPa + 300;  // never filled: the gap is at room pressure
  s.begin();
  s.run(3000);
  CHECK(s.ctl.mode() == mp::Mode::Fill);
  CHECK(s.rp.set == 0 && s.rp.mode == 'p');
  CHECK(s.rp.colour == "amber" && !s.rp.blink);
  CHECK(s.rp.hasPat(kBandX, kBandY, 0));  // the band markers
  CHECK(s.rp.badFrames == 0 && s.rejected == 0);

  // Vent on, a minute of trigger: the gap stays near the room.
  s.moveGap(s.rp.roomPa + 1200, 60000);
  CHECK(s.ctl.mode() == mp::Mode::Fill);
  if (kRows12) CHECK(s.rp.hasPat(cfg::kGaugeBarColumns, (1u << kRows12) - 1, 0));  // 12 mbar: one row (none on 8 rows)
  // Vent off; taps: 50 mbar, then 103 mbar.
  s.moveGap(s.rp.roomPa + 5000, 500);
  s.run(2000);
  CHECK(s.rp.hasPat(cfg::kGaugeBarColumns, (1u << kRows50) - 1, 0));  // 50 mbar
  CHECK(s.ctl.gauge().zone == mp::GaugeZone::Below);
  s.moveGap(s.rp.roomPa + 10300, 500);
  s.run(2000);
  CHECK(s.ctl.gauge().zone == mp::GaugeZone::Band);
  CHECK(s.rp.colour == "green" && !s.rp.blink);
  CHECK(s.rp.hasPat(cfg::kGaugeBarColumns, (1u << kRowsTarget) - 1, 0));  // the target
  // A further small tap inside the band restarts the minute (pressure not settled).
  s.run(40000);
  s.moveGap(s.rp.roomPa + 12000, 500);
  s.run(30000);
  CHECK(s.ctl.mode() == mp::Mode::Fill);
  s.run(31000);
  CHECK(s.ctl.mode() == mp::Mode::Scan);
  CHECK(s.persist.filled && s.persist.fills == 1 && s.persist.pendingFillScan);
  CHECK(s.rp.mode == 'a' && s.rp.pats.empty());
  CHECK(s.rp.colour == "blue" && s.rp.blink);

  // The scan.
  uint64_t t0 = s.now;
  CHECK(s.runUntil([&] { return s.ctl.mode() == mp::Mode::Run; }, 40 * 60000));
  double minutes = (s.now - t0) / 60000.0;
  double kTrue = trueKnee(9800, 150, 40, 1);
  printf("       scan took %.1f min, knee %d V (true %.0f), working point %d V\n", minutes, (int)s.persist.kneeV, kTrue,
         (int)s.persist.workV);
  CHECK(minutes > 8 && minutes < 25);
  CHECK(s.persist.scanOk && !s.persist.scanFailed && !s.persist.pendingFillScan);
  CHECK_NEAR(s.persist.kneeV, kTrue, 150);
  CHECK(s.persist.workV == s.persist.kneeV + 500);
  CHECK(s.persist.kneeFillV == s.persist.kneeV && s.persist.kneeDriftV == 0);
  CHECK(s.persist.nCurve == s.ctl.scanner().count() && s.persist.nCurve > 20);
  CHECK(s.persist.scanAgeS == 0);
  // Ramping to the working point (blue), then green.
  s.run(30000);
  CHECK_NEAR(s.rp.set, s.persist.workV, 25);
  CHECK(s.rp.colour == "green" && !s.rp.blink);
  CHECK(s.rp.badFrames == 0 && s.rejected == 0);
  bool urgent = false;
  CHECK(s.ctl.takeDirty(&urgent) && urgent);
}

TEST(ctl_fill_overpressure_and_bad_sensor) {
  Sim s;
  s.rp.gapPa = s.rp.roomPa;
  s.begin();
  s.run(3000);
  CHECK(s.ctl.mode() == mp::Mode::Fill);
  s.moveGap(s.rp.roomPa + 22000, 2000);  // trigger held, vent closed (3.2 psi)
  s.run(1500);
  CHECK(s.ctl.gauge().zone == mp::GaugeZone::Over);
  CHECK(s.rp.hasPat(cfg::kAlarmColumns, cfg::kAlarmRows, cfg::kGaugeBlinkMs));
  CHECK(s.rp.pats.size() == 1);
  CHECK(s.rp.colour == "red" && s.rp.blink);
  s.moveGap(s.rp.roomPa + 26000, 1000);  // beyond the sensor's 1260 hPa: off scale, still flashing
  s.run(1500);
  CHECK(s.ctl.gauge().zone == mp::GaugeZone::NoReading && s.rp.hasPat(cfg::kAlarmColumns, cfg::kAlarmRows, cfg::kGaugeBlinkMs));
  s.moveGap(s.rp.roomPa + 15000, 2000);
  s.run(1500);
  CHECK(s.ctl.gauge().zone == mp::GaugeZone::Above && s.rp.colour == "amber" && s.rp.blink);
  // The gap sensor stops answering: flash (can't gauge).
  s.rp.gapOk = false;
  s.run(2000);
  CHECK(s.rp.hasPat(cfg::kAlarmColumns, cfg::kAlarmRows, cfg::kGaugeBlinkMs) && s.rp.colour == "red");
  // The room sensor goes away briefly: the last reading still serves.
  s.rp.gapOk = true;
  s.rp.roomOk = false;
  s.run(2000);
  CHECK(s.ctl.gauge().zone == mp::GaugeZone::Above);
  CHECK(s.rp.set == 0);  // never any HV in fill mode
}

TEST(ctl_boot_straight_to_run_and_density_scaling) {
  Sim s;
  s.preparePersisted();
  s.begin();
  s.run(3000);
  CHECK(s.ctl.mode() == mp::Mode::Run);
  CHECK(s.rp.set == 10740);
  CHECK(s.rp.colour == "blue" && s.rp.blink);  // ramping
  s.run(120000);
  CHECK(s.rp.colour == "green");
  CHECK(s.rp.countSent("D ") >= 1);
  // Weather: the room warms 5 degC; the sealed gap's pressure follows its
  // temperature, and the barometer rises 15 mbar. No HV change.
  int vBefore = s.rp.set;
  int nV = s.rp.countSent("V ");
  for (int i = 0; i < 600; ++i) {
    s.rp.gapC += 5.0 / 600;
    s.rp.gapPa = (101325 + 10300) * (s.rp.gapC + 273.15) / 293.15;
    s.rp.roomPa += 1500.0 / 600;
    s.run(1000, 100);
  }
  CHECK(s.rp.set == vBefore && s.rp.countSent("V ") == nV);
  CHECK(s.ctl.mode() == mp::Mode::Run);
  // A slow leak: 2 % of the gas over two hours: the HV follows down 2 %.
  double p0 = s.rp.gapPa;
  for (int i = 0; i < 7200; ++i) {
    s.rp.gapPa = p0 * (1 - 0.02 * (i + 1) / 7200.0);
    s.run(1000, 250);
  }
  s.run(120000, 100);
  CHECK(s.ctl.mode() == mp::Mode::Run);
  CHECK_NEAR(s.rp.set, 10740 * 0.98, 25);
  CHECK(s.rp.countSent("V ") <= nV + 30);  // in ~20 V steps, not chattering
}

TEST(ctl_pressure_jump_enters_fill) {
  Sim s;
  s.preparePersisted();
  s.begin();
  s.run(60000);
  CHECK(s.ctl.mode() == mp::Mode::Run && s.rp.set > 0);
  s.moveGap(s.rp.roomPa + 500, 3000);  // vent coupler on
  s.run(1000);
  CHECK(s.ctl.mode() == mp::Mode::Fill);
  CHECK(s.rp.set == 0 && s.rp.mode == 'p');
  // Top-up: hold in the band a minute, then a re-scan from ~1.5 kV below the knee.
  s.moveGap(s.rp.roomPa + 10300, 1000);
  CHECK(s.runUntil([&] { return s.ctl.mode() == mp::Mode::Scan; }, 70000));
  s.run(1000);
  CHECK_NEAR(s.ctl.scanner().targetV(), 8700, 100);
  CHECK(s.persist.fills == 2 && s.persist.pendingFillScan);
}

TEST(ctl_boot_density_changed_while_off) {
  Sim s;
  s.preparePersisted();
  s.rp.gapPa = s.rp.roomPa + 200;  // vented while unplugged
  s.begin();
  s.run(3000);
  CHECK(s.ctl.mode() == mp::Mode::Fill);
  CHECK(s.noted("off the last scan"));
}

TEST(ctl_boot_without_gap_sensor) {
  Sim s;
  s.preparePersisted();
  s.rp.gapOk = false;
  s.begin();
  s.run(3000);
  CHECK(s.ctl.mode() == mp::Mode::Fault && !strcmp(s.ctl.faultCode(), "SN"));
  CHECK(s.rp.colour == "red");
  s.run(120000);
  CHECK(s.ctl.mode() == mp::Mode::Fault);  // waits for the sensor
  s.rp.gapOk = true;
  s.run(35000);
  CHECK(s.ctl.mode() == mp::Mode::Run);
}

TEST(ctl_drive_stall_waits_like_a_trip) {
  // DS (the HV board's drive at its top, the HV short of the set-point): a weak supply would trip again at
  // once, so it waits 5 minutes like OV, OC and SP, not 30 s.
  Sim s;
  s.preparePersisted();
  s.begin();
  s.run(150000);
  CHECK(s.ctl.mode() == mp::Mode::Run);
  s.rp.trip("DS");
  s.run(1000);
  CHECK(s.ctl.mode() == mp::Mode::Fault && !strcmp(s.ctl.faultCode(), "DS") && s.rp.colour == "red");
  s.run(60000);
  CHECK(s.ctl.mode() == mp::Mode::Fault);
  s.run(250000);
  CHECK(s.ctl.mode() == mp::Mode::Run && !s.rp.faulted);
}

TEST(ctl_grid_mismatch_stops_the_unit) {
  // The RP2040 reports a grid this build isn't for (the other board): fault GR, latched, HV off.
  Sim s;
  s.rp.gridC = cfg::kColumns == 8 ? 22 : 8;
  s.rp.gridR = cfg::kRows == 8 ? 21 : 8;
  s.preparePersisted();
  s.begin();
  s.run(150000);
  CHECK(s.ctl.mode() == mp::Mode::Fault && !strcmp(s.ctl.faultCode(), "GR") && s.rp.set == 0);
  s.run(600000);
  CHECK(s.ctl.mode() == mp::Mode::Fault && !strcmp(s.ctl.faultCode(), "GR"));
  // the matching grid, and an older RP2040 that doesn't say: no fault
  Sim t;
  t.preparePersisted();
  t.begin();
  t.run(150000);
  CHECK(t.ctl.mode() == mp::Mode::Run);
  mp::Message m;
  CHECK(parse(framed("I rp-0.1 por 0123456789ABCDEF"), m) == mp::ParseResult::Ok && m.info.columns == 0);
  CHECK(parse(framed("I rp-0.1 por 0123456789ABCDEF 8 8"), m) == mp::ParseResult::Ok && m.info.columns == 8 &&
        m.info.rows == 8);
}

TEST(ctl_faults_retry_and_latch) {
  Sim s;
  s.preparePersisted();
  s.begin();
  s.run(150000);
  CHECK(s.ctl.mode() == mp::Mode::Run && s.rp.colour == "green");
  int target = s.rp.set;
  // Over-current: red, retried after 5 minutes with V 0 then the target.
  s.rp.trip("OC");
  s.run(1000);
  CHECK(s.ctl.mode() == mp::Mode::Fault && !strcmp(s.ctl.faultCode(), "OC") && s.rp.colour == "red");
  size_t mark = s.rp.sent.size();
  s.run(290000);
  CHECK(s.ctl.mode() == mp::Mode::Fault);
  s.run(15000);
  CHECK(s.ctl.mode() == mp::Mode::Run);
  bool sawV0 = false, sawTarget = false;
  for (size_t i = mark; i < s.rp.sent.size(); ++i) {
    if (s.rp.sent[i] == "V 0") sawV0 = true;
    else if (sawV0 && s.rp.sent[i] == strf("V %d", target)) sawTarget = true;
  }
  CHECK(sawV0 && sawTarget);
  CHECK(s.rp.set == target && !s.rp.faulted);
  // Two more within the hour: still retried. A fourth latches.
  for (int k = 0; k < 2; ++k) {
    s.run(5000);
    s.rp.trip("SP");
    s.run(310000);
    CHECK(s.ctl.mode() == mp::Mode::Run);
  }
  s.run(5000);
  s.rp.trip("OC");
  s.run(1000);
  CHECK(s.ctl.mode() == mp::Mode::Fault && s.ctl.faultLatched());
  s.run(600000);
  CHECK(s.ctl.mode() == mp::Mode::Fault);
  s.ctl.clearFault(s.now);
  s.run(1000);
  CHECK(s.ctl.mode() == mp::Mode::Run && !s.rp.faulted);
  // No HV (NR): retried every 30 s.
  s.rp.trip("NR");
  s.run(1000);
  CHECK(s.ctl.mode() == mp::Mode::Fault);
  s.run(31000);
  CHECK(s.ctl.mode() == mp::Mode::Run);
  // The monitor lines implausible at a start (MN: the HV board or a header pin): red, retried every 30 s.
  s.rp.trip("MN");
  s.run(1000);
  CHECK(s.ctl.mode() == mp::Mode::Fault && !strcmp(s.ctl.faultCode(), "MN") && s.rp.colour == "red");
  CHECK(!strcmp(s.ctl.faultText(), "simulated") && !s.ctl.faultLatched());
  s.run(31000);
  CHECK(s.ctl.mode() == mp::Mode::Run && s.rp.set == target);
  // Stuck channel: logged, not a fault.
  s.rp.reply("F ST X7 stuck on");
  s.run(1000);
  CHECK(s.ctl.mode() == mp::Mode::Run && s.ctl.stuckCount() == 1 && !strcmp(s.ctl.lastStuck(), "X7 stuck on"));
}

TEST(ctl_fault_during_scan) {
  Sim s;
  s.rp.gapPa = s.rp.roomPa + 10300;
  s.preparePersisted();
  s.persist.pendingFillScan = true;  // a scan at boot
  s.begin();
  s.run(3000);
  CHECK(s.ctl.mode() == mp::Mode::Scan);
  s.run(120000);
  s.rp.trip("NR");  // HV lost early in the scan: no plateau yet
  s.run(1000);
  CHECK(s.ctl.mode() == mp::Mode::Fault);
  s.run(31000);
  CHECK(s.ctl.mode() == mp::Mode::Scan);  // the scan starts over
  CHECK(s.ctl.scanner().count() <= 1);
}

TEST(ctl_link_watchdog_and_reboot) {
  Sim s;
  s.preparePersisted();
  s.begin();
  s.run(150000);
  CHECK(s.ctl.linkUp() && s.ctl.mode() == mp::Mode::Run);
  // Keepalive: something valid at least every 10 s even when nothing changes.
  size_t mark = s.rp.sent.size();
  s.run(25000);
  CHECK(s.rp.countSent("D ") >= 3);
  (void)mark;
  // The RP2040 goes quiet.
  s.rp.silent = true;
  s.run(5000);
  CHECK(!s.ctl.linkUp());
  CHECK(s.noted("not answering"));
  int qs = 0;
  for (auto& l : s.rp.lost) qs += l == "Q";
  CHECK(qs >= 1);  // asking every 2 s while it is quiet
  s.rp.silent = false;
  s.rp.sent.clear();
  s.run(3000);
  CHECK(s.ctl.linkUp());
  CHECK(s.rp.countSent("M ") >= 1 && s.rp.countSent("C ") >= 1 && s.rp.countSent("D ") >= 1 &&
        s.rp.countSent("V ") >= 1);
  // The RP2040 reboots: an I line nobody asked for, HV gone. Everything is resent.
  s.rp.set = 0;
  s.rp.ramp = 0;
  s.rp.mode = 'a';
  s.rp.colour = "off";
  s.rp.us = 100;
  s.rp.reply("I rp-0.1 wdt 0123456789ABCDEF");
  s.run(1000);
  CHECK(s.ctl.rpReboots() == 1);
  CHECK(strcmp(s.ctl.rpRebootWhy(), "wdt") == 0);
  CHECK(s.ctl.rpRebootAgoMs(s.now) >= 900 && s.ctl.rpRebootAgoMs(s.now) <= 1100);
  CHECK(s.rp.set == s.ctl.hvTarget() && s.rp.set > 0);
  CHECK(s.rp.colour != "off");
}

TEST(ctl_coincidence_mode_and_settings) {
  Sim s;
  s.preparePersisted();
  s.begin();
  s.run(3000);
  CHECK(s.rp.mode == 'a' && !s.ctl.coincLights());
  s.ctl.setLedMode('c');
  s.run(100);
  CHECK(s.rp.mode == 'c' && s.ctl.coincLights());
  bool urgent;
  CHECK(s.ctl.takeDirty(&urgent) && urgent && s.persist.ledMode == 'c');
  s.ctl.setLedMode('x');  // ignored
  CHECK(s.persist.ledMode == 'c');
  s.ctl.setThreshold(150);
  s.run(100);
  CHECK(s.rp.vth == 150);
  // Fill mode switches the grid to patterns; afterwards back to 'c'.
  s.ctl.requestFill(s.now);
  s.run(2000);
  CHECK(s.rp.mode == 'p' && !s.ctl.coincLights() && s.rp.set == 0);
  s.ctl.skipFill(s.now);
  s.run(100);
  CHECK(s.rp.mode == 'c' && s.ctl.mode() == mp::Mode::Scan);
}

TEST(ctl_hv_calibration) {
  Sim s;
  s.preparePersisted();
  s.persist.hvCal = 1.025f;  // saved in NVS
  s.begin();
  s.run(3000);
  // Sent before the first V, so the HV loop never runs on the uncalibrated reading.
  int g = -1, v = -1;
  for (int i = 0; i < (int)s.rp.sent.size(); ++i) {
    if (g < 0 && s.rp.sent[i] == "G 1.0250") g = i;
    if (v < 0 && s.rp.sent[i].compare(0, 2, "V ") == 0) v = i;
  }
  CHECK(g >= 0 && v > g && fabs(s.rp.cal - 1.025) < 1e-6);
  // From the dashboard: saved at once and sent; out of range refused, nothing changed.
  bool urgent;
  s.ctl.takeDirty(&urgent);
  CHECK(s.ctl.setHvCal(0.98f));
  CHECK(s.ctl.takeDirty(&urgent) && urgent && s.persist.hvCal == 0.98f);
  s.run(100);
  CHECK(fabs(s.rp.cal - 0.98) < 1e-6 && s.noted("re-scan"));
  CHECK(!s.ctl.setHvCal(1.2f) && !s.ctl.setHvCal(0.5f) && !s.ctl.setHvCal(NAN));
  CHECK(s.persist.hvCal == 0.98f && !s.ctl.takeDirty(&urgent) && s.noted("refused"));
  // Resent with the keep-alive, and after the RP2040 reboots (it starts at 1.0), before its V.
  size_t mark = s.rp.sent.size();
  s.run(11000);
  bool resent = false;
  for (size_t i = mark; i < s.rp.sent.size(); ++i) resent |= s.rp.sent[i] == "G 0.9800";
  CHECK(resent);
  s.rp.cal = 1.0;
  s.rp.set = 0;
  s.rp.ramp = 0;
  s.rp.us = 100;
  mark = s.rp.sent.size();
  s.rp.reply("I rp-0.1 wdt 0123456789ABCDEF");
  s.run(1000);
  g = v = -1;
  for (int i = (int)mark; i < (int)s.rp.sent.size(); ++i) {
    if (g < 0 && s.rp.sent[i] == "G 0.9800") g = i;
    if (v < 0 && s.rp.sent[i].compare(0, 2, "V ") == 0) v = i;
  }
  CHECK(g >= 0 && v > g && fabs(s.rp.cal - 0.98) < 1e-6);
}

TEST(ctl_skipfill_refused_before_the_first_fill) {
  Sim s;
  s.rp.gapPa = s.rp.roomPa + 300;  // never filled: air in the gap
  s.begin();
  s.run(3000);
  CHECK(s.ctl.mode() == mp::Mode::Fill);
  s.ctl.skipFill(s.now);
  s.run(5000);
  CHECK(s.ctl.mode() == mp::Mode::Fill && s.rp.set == 0);
}

TEST(ctl_weekly_rescan) {
  Sim s;
  s.preparePersisted();
  s.persist.scanAgeS = cfg::kRescanIntervalS - 10;
  s.begin();
  s.run(5000);
  CHECK(s.ctl.mode() == mp::Mode::Run);
  s.run(7000);
  CHECK(s.ctl.mode() == mp::Mode::Scan);
  CHECK(s.noted("weekly"));
}

TEST(ctl_health_amber) {
  {  // knee drifted up 400 V since the fill
    Sim s;
    s.preparePersisted();
    s.persist.kneeDriftV = 400;
    s.begin();
    s.run(150000);
    CHECK(s.ctl.health(s.now).kneeDrift && s.rp.colour == "amber");
  }
  {  // lead lost for a day: amber after 24 h, not before
    Sim s;
    s.preparePersisted();
    s.begin();
    s.run(150000);
    // A cold snap: the gap's pressure falls under the room's, density unchanged.
    double ratio = (s.rp.roomPa + 100) / s.rp.gapPa;
    for (int i = 0; i < 600; ++i) {
      s.rp.gapPa *= pow(ratio, 1.0 / 600);
      s.rp.gapC = (s.rp.gapC + 273.15) * pow(ratio, 1.0 / 600) - 273.15;
      s.run(1000, 250);
    }
    CHECK(s.ctl.mode() == mp::Mode::Run);
    s.run(23 * 3600 * 1000ull, 1000);
    CHECK(!s.ctl.health(s.now).leadLost && s.rp.colour == "green");
    s.run(3600 * 1000ull, 1000);
    CHECK(s.ctl.health(s.now).leadLost && s.rp.colour == "amber");
  }
  {  // the rate dropped >10 % from its usual level
    Sim s;
    s.preparePersisted();
    s.persist.rateRefHz = 50;
    s.persist.rateRefFromRun = true;
    s.begin();
    s.run(6 * 3600 * 1000ull + 600000, 250);
    mp::Controller::Health h = s.ctl.health(s.now);
    printf("       6 h mean %.1f Hz against a usual 50 Hz\n", h.rate6hHz);
    CHECK(h.rate6hValid && h.rateDrop && s.rp.colour == "amber");
  }
  {  // the usual rate is learned from the first 6 h, and then a normal run stays green
    Sim s;
    s.preparePersisted();
    s.begin();
    s.run(6 * 3600 * 1000ull + 600000, 250);
    CHECK(s.persist.rateRefFromRun);
    CHECK_NEAR(s.persist.rateRefHz, 41, 1.5);
    CHECK(!s.ctl.health(s.now).rateDrop && s.rp.colour == "green");
  }
}

TEST(ctl_scan_failure_is_amber) {
  Sim s;
  s.rp.v50 = 13500;  // the gas needs more than the supply has
  s.rp.gapPa = s.rp.roomPa + 10300;
  s.persist.filled = true;
  s.persist.pendingFillScan = true;
  s.begin();
  CHECK(s.runUntil([&] { return s.ctl.mode() == mp::Mode::Run; }, 3 * 3600 * 1000ull, 50));
  CHECK(s.persist.scanFailed && !s.persist.scanOk);
  CHECK(s.persist.workV == cfg::kDefaultWorkV);
  s.run(150000);
  CHECK(s.rp.colour == "amber");
  CHECK(s.noted("no plateau"));
}

TEST(ctl_ack_errors_are_logged) {
  Sim s;
  s.preparePersisted();
  s.begin();
  s.run(2000);
  s.rp.reply("A L err ignored in mode a");
  s.run(100);
  CHECK(s.noted("refused L"));
}

int main() {
  printf("ESP32-C3 firmware host tests\n");
  RUN(proto_checksum_and_frame);
  RUN(proto_fmt64);
  RUN(proto_parse_lines);
  RUN(proto_rejects);
  RUN(proto_line_assembler);
  RUN(proto_commands);
  RUN(proto_chain_lines);
  RUN(gas_density_and_scaling);
  RUN(gas_gauge);
  RUN(gas_jump_detector);
  RUN(gas_lead_watch);
  RUN(gas_history_leak);
  RUN(scan_find_knee_clean);
  RUN(scan_full_simulation);
  RUN(scan_low_rate_and_noisy_plateau);
  RUN(scan_noise_above_the_plateau);
  RUN(scan_floor_is_not_a_plateau);
  RUN(scan_down_sweep);
  RUN(scan_no_plateau_and_unreachable);
  RUN(tsfit_basic);
  RUN(tsfit_outliers_and_jumps);
  RUN(coinc_packets);
  RUN(coinc_cells);
  RUN(coinc_engine);
  RUN(coinc_chain_clock);
  RUN(coinc_two_units_end_to_end);
  RUN(coinc_logs);
  RUN(strip_watch);
  RUN(start_kinds);
  RUN(ctl_first_fill_scan_run);
  RUN(ctl_fill_overpressure_and_bad_sensor);
  RUN(ctl_boot_straight_to_run_and_density_scaling);
  RUN(ctl_pressure_jump_enters_fill);
  RUN(ctl_boot_density_changed_while_off);
  RUN(ctl_boot_without_gap_sensor);
  RUN(ctl_drive_stall_waits_like_a_trip);
  RUN(ctl_faults_retry_and_latch);
  RUN(ctl_fault_during_scan);
  RUN(ctl_link_watchdog_and_reboot);
  RUN(ctl_coincidence_mode_and_settings);
  RUN(ctl_hv_calibration);
  RUN(ctl_skipfill_refused_before_the_first_fill);
  RUN(ctl_weekly_rescan);
  RUN(ctl_health_amber);
  RUN(ctl_scan_failure_is_amber);
  RUN(ctl_ack_errors_are_logged);
  RUN(ctl_grid_mismatch_stops_the_unit);
  printf("%d checks, %d failed\n", g_checks, g_fails);
  return g_fails ? 1 : 0;
}
