#include "web.h"

#include <Arduino.h>
#include <WebServer.h>
#include <WiFi.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "app.h"
#include "config.h"
#include "net.h"
#include "page.h"

namespace web {

namespace {

// ---------------------------------------------------------------- JSON over a fixed buffer

class Buf {
 public:
  Buf(char* b, size_t cap) : b_(b), cap_(cap) { b_[0] = 0; }
  void ch(char c) {
    if (n_ + 1 < cap_) {
      b_[n_++] = c;
      b_[n_] = 0;
    } else {
      full_ = true;
    }
  }
  void raw(const char* s) {
    while (*s) ch(*s++);
  }
  void f(const char* fmt, ...) __attribute__((format(printf, 2, 3))) {
    if (n_ + 1 >= cap_) {
      full_ = true;
      return;
    }
    va_list ap;
    va_start(ap, fmt);
    int k = vsnprintf(b_ + n_, cap_ - n_, fmt, ap);
    va_end(ap);
    if (k < 0) return;
    if ((size_t)k >= cap_ - n_) {
      n_ = cap_ - 1;
      full_ = true;
    } else {
      n_ += (size_t)k;
    }
  }
  void quoted(const char* s) {
    ch('"');
    for (; *s; ++s) {
      unsigned char c = (unsigned char)*s;
      if (c == '"' || c == '\\') {
        ch('\\');
        ch((char)c);
      } else if (c < 0x20) {
        f("\\u%04x", c);
      } else {
        ch((char)c);
      }
    }
    ch('"');
  }
  size_t len() const { return n_; }
  size_t room() const { return cap_ - n_; }
  bool full() const { return full_; }
  void truncate(size_t n) {
    if (n < n_) {
      n_ = n;
      b_[n_] = 0;
    }
  }
  const char* data() const { return b_; }

 private:
  char* b_;
  size_t cap_;
  size_t n_ = 0;
  bool full_ = false;
};

// Keys may be nullptr inside arrays.
class Json {
 public:
  explicit Json(Buf& b) : b_(b) { first_[0] = true; }
  void obj(const char* k = nullptr) { open(k, '{', '}'); }
  void arr(const char* k = nullptr) { open(k, '[', ']'); }
  void close() {
    if (d_ > 0) b_.ch(close_[d_--]);
  }
  void num(const char* k, long v) {
    pre(k);
    b_.f("%ld", v);
  }
  void unum(const char* k, unsigned long v) {
    pre(k);
    b_.f("%lu", v);
  }
  void num64(const char* k, int64_t v) {
    pre(k);
    char t[24];
    mp::fmtI64(t, sizeof t, v);
    b_.raw(t);
  }
  void real(const char* k, double v, int prec) {
    pre(k);
    if (!isfinite(v)) b_.raw("null");
    else b_.f("%.*f", prec, v);
  }
  void flag(const char* k, bool v) {
    pre(k);
    b_.raw(v ? "true" : "false");
  }
  void str(const char* k, const char* v) {
    pre(k);
    b_.quoted(v ? v : "");
  }
  void nul(const char* k) {
    pre(k);
    b_.raw("null");
  }

 private:
  void pre(const char* k) {
    if (!first_[d_]) b_.ch(',');
    first_[d_] = false;
    if (k) {
      b_.quoted(k);
      b_.ch(':');
    }
  }
  void open(const char* k, char o, char c) {
    pre(k);
    b_.ch(o);
    if (d_ + 1 < kDepth) {
      ++d_;
      first_[d_] = true;
      close_[d_] = c;
    }
  }
  static constexpr int kDepth = 8;
  Buf& b_;
  bool first_[kDepth] = {};
  char close_[kDepth] = {};
  int d_ = 0;
};

void ipStr(uint32_t ip, char* out, size_t cap) {
  snprintf(out, cap, "%u.%u.%u.%u", (unsigned)(ip & 255), (unsigned)(ip >> 8 & 255), (unsigned)(ip >> 16 & 255),
           (unsigned)(ip >> 24 & 255));
}

const char* clockName(uint8_t s) {
  return s == net::kClockTsf ? "wifi" : s == net::kClockLocal ? "own" : "none";
}

const char* unitName(uint8_t unit, char* out, size_t cap) {
  if (unit == 0) return net::unitId();
  return app::peerId(unit - 1, out, cap);
}

// ---------------------------------------------------------------- JSON bodies (call with the lock held)

void statusJson(Json& j, uint64_t now) {
  const mp::Controller& c = app::ctl;
  const mp::Persist& p = app::persist;
  net::Status ns = net::status();
  char ip[16];

  j.obj();
  j.str("unit", net::unitId());
  j.str("host", net::hostName());
  j.str("fw", cfg::kFirmwareVersion);
  j.unum("uptime", (unsigned long)(now / 1000));
  j.str("mode", mp::modeName(c.mode()));
  j.str("reason", c.modeReason());
  j.str("light", mp::lightName(c.light()));
  j.flag("blink", c.lightBlink());
  j.flag("link", c.linkUp());

  const mp::GaugeView& gv = c.gauge();
  j.obj("fill");
  j.str("zone", mp::gaugeZoneName(gv.zone));
  j.num("rows", gv.rows);
  j.unum("inBandS", (unsigned long)(c.fillInBandMs(now) / 1000));
  j.close();

  mp::TelemetryMsg t = {};
  if (c.haveTelemetry()) t = c.telemetry();
  j.obj("hv");
  j.str("state", c.haveTelemetry() ? mp::hvStateName(t.state) : "no data");
  j.num("set", t.set);
  j.num("hv", t.hv);
  j.num("i", t.i_na);
  j.num("duty", t.duty);
  j.num("vth", t.vth);
  j.num("v12", t.v12);
  j.flag("pg", t.pg);
  bool in = c.haveTelemetry() && t.inOk;
  if (in) j.num("vin", t.vin);
  else j.nul("vin");
  if (in) j.num("iin", t.iin);
  else j.nul("iin");
  if (c.haveTelemetry() && t.v5 >= 0) j.num("v5", t.v5);
  else j.nul("v5");
  j.num("vinLow", cfg::kVinLowMv);
  j.num("iinHigh", cfg::kIinHighMa);
  j.num("v5Low", cfg::kV5LowMv);
  j.num("sparks", t.sparks);
  j.num("target", c.hvTarget());
  j.close();

  bool inFault = c.mode() == mp::Mode::Fault;
  int64_t retry = c.faultRetryInMs(now);
  j.obj("fault");
  j.str("code", inFault ? c.faultCode() : "");
  j.str("text", inFault ? c.faultText() : "");
  j.flag("latched", c.faultLatched());
  j.num("retryS", retry < 0 ? -1L : (long)((retry + 999) / 1000));
  j.close();

  j.obj("gas");
  mp::PressureMsg pr = {};
  if (c.havePressure()) pr = c.pressure();
  j.flag("gapOk", pr.gapOk);
  j.num("gapPa", pr.gapPa);
  j.real("gapC", pr.gapC100 / 100.0, 2);
  j.flag("roomOk", pr.roomOk);
  j.num("roomPa", pr.roomPa);
  j.real("roomC", pr.roomC100 / 100.0, 2);
  if (pr.rhOk) j.real("rh", pr.roomRh100 / 100.0, 1);
  else j.nul("rh");
  int32_t lead = 0;
  bool haveLead = c.lead(&lead);
  if (haveLead) j.num("leadPa", lead);
  else j.nul("leadPa");
  if (c.densityValid() && p.rhoRef > 0) j.real("densityRel", c.density() / p.rhoRef, 5);
  else j.nul("densityRel");
  double leak = 0;
  if (app::history.leakPaPerDay(12.0, leak)) {
    j.real("leakPaDay", leak, 1);
    if (haveLead && lead > 0 && leak < -1.0) j.real("leadDays", lead / -leak, 1);
    else j.nul("leadDays");
  } else {
    j.nul("leakPaDay");
    j.nul("leadDays");
  }
  j.close();

  mp::Controller::Health h = c.health(now);
  j.obj("health");
  j.flag("kneeDrift", h.kneeDrift);
  j.num("kneeDriftV", p.kneeDriftV);
  j.flag("rateDrop", h.rateDrop);
  if (h.rate6hValid) j.real("rate6h", h.rate6hHz, 2);
  else j.nul("rate6h");
  if (p.rateRefHz > 0) j.real("rateRef", p.rateRefHz, 2);
  else j.nul("rateRef");
  j.flag("leadLost", h.leadLost);
  j.unum("leadLostS", (unsigned long)(h.leadLostMs / 1000));
  j.flag("scanFailed", h.scanFailed);
  j.close();

  j.obj("persist");
  j.flag("filled", p.filled);
  j.unum("fills", p.fills);
  j.flag("scanOk", p.scanOk);
  j.unum("scanAgeS", p.scanAgeS);
  j.num("knee", p.kneeV);
  j.real("plateau", p.plateauHz, 2);
  j.num("work", p.workV);
  j.real("rhoRef", p.rhoRef, 3);
  j.close();

  const mp::Scanner& sc = c.scanner();
  j.obj("scan");
  j.num("target", sc.targetV());
  j.str("phase", sc.phaseName());
  j.num("points", sc.count());
  j.unum("counts", sc.dwellCounts());
  j.close();

  j.obj("rates");
  j.real("r10", app::rate.rate(10), 2);
  j.real("r60", app::rate.rate(60), 2);
  j.real("c10", app::coincRate.rate(10), 3);
  j.real("c60", app::coincRate.rate(60), 3);
  j.unum("total", app::linkStats.hits);
  j.close();

  ipStr(ns.ip, ip, sizeof ip);
  j.obj("net");
  j.str("state", ns.state);
  j.str("ssid", ns.ssid);
  j.str("ip", ip);
  j.flag("sta", ns.staUp);
  j.flag("ap", ns.apUp);
  j.num("rssi", ns.rssi);
  j.num("channel", ns.channel);
  j.num("clients", ns.apClients);
  j.flag("espnow", ns.nowUp);
  j.unum("tx", ns.nowTx);
  j.unum("txFail", ns.nowTxFail);
  j.unum("rx", ns.nowRx);
  j.unum("rxDrop", ns.nowRxDropped);
  j.close();

  j.obj("sync");
  j.str("source", clockName(app::syncStats.source));
  j.num("pairs", app::fit.ready() ? app::fit.count() : 0);
  j.real("ppm", app::fit.ppm(), 2);
  j.real("rmsUs", app::fit.rmsUs(), 1);
  j.unum("resets", app::fit.resets());
  j.unum("paired", app::syncStats.paired);
  j.unum("unpaired", app::syncStats.unpaired);
  j.unum("rejected", app::syncStats.rejected);
  j.unum("badEdges", app::syncStats.badEdge);
  j.unum("pulses", ns.pulses);
  j.close();

  j.obj("chain");  // the wired chain (PROTOCOL.md "The chain")
  j.flag("on", app::inChain(now));
  j.num("pos", app::chain.msg.pos);
  j.num("panels", app::chain.have ? app::chain.msg.panels : 1);
  j.flag("in", app::chain.msg.in);
  j.flag("out", app::chain.msg.out);
  j.flag("clk", app::chain.msg.clk);
  j.unum("tx", app::chain.tx);
  j.unum("rx", app::chain.rx);
  j.unum("bad", app::chain.bad);
  j.unum("dup", app::chain.dup);
  j.close();

  j.arr("units");
  for (int i = 0; i < mp::CoincEngine::kMaxPeers; ++i) {
    if (!app::coinc.peerActive(i, now, 60000)) continue;
    const mp::CoincEngine::Peer& pe = app::coinc.peer(i);
    char id[8];
    j.obj();
    j.num("i", i + 1);
    j.str("id", app::peerId(i, id, sizeof id));
    ipStr(pe.haveStatus ? pe.status.ip : 0, ip, sizeof ip);
    j.str("ip", ip);
    j.str("mode", pe.haveStatus ? mp::modeName((mp::Mode)pe.status.mode) : "?");
    j.str("light", pe.haveStatus ? mp::lightName((mp::Light)pe.status.light) : "off");
    j.num("hv", pe.haveStatus ? pe.status.hvV : 0);
    bool in = pe.haveStatus && pe.status.vinMv;
    if (in) j.num("vin", pe.status.vinMv);
    else j.nul("vin");
    if (in) j.num("iin", pe.status.iinMa);
    else j.nul("iin");
    j.real("rate", pe.haveStatus ? pe.status.rateHz : 0, 2);
    j.real("crate", pe.haveStatus ? pe.status.coincHz : 0, 3);
    j.flag("synced", pe.haveStatus && (pe.status.flags & 1));
    j.flag("chain", pe.chainMs && now - pe.chainMs <= cfg::kChainStaleMs);
    j.unum("hits", pe.hits);
    j.unum("coinc", pe.coinc);
    j.real("age", (now - pe.lastMs) / 1000.0, 1);
    j.unum("lost", pe.lostPkts);
    j.close();
  }
  j.close();

  j.obj("dt");
  j.arr("bins");
  const uint32_t* hist = app::coinc.dtHistogram();
  for (int i = 0; i < mp::CoincEngine::kDtBins; ++i) j.unum(nullptr, hist[i]);
  j.close();
  j.num("binUs", (long)app::coinc.dtBinUs());
  j.num("winUs", (long)app::coinc.options().windowUs);
  j.unum("matched", app::coinc.matched());
  j.close();

  char led[2] = {p.ledMode, 0};
  j.obj("settings");
  j.str("led", led);
  j.flag("xy", p.xyMatch);
  j.num("vth", p.thresholdMv);
  j.real("hvcal", p.hvCal, 4);
  j.str("ssid", p.ssid);
  j.close();

  j.obj("lines");
  j.unum("ok", app::linkStats.ok);
  j.unum("bad", app::linkStats.bad);
  j.unum("sent", app::linkStats.sent);
  j.close();

  j.obj("rp");
  j.str("ver", c.haveInfo() ? c.info().ver : "");
  j.str("reset", c.haveInfo() ? c.info().reset : "");
  j.str("uid", c.haveInfo() ? c.info().uid : "");
  j.unum("reboots", c.rpReboots());
  int64_t ago = c.rpRebootAgoMs(now);
  if (ago >= 0) j.unum("rebootAgoS", (unsigned long)(ago / 1000));
  else j.nul("rebootAgoS");
  j.str("rebootWhy", c.rpRebootWhy());
  j.unum("stuck", c.stuckCount());
  j.close();

  j.obj("esp");  // why this ESP32 started, and its brownouts and crashes since the last "forget"
  j.str("start", mp::startName(app::espStart));
  j.unum("brownouts", app::persist.brownouts);
  j.unum("crashes", app::persist.crashes);
  j.unum("amberS", cfg::kRestartAmberS);
  j.close();

  const mp::StripWatch& sw = app::strips;
  j.obj("strips");  // the dead and noisy strip check (config.h)
  j.unum("window", cfg::kStripWindowHits);
  j.unum("count", sw.count());
  j.unum("windows", sw.windows());
  j.flag("judged", sw.judged());
  j.unum("median", sw.median());
  j.unum("quietX", sw.quietX());
  j.unum("quietY", sw.quietY());
  j.unum("noisyX", sw.noisyX());
  j.unum("noisyY", sw.noisyY());
  j.close();

  j.arr("log");
  for (int i = 0; i < app::events.n; ++i) {
    const app::EventLog::Line& l = app::events.at(i);
    j.arr();
    j.unum(nullptr, l.seq);
    j.unum(nullptr, l.upS);
    j.str(nullptr, l.text);
    j.close();
  }
  j.close();
  j.close();
}

void scanJson(Json& j) {
  const mp::Scanner& sc = app::ctl.scanner();
  const mp::Persist& p = app::persist;
  bool live = app::ctl.mode() == mp::Mode::Scan && (sc.active() || sc.count() > 0);
  j.obj();
  j.flag("live", live);
  j.arr("points");
  if (live) {
    for (int i = 0; i < sc.count(); ++i) {
      const mp::ScanPoint& q = sc.points()[i];
      j.arr();
      j.num(nullptr, q.v);
      j.real(nullptr, q.rate, 3);
      j.real(nullptr, q.seconds, 1);
      j.close();
    }
  } else {
    for (int i = 0; i < p.nCurve; ++i) {
      j.arr();
      j.num(nullptr, p.curve[i].v);
      j.real(nullptr, p.curve[i].rate, 3);
      j.num(nullptr, p.curve[i].seconds);
      j.close();
    }
  }
  j.close();
  if (!live && p.scanOk) {
    j.num("knee", p.kneeV);
    j.num("work", p.workV);
    j.real("plateau", p.plateauHz, 2);
  } else {
    j.nul("knee");
    j.nul("work");
    j.nul("plateau");
  }
  j.close();
}

// ---------------------------------------------------------------- HTTP

WebServer server(cfg::kHttpPort);
char jbuf[14 * 1024];          // the web task's response buffer
mp::LoggedHit liveHits[96];    // ... and its hit copy

void sendJson(size_t len) {
  server.sendHeader("Cache-Control", "no-store");
  server.send_P(200, "application/json", jbuf, len);
}

void handleRoot() { server.send_P(200, "text/html; charset=utf-8", kPage, sizeof kPage - 1); }

void handleStatus() {
  Buf b(jbuf, sizeof jbuf);
  {
    app::Guard g;
    Json j(b);
    statusJson(j, app::nowMs());
  }
  sendJson(b.len());
}

void handleLive() {
  uint32_t since = (uint32_t)strtoul(server.arg("since").c_str(), nullptr, 10);
  Buf b(jbuf, sizeof jbuf);
  {
    app::Guard g;
    uint32_t first = 0;
    int k = app::hits.since(since, liveHits, (int)(sizeof liveHits / sizeof liveHits[0]), &first);
    uint32_t last = k ? liveHits[k - 1].seq : app::hits.lastSeq();
    Json j(b);
    j.obj();
    j.unum("seq", last);
    j.real("rate", app::rate.rate(10), 2);
    j.flag("more", last < app::hits.lastSeq());
    j.arr("hits");
    for (int i = 0; i < k; ++i) {
      j.arr();
      j.num(nullptr, liveHits[i].unit);
      j.num(nullptr, liveHits[i].flags);
      j.unum(nullptr, liveHits[i].x);
      j.unum(nullptr, liveHits[i].y);
      j.close();
    }
    j.close();
    j.close();
  }
  sendJson(b.len());
}

void handleMap() {
  Buf b(jbuf, sizeof jbuf);
  {
    app::Guard g;
    Json j(b);
    j.obj();
    j.unum("total", app::hitMap.total());
    j.arr("cells");
    for (int r = 0; r < mp::HitMap::kRows; ++r) {
      j.arr();
      for (int c = 0; c < mp::HitMap::kCols; ++c) j.unum(nullptr, app::hitMap.at(r, c));
      j.close();
    }
    j.close();
    j.arr("x");  // hits on each strip, the other layer fired or not
    for (int c = 0; c < mp::HitMap::kCols; ++c) j.unum(nullptr, app::hitMap.onX(c));
    j.close();
    j.arr("y");
    for (int r = 0; r < mp::HitMap::kRows; ++r) j.unum(nullptr, app::hitMap.onY(r));
    j.close();
    j.close();
  }
  sendJson(b.len());
}

void handleScan() {
  Buf b(jbuf, sizeof jbuf);
  {
    app::Guard g;
    Json j(b);
    scanJson(j);
  }
  sendJson(b.len());
}

// 1008 records is ~50 KB of CSV: sent in chunks, the lock held only while
// each chunk is formatted.
void handleHistory() {
  server.sendHeader("Cache-Control", "no-store");
  server.setContentLength(CONTENT_LENGTH_UNKNOWN);
  server.send(200, "text/csv", "");
  static const char kHead[] =
      "minute,rate_cHz,coinc_cHz,gap_Pa,gap_cC,room_Pa,room_cC,room_rh_x100,hv_V\n"
      "# minute: minutes since this unit started, at the end of the 10-minute bin; cHz = 0.01 Hz; cC = 0.01 degC; "
      "Pa 0 = no reading\n";
  server.sendContent(kHead, sizeof kHead - 1);
  uint32_t after = 0;
  for (;;) {
    Buf b(jbuf, sizeof jbuf);
    int k = 0;
    {
      app::Guard g;
      for (int i = 0; i < app::history.size() && k < 64; ++i) {
        const mp::HistRecord& r = app::history.at(i);
        if (r.minute <= after) continue;
        b.f("%lu,%u,%u,%ld,%d,%ld,%d,%u,%u\n", (unsigned long)r.minute, (unsigned)r.rate_cHz,
            (unsigned)r.coinc_cHz, (long)r.gapPa, (int)r.gapC100, (long)r.roomPa, (int)r.roomC100,
            (unsigned)r.roomRh100, (unsigned)r.hvV);
        after = r.minute;
        ++k;
      }
    }
    if (!k) break;
    server.sendContent(b.data(), b.len());
  }
  server.sendContent("");
}

void reply(bool ok, const char* text) {
  server.sendHeader("Cache-Control", "no-store");
  server.send(ok ? 200 : 400, "text/plain", text);
}

void handleSet() {
  bool restart = false, bad = false;
  {
    app::Guard g;
    mp::Persist& p = app::persist;
    if (server.hasArg("led")) {
      String v = server.arg("led");
      if (v.length() == 1) app::ctl.setLedMode(v[0]);
    }
    if (server.hasArg("xy")) {
      p.xyMatch = server.arg("xy").toInt() != 0;
      app::settingsChanged();
    }
    if (server.hasArg("vth")) app::ctl.setThreshold((int)server.arg("vth").toInt());
    if (server.hasArg("hvcal")) bad = !app::ctl.setHvCal(server.arg("hvcal").toFloat());
    if (server.hasArg("ssid")) {
      String ssid = server.arg("ssid");
      String pass = server.arg("pass");
      ssid.trim();
      // A blank password for the network already saved keeps the saved one.
      bool keepPass = pass.length() == 0 && ssid == String(p.ssid);
      strncpy(p.ssid, ssid.c_str(), sizeof p.ssid - 1);
      p.ssid[sizeof p.ssid - 1] = 0;
      if (!keepPass) {
        strncpy(p.pass, pass.c_str(), sizeof p.pass - 1);
        p.pass[sizeof p.pass - 1] = 0;
      }
      char msg[96];
      snprintf(msg, sizeof msg, "Wi-Fi set to \"%.32s\" from the dashboard; restarting", p.ssid[0] ? p.ssid : "(MuonPanel)");
      app::events.add((uint32_t)(app::nowMs() / 1000), msg);
      app::settingsChanged();
      app::requestRestart(false);
      restart = true;
    }
  }
  if (bad) reply(false, "hvcal must be 0.90-1.10");
  else reply(true, restart ? "saved; restarting" : "ok");
}

void handleDo() {
  String what = server.arg("what");
  bool ok = true;
  {
    app::Guard g;
    uint64_t now = app::nowMs();
    if (what == "rescan") app::ctl.requestRescan(now);
    else if (what == "fill") app::ctl.requestFill(now);
    else if (what == "skipfill") app::ctl.skipFill(now);
    else if (what == "clearfault") app::ctl.clearFault(now);
    else if (what == "resetmap") {
      app::hitMap.clear();
      app::coinc.clearHistogram();
    } else if (what == "reboot") app::requestRestart(false);
    else if (what == "forget") app::requestRestart(true);
    else ok = false;
  }
  reply(ok, ok ? "ok" : "unknown action");
}

void handleNotFound() { server.send(404, "text/plain", "not found"); }

void webTask(void*) {
  server.on("/", HTTP_GET, handleRoot);
  server.on("/api/status", HTTP_GET, handleStatus);
  server.on("/api/live", HTTP_GET, handleLive);
  server.on("/api/map", HTTP_GET, handleMap);
  server.on("/api/scan", HTTP_GET, handleScan);
  server.on("/api/history", HTTP_GET, handleHistory);
  server.on("/api/set", HTTP_POST, handleSet);
  server.on("/api/do", HTTP_POST, handleDo);
  server.onNotFound(handleNotFound);
  server.begin();
  for (;;) {
    server.handleClient();
    vTaskDelay(pdMS_TO_TICKS(2));
  }
}

// ---------------------------------------------------------------- the TCP stream

WiFiServer streamServer(cfg::kStreamPort);

struct StreamClient {
  WiFiClient c;
  bool used = false;
  uint32_t hitSeq = 0, evSeq = 0, pSeq = 0, tSeq = 0;
};
StreamClient clients[cfg::kMaxStreamClients];
char sbuf[6 * 1024];
mp::LoggedHit streamHits[40];

// Appends the client's new records (lock held). Stops early when the
// buffer is nearly full; the rest goes next time.
void fillStream(StreamClient& sc, Buf& b, uint64_t now) {
  const double up = now / 1000.0;
  for (int i = 0; i < app::events.n; ++i) {
    const app::EventLog::Line& l = app::events.at(i);
    if (l.seq <= sc.evSeq) continue;
    if (b.room() < 300) return;
    Json j(b);
    j.obj();
    j.str("type", "log");
    j.real("up", l.upS, 0);
    j.str("text", l.text);
    j.close();
    b.ch('\n');
    sc.evSeq = l.seq;
  }
  if (sc.pSeq != app::pSeq && app::ctl.havePressure() && b.room() > 300) {
    sc.pSeq = app::pSeq;
    const mp::PressureMsg& pr = app::ctl.pressure();
    int32_t lead = 0;
    Json j(b);
    j.obj();
    j.str("type", "env");
    j.real("up", up, 1);
    if (pr.gapOk) {
      j.num("gapPa", pr.gapPa);
      j.real("gapC", pr.gapC100 / 100.0, 2);
    } else {
      j.nul("gapPa");
      j.nul("gapC");
    }
    if (pr.roomOk) {
      j.num("roomPa", pr.roomPa);
      j.real("roomC", pr.roomC100 / 100.0, 2);
    } else {
      j.nul("roomPa");
      j.nul("roomC");
    }
    if (pr.rhOk) j.real("rh", pr.roomRh100 / 100.0, 1);
    else j.nul("rh");
    if (app::ctl.lead(&lead)) j.num("leadPa", lead);
    else j.nul("leadPa");
    j.str("mode", mp::modeName(app::ctl.mode()));
    j.close();
    b.ch('\n');
  }
  if (sc.tSeq != app::tSeq && app::ctl.haveTelemetry() && b.room() > 300) {
    sc.tSeq = app::tSeq;
    const mp::TelemetryMsg& t = app::ctl.telemetry();
    Json j(b);
    j.obj();
    j.str("type", "hv");
    j.real("up", up, 1);
    j.str("state", mp::hvStateName(t.state));
    j.num("set", t.set);
    j.num("hv", t.hv);
    j.num("i_nA", t.i_na);
    if (t.inOk) {
      j.num("vin_mV", t.vin);
      j.num("iin_mA", t.iin);
    }
    if (t.v5 >= 0) j.num("v5_mV", t.v5);
    j.num("target", app::ctl.hvTarget());
    j.str("fault", t.fault);
    j.num("sparks", t.sparks);
    j.str("mode", mp::modeName(app::ctl.mode()));
    j.close();
    b.ch('\n');
  }
  uint32_t first = 0;
  int k = app::hits.since(sc.hitSeq, streamHits, (int)(sizeof streamHits / sizeof streamHits[0]), &first);
  if (k && first > sc.hitSeq + 1 && b.room() > 100) {  // the reader fell behind the 512-hit log
    Json j(b);
    j.obj();
    j.str("type", "lost");
    j.unum("hits", first - sc.hitSeq - 1);
    j.close();
    b.ch('\n');
  }
  for (int i = 0; i < k; ++i) {
    if (b.room() < 220) break;
    const mp::LoggedHit& h = streamHits[i];
    char id[8];
    Json j(b);
    j.obj();
    j.str("type", "hit");
    j.str("unit", unitName(h.unit, id, sizeof id));
    j.num64("tsf", h.tsf);
    if (h.unit == 0) j.num64("t", (int64_t)h.t);
    j.unum("x", h.x);
    j.unum("y", h.y);
    j.num("n", h.n);
    j.flag("synced", (h.flags & mp::kHitSynced) != 0);  // on a shared clock: the Wi-Fi TSF, or with
    j.flag("chain", (h.flags & mp::kHitChain) != 0);      // chain, the wired chain's
    j.flag("ownClock", (h.flags & mp::kHitLocalClock) != 0);
    j.flag("coinc", (h.flags & mp::kHitCoinc) != 0);
    j.close();
    b.ch('\n');
    sc.hitSeq = h.seq;
  }
  if (b.full()) {  // never send half a record
    const char* d = b.data();
    size_t n = b.len();
    while (n && d[n - 1] != '\n') --n;
    b.truncate(n);
  }
}

void streamTask(void*) {
  streamServer.begin();
  for (;;) {
    WiFiClient nc = streamServer.accept();
    if (nc) {
      int slot = -1;
      for (int i = 0; i < cfg::kMaxStreamClients; ++i)
        if (!clients[i].used) slot = i;
      if (slot < 0) {
        nc.print("{\"type\":\"busy\",\"text\":\"too many stream clients\"}\n");
        nc.stop();
      } else {
        StreamClient& sc = clients[slot];
        sc.c = nc;
        sc.c.setNoDelay(true);
        sc.used = true;
        Buf b(sbuf, sizeof sbuf);
        {
          app::Guard g;
          sc.hitSeq = app::hits.lastSeq();
          sc.evSeq = app::events.seq;
          sc.pSeq = app::pSeq - 1;  // send the current readings straight away
          sc.tSeq = app::tSeq - 1;
          Json j(b);
          j.obj();
          j.str("type", "hello");
          j.str("unit", net::unitId());
          j.str("fw", cfg::kFirmwareVersion);
          j.num("columns", cfg::kColumns);
          j.num("rows", cfg::kRows);
          j.str("note", "x bit k = column k (left to right), y bit k = row k (row 0 at the service edge); tsf in us");
          j.close();
          b.ch('\n');
        }
        sc.c.write((const uint8_t*)b.data(), b.len());
      }
    }
    bool busy = false;
    for (int i = 0; i < cfg::kMaxStreamClients; ++i) {
      StreamClient& sc = clients[i];
      if (!sc.used) continue;
      if (!sc.c.connected()) {
        sc.c.stop();
        sc.used = false;
        continue;
      }
      while (sc.c.available() > 0) sc.c.read();  // nothing to read; keep the buffer empty
      Buf b(sbuf, sizeof sbuf);
      {
        app::Guard g;
        fillStream(sc, b, app::nowMs());
      }
      if (!b.len()) continue;
      busy = true;
      // Blocks this task (not the main loop) if the laptop is slow; a
      // client that stops reading is dropped.
      size_t w = sc.c.write((const uint8_t*)b.data(), b.len());
      if (w != b.len()) {
        sc.c.stop();
        sc.used = false;
      }
    }
    vTaskDelay(pdMS_TO_TICKS(busy ? 5 : 20));
  }
}

}  // namespace

void begin() {
  xTaskCreate(webTask, "web", 8192, nullptr, 1, nullptr);
  xTaskCreate(streamTask, "stream", 6144, nullptr, 1, nullptr);
}

}  // namespace web
