#include "controller.h"

#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace mp {

const char* modeName(Mode m) {
  switch (m) {
    case Mode::Boot: return "boot";
    case Mode::Fill: return "fill";
    case Mode::Scan: return "scan";
    case Mode::Run: return "run";
    case Mode::Fault: return "fault";
  }
  return "?";
}

const char* startName(StartKind k) {
  switch (k) {
    case StartKind::PowerOn: return "power on";
    case StartKind::Brownout: return "brownout";
    case StartKind::Crash: return "crash";
    case StartKind::Restart: return "restart";
    case StartKind::Reset: return "reset by the RP2040";
    case StartKind::Other: break;
  }
  return "other";
}

bool countStart(Persist& p, StartKind k) {
  if (k == StartKind::Brownout) ++p.brownouts;
  else if (k == StartKind::Crash) ++p.crashes;
  else return false;
  return true;
}

const char* lightName(Light l) {
  switch (l) {
    case Light::Off: return "off";
    case Light::Green: return "green";
    case Light::Blue: return "blue";
    case Light::Amber: return "amber";
    case Light::Red: return "red";
  }
  return "off";
}

namespace {

// A supply that can't reach its set-point (DS) would trip again on every retry: wait as for the trips.
bool isLongFault(const char* c) {
  return !strcmp(c, "OV") || !strcmp(c, "OC") || !strcmp(c, "SP") || !strcmp(c, "DS");
}

void copyStr(char* dst, size_t cap, const char* src) {
  size_t n = strlen(src);
  if (n >= cap) n = cap - 1;
  memcpy(dst, src, n);
  dst[n] = 0;
}

int round100(double v) { return (int)lround(v / 100.0) * 100; }

int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

}  // namespace

Controller::Controller(Out& out, Persist& p) : out_(out), p_(p) {}

// ---------------------------------------------------------------- entry points

void Controller::begin(uint64_t nowMs) {
  now_ = nowMs;
  mode_ = Mode::Boot;
  modeSinceMs_ = nowMs;
  copyStr(reason_, sizeof reason_, "waiting for the RP2040");
  lastRxMs_ = nowMs;
  lastAgeMs_ = nowMs;
  curMinStartMs_ = nowMs;
  sendQ(nowMs);
}

void Controller::onMessage(const Message& m, uint64_t nowMs) {
  now_ = nowMs;
  lastRxMs_ = nowMs;
  if (!linkUp_) {
    linkUp_ = true;
    linkUpSinceMs_ = nowMs;
    presSinceLink_ = false;
    notef("%s", everLinked_ ? "RP2040 answering again" : "RP2040 link up");
    everLinked_ = true;
    reassert(nowMs);
  }
  switch (m.kind) {
    case MsgKind::Info: {
      bool expected = qPending_ && nowMs - lastQMs_ <= cfg::kQReplyWindowMs;
      bool first = !haveInfo_;
      info_ = m.info;
      haveInfo_ = true;
      if (expected) qPending_ = false;
      if (first) notef("RP2040 firmware %s, reset cause %s", info_.ver, info_.reset);
      else if (!expected) rpRebooted(info_.reset, nowMs);
      // The RP2040 says its board's grid (the full unit's 22 x 21, or the Mini's 8 x 8): this firmware must be
      // built for the same one (config.h, MUON_MINI), or every hit map, coincidence and gauge would be wrong.
      if (info_.columns && (info_.columns != cfg::kColumns || info_.rows != cfg::kRows) &&
          strcmp(faultCode_, "GR") != 0) {
        char t[120];
        snprintf(t, sizeof t, "the readout board has %d x %d strips, this ESP32 firmware is built for %d x %d: "
                 "flash the matching build", info_.columns, info_.rows, cfg::kColumns, cfg::kRows);
        enterFault("GR", t, nowMs);
        faultLatched_ = true;   // no retry clears it: a firmware build does
      }
      break;
    }
    case MsgKind::Hit:
      onHit();
      break;
    case MsgKind::Telemetry:
      onTelemetry(m.tel, nowMs);
      break;
    case MsgKind::Pressure:
      onPressure(m.pres, nowMs);
      break;
    case MsgKind::Fault:
      if (!strcmp(m.fault.code, "ST")) {
        ++stuckCount_;
        copyStr(lastStuck_, sizeof lastStuck_, m.fault.text);
        notef("stuck channel (masked 1 s): %s", m.fault.text);
      } else {
        enterFault(m.fault.code, m.fault.text[0] ? m.fault.text : "tripped", nowMs);
      }
      break;
    case MsgKind::Ack:
      if (!m.ack.ok) notef("RP2040 refused %c: %s", m.ack.letter, m.ack.text);
      break;
    case MsgKind::Sync:   // the clock fit and the chain are app.cpp's
    case MsgKind::Chain:
    case MsgKind::Net:
    case MsgKind::None:
      break;
  }
}

void Controller::onHit() {
  scanner_.onHit();
  ++curMinCount_;
}

void Controller::tick(uint64_t nowMs) {
  now_ = nowMs;
  // Link watchdog: the RP2040 sends T twice a second.
  if (linkUp_ && nowMs - lastRxMs_ > cfg::kLinkTimeoutMs) {
    linkUp_ = false;
    notef("RP2040 not answering");
    if (mode_ == Mode::Scan) scanner_.abort();  // restarted when it is back
  }
  if (!linkUp_ && nowMs - lastQMs_ >= cfg::kLinkQueryMs) sendQ(nowMs);

  // Powered time since the last scan (the weekly re-scan).
  if (nowMs - lastAgeMs_ >= 1000) {
    uint32_t s = (uint32_t)((nowMs - lastAgeMs_) / 1000);
    p_.scanAgeS += s;
    lastAgeMs_ += (uint64_t)s * 1000;
    ageSinceSaveS_ += s;
    if (ageSinceSaveS_ >= 3600) {
      ageSinceSaveS_ = 0;
      markDirty(false);
    }
  }

  if (!linkUp_) {
    computeLight(nowMs);
    return;
  }

  switch (mode_) {
    case Mode::Boot:
      decideAtBoot(nowMs);
      break;
    case Mode::Fill:
      if (bandTiming_ && nowMs - presMs_ > 3000) bandTiming_ = false;  // readings stopped
      if (bandTiming_ && nowMs - bandSinceMs_ >= cfg::kFillHoldMs) exitFill("held in the target band for a minute", nowMs);
      break;
    case Mode::Scan:
      if (!scanner_.active() && !scanner_.done()) startScan("restarting the scan", nowMs);
      scanner_.tick(nowMs);
      if (scanner_.done()) finishScan(nowMs);
      else wantV_ = scanner_.targetV();
      break;
    case Mode::Run: {
      int v = runTarget();
      if (wantV_ < 0 || abs(v - wantV_) >= cfg::kHvDeadbandV) wantV_ = v;
      if (p_.scanAgeS >= cfg::kRescanIntervalS) startScan("weekly re-scan", nowMs);
      break;
    }
    case Mode::Fault:
      if (faultRetryInMs(nowMs) == 0) retryFault(nowMs);
      break;
  }
  healthTick(nowMs);
  computeLight(nowMs);
  applyOutputs(nowMs);
}

// ---------------------------------------------------------------- actions

void Controller::setLedMode(char m) {
  if (m != 'a' && m != 'c' && m != 'o') return;
  if (p_.ledMode != m) {
    p_.ledMode = m;
    markDirty(true);
  }
}

void Controller::setThreshold(int mv) {
  mv = clampi(mv, 10, 1000);
  if (p_.thresholdMv != mv) {
    p_.thresholdMv = mv;
    markDirty(true);
  }
  keepaliveSent_ = false;  // D goes out with the next tick
}

bool Controller::setHvCal(float cal) {
  if (!(cal >= cfg::kHvCalMin && cal <= cfg::kHvCalMax)) {
    notef("HV calibration %.4f refused: it must be %.2f-%.2f", (double)cal, (double)cfg::kHvCalMin,
          (double)cfg::kHvCalMax);
    return false;
  }
  if (p_.hvCal != cal) {
    notef("HV calibration %.4f -> %.4f: the same target is now a different real voltage, so re-scan",
          (double)p_.hvCal, (double)cal);
    p_.hvCal = cal;
    markDirty(true);
  }
  calSent_ = false;  // G goes out with the next tick
  return true;
}

void Controller::requestRescan(uint64_t nowMs) {
  if (mode_ == Mode::Run || mode_ == Mode::Scan) startScan("requested from the dashboard", nowMs);
  else notef("re-scan not possible in %s mode", modeName(mode_));
}

void Controller::requestFill(uint64_t nowMs) {
  if (mode_ != Mode::Fill) enterFill("requested from the dashboard", nowMs);
}

void Controller::skipFill(uint64_t nowMs) {
  if (mode_ != Mode::Fill) return;
  // A unit that has never been filled still has air in the gap, which breaks down below the
  // scan's 8 kV start: the discharges would age the bakelite. Only a filled unit may skip.
  if (!p_.filled) {
    notef("fill mode kept: this unit has never been filled");
    return;
  }
  exitFill("skipped from the dashboard", nowMs);
}

void Controller::clearFault(uint64_t nowMs) {
  faultLatched_ = false;
  memset(longRetries_, 0, sizeof longRetries_);
  if (mode_ == Mode::Fault) retryFault(nowMs);
}

bool Controller::takeDirty(bool* urgent) {
  bool d = dirty_;
  if (urgent) *urgent = dirtyUrgent_;
  dirty_ = dirtyUrgent_ = false;
  return d;
}

// ---------------------------------------------------------------- views

bool Controller::lead(int32_t* leadPa) const {
  int32_t room;
  if (!havePres_ || !pres_.gapOk || !roomReading(&room, now_)) return false;
  if (leadPa) *leadPa = pres_.gapPa - room;
  return true;
}

Controller::Health Controller::health(uint64_t nowMs) const {
  Health h;
  h.scanFailed = p_.scanFailed;
  h.kneeDrift = p_.scanOk && p_.kneeFillV > 0 && p_.kneeDriftV > cfg::kKneeDriftAmberV;
  uint32_t sum = 0;
  int nv = 0;
  for (int i = 0; i < minN_; ++i)
    if (minValid_[i]) {
      sum += minCount_[i];
      ++nv;
    }
  if (nv >= kMinBins * 5 / 6) {
    h.rate6hValid = true;
    h.rate6hHz = sum / (nv * 60.0f);
  }
  h.rateDrop = p_.rateRefFromRun && h.rate6hValid && h.rate6hHz < (1.0f - cfg::kRateDropAmber) * p_.rateRefHz;
  h.leadLostMs = leadWatch_.lostForMs(nowMs);
  h.leadLost = h.leadLostMs >= (uint64_t)cfg::kLeadLostAmberS * 1000ull;
  return h;
}

int64_t Controller::faultRetryInMs(uint64_t nowMs) const {
  if (mode_ != Mode::Fault || faultLatched_) return -1;
  if (!strcmp(faultCode_, "SN") && !(havePres_ && pres_.gapOk)) return -1;  // wait for the sensor
  uint64_t delay = isLongFault(faultCode_) ? cfg::kRetryLongMs : cfg::kRetryShortMs;
  uint64_t el = nowMs - faultSinceMs_;
  return el >= delay ? 0 : (int64_t)(delay - el);
}

// ---------------------------------------------------------------- modes

void Controller::setMode(Mode m, const char* reason, uint64_t nowMs) {
  mode_ = m;
  modeSinceMs_ = nowMs;
  copyStr(reason_, sizeof reason_, reason);
  notef("mode %s: %s", modeName(m), reason);
}

void Controller::decideAtBoot(uint64_t nowMs) {
  if (!presSinceLink_) {
    if (nowMs - linkUpSinceMs_ > 10000) enterFault("NP", "no P lines from the RP2040", nowMs);
    return;
  }
  if (!pres_.gapOk) {
    enterFault("SN", "no gap pressure sensor", nowMs);
    return;
  }
  if (!p_.filled) {
    enterFill("never filled", nowMs);
    return;
  }
  double rho = gapDensity(pres_.gapPa, pres_.gapC100);
  if (p_.rhoRef > 0 && fabs(rho / p_.rhoRef - 1.0) > cfg::kBootDensityChange) {
    notef("gap density %.1f%% off the last scan's", (rho / p_.rhoRef - 1.0) * 100.0);
    enterFill("the gap changed while the unit was off", nowMs);
    return;
  }
  if (p_.pendingFillScan) startScan("first scan after a fill", nowMs);
  else if (!p_.scanOk) startScan("no good scan yet", nowMs);
  else if (p_.scanAgeS >= cfg::kRescanIntervalS) startScan("weekly re-scan", nowMs);
  else enterRun("start-up", nowMs);
}

void Controller::enterFill(const char* reason, uint64_t nowMs) {
  if (mode_ == Mode::Scan) scanner_.abort();
  setMode(Mode::Fill, reason, nowMs);
  bandTiming_ = false;
  wantV_ = 0;
  if (linkUp_) {
    sendV(0, nowMs);
    sendM('p');
    if (havePres_) refreshGauge(nowMs);
  }
}

void Controller::exitFill(const char* reason, uint64_t nowMs) {
  p_.filled = true;
  ++p_.fills;
  p_.pendingFillScan = true;
  markDirty(true);
  if (linkUp_) sendL(0, 0, 0, 0);  // clear the gauge; the LED mode follows in applyOutputs
  bandTiming_ = false;
  jump_.reset();
  leadWatch_.reset();
  rhoN_ = rhoHead_ = 0;  // new gas: forget the old density
  rhoSum_ = 0;
  notef("fill done: %s", reason);
  startScan("after a fill", nowMs);
}

void Controller::startScan(const char* reason, uint64_t nowMs) {
  int start = cfg::kScanStartV;
  if (p_.scanOk && p_.kneeV > 0) {
    double k = p_.kneeV;
    if (rhoN_ > 0 && p_.rhoRef > 0) k *= density() / p_.rhoRef;
    start = round100(k - cfg::kScanBelowKneeV);
  }
  start = clampi(start, cfg::kScanMinV, cfg::kScanMaxV - cfg::kScanStepV);
  scanRhoSum_ = 0;
  scanRhoN_ = 0;
  setMode(Mode::Scan, reason, nowMs);
  scanner_.start(start, nowMs);
  wantV_ = scanner_.targetV();
}

void Controller::finishScan(uint64_t nowMs) {
  KneeResult r = scanner_.result();
  int n = scanner_.count();
  const ScanPoint* pts = scanner_.points();
  p_.nCurve = (uint8_t)(n > kMaxScanPoints ? kMaxScanPoints : n);
  for (int i = 0; i < p_.nCurve; ++i) {
    p_.curve[i].v = (uint16_t)pts[i].v;
    p_.curve[i].seconds = (uint16_t)(pts[i].seconds > 65535 ? 65535 : pts[i].seconds + 0.5f);
    p_.curve[i].rate = pts[i].rate;
  }
  double rhoScan = scanRhoN_ ? scanRhoSum_ / scanRhoN_ : density();
  if (r.ok) {
    p_.kneeV = r.kneeV;
    p_.workV = r.kneeV + cfg::kWorkAboveKneeV;
    if (p_.workV > cfg::kWorkMaxV) p_.workV = cfg::kWorkMaxV;
    p_.rhoRef = (float)rhoScan;
    p_.plateauHz = r.plateauHz;
    p_.rateRefHz = r.plateauHz;
    p_.rateRefFromRun = false;
    p_.scanOk = true;
    p_.scanFailed = false;
    if (p_.pendingFillScan || p_.kneeFillV <= 0 || p_.rhoFill <= 0) {
      p_.kneeFillV = r.kneeV;
      p_.rhoFill = (float)rhoScan;
      p_.pendingFillScan = false;
    }
    p_.kneeDriftV = rhoScan > 0 ? (int32_t)lround(r.kneeV * (p_.rhoFill / rhoScan) - p_.kneeFillV) : 0;
    notef("scan: knee %d V, plateau %.1f Hz, working point %d V (knee drift since the fill %+d V)", (int)r.kneeV,
          r.plateauHz, (int)p_.workV, (int)p_.kneeDriftV);
  } else {
    p_.scanFailed = true;
    if (!p_.scanOk) {
      p_.workV = cfg::kDefaultWorkV;
      p_.rhoRef = (float)rhoScan;
    }
    notef("scan found no plateau (%s; %s): top up", scanner_.endReason(), r.why);
  }
  p_.scanAgeS = 0;
  ageSinceSaveS_ = 0;
  markDirty(true);
  enterRun(r.ok ? "scan done" : "scan failed", nowMs);
}

int Controller::runTarget() const {
  int work = p_.workV > 0 ? p_.workV : cfg::kDefaultWorkV;
  if (rhoN_ > 0 && p_.rhoRef > 0) return scaleHv(work, density(), p_.rhoRef, cfg::kWorkMinV, cfg::kWorkMaxV);
  return clampi(work, cfg::kWorkMinV, cfg::kWorkMaxV);
}

void Controller::enterRun(const char* reason, uint64_t nowMs) {
  setMode(Mode::Run, reason, nowMs);
  minN_ = minHead_ = 0;
  curMinCount_ = 0;
  curMinValid_ = false;
  curMinStartMs_ = nowMs;
  wantV_ = runTarget();
}

void Controller::enterFault(const char* code, const char* text, uint64_t nowMs) {
  if (mode_ == Mode::Fill) {  // the HV is off anyway
    notef("fault %s in fill mode: %s", code, text);
    return;
  }
  if (mode_ == Mode::Fault) {
    copyStr(faultCode_, sizeof faultCode_, code);
    copyStr(faultText_, sizeof faultText_, text);
    faultSinceMs_ = nowMs;
    return;
  }
  if (mode_ == Mode::Scan) {
    // Tripped near the top after the plateau was already found: keep it.
    KneeResult r = findKnee(scanner_.points(), scanner_.count(), defaultScanParams());
    if (r.ok) {
      scanner_.stopNow("stopped by a fault");
      finishScan(nowMs);
    } else {
      scanner_.abort();
    }
  }
  returnMode_ = mode_ == Mode::Scan ? Mode::Scan : (mode_ == Mode::Boot ? Mode::Boot : Mode::Run);
  copyStr(faultCode_, sizeof faultCode_, code);
  copyStr(faultText_, sizeof faultText_, text);
  faultSinceMs_ = nowMs;
  if (isLongFault(code)) {
    int recent = 0;
    for (uint64_t t : longRetries_)
      if (t && nowMs - t < 3600000ull) ++recent;
    faultLatched_ = recent >= cfg::kMaxLongRetriesPerHour;
  }
  char why[120];
  snprintf(why, sizeof why, "%s %s%s", code, text, faultLatched_ ? " (too often: clear it from the dashboard)" : "");
  setMode(Mode::Fault, why, nowMs);
  wantV_ = -1;
}

void Controller::retryFault(uint64_t nowMs) {
  if (isLongFault(faultCode_)) {
    int oldest = 0;
    for (int i = 1; i < cfg::kMaxLongRetriesPerHour; ++i)
      if (longRetries_[i] < longRetries_[oldest]) oldest = i;
    longRetries_[oldest] = nowMs;
  }
  notef("clearing fault %s and trying again", faultCode_);
  if (linkUp_) sendV(0, nowMs);  // V 0 clears the RP2040's fault
  graceUntilMs_ = nowMs + cfg::kFaultGraceMs;
  switch (returnMode_) {
    case Mode::Scan:
      startScan("re-scan after a fault", nowMs);
      break;
    case Mode::Boot:
      setMode(Mode::Boot, "start-up, after a fault", nowMs);
      wantV_ = -1;
      presSinceLink_ = false;
      linkUpSinceMs_ = nowMs;
      break;
    default:
      enterRun("after a fault", nowMs);
      break;
  }
}

void Controller::reassert(uint64_t nowMs) {
  (void)nowMs;
  sentMode_ = 0;
  sentV_ = -1;
  lightSent_ = false;
  keepaliveSent_ = false;
  calSent_ = false;
  vMismatch_ = 0;
}

void Controller::rpRebooted(const char* why, uint64_t nowMs) {
  if (lastRebootMs_ && nowMs - lastRebootMs_ < 3000) return;
  lastRebootMs_ = nowMs;
  ++rpReboots_;
  copyStr(rebootWhy_, sizeof rebootWhy_, why);
  notef("RP2040 restarted (%s)", why);
  reassert(nowMs);
  if (mode_ == Mode::Scan) scanner_.abort();  // its HV went to 0: start the scan again
}

// ---------------------------------------------------------------- inputs

void Controller::onTelemetry(const TelemetryMsg& t, uint64_t nowMs) {
  if (haveTel_ && t.t < tel_.t) rpRebooted("its clock went back", nowMs);
  tel_ = t;
  haveTel_ = true;
  telMs_ = nowMs;
  scanner_.onTelemetry(t.set, t.ramp, t.hv, t.state == HvState::On, nowMs);
  if (t.state == HvState::Fault && mode_ != Mode::Fault && mode_ != Mode::Fill && nowMs >= graceUntilMs_) {
    enterFault(t.fault[0] ? t.fault : "??", "the RP2040 reports a fault", nowMs);
    return;
  }
  // The RP2040's target should be ours; if two reports in a row disagree, resend.
  if (mode_ != Mode::Fault && t.state != HvState::Fault && sentV_ >= 0 && nowMs >= graceUntilMs_) {
    if (t.set != sentV_) {
      if (++vMismatch_ >= 2 && nowMs - lastVSendMs_ >= 5000) {
        notef("RP2040 target is %d V, expected %d V: resending", (int)t.set, sentV_);
        sentV_ = -1;
        vMismatch_ = 0;
      }
    } else {
      vMismatch_ = 0;
    }
  }
}

void Controller::onPressure(const PressureMsg& p, uint64_t nowMs) {
  pres_ = p;
  havePres_ = true;
  presMs_ = nowMs;
  presSinceLink_ = true;
  if (p.roomOk) {
    lastRoomPa_ = p.roomPa;
    lastRoomMs_ = nowMs;
    haveRoom_ = true;
  }
  if (p.gapOk) {
    double rho = gapDensity(p.gapPa, p.gapC100);
    if (rhoN_ == kRhoN) rhoSum_ -= rhoRing_[rhoHead_];
    else ++rhoN_;
    rhoRing_[rhoHead_] = rho;
    rhoSum_ += rho;
    rhoHead_ = (rhoHead_ + 1) % kRhoN;
    if (mode_ == Mode::Scan) {
      scanRhoSum_ += rho;
      ++scanRhoN_;
    }
    if (mode_ != Mode::Fill) {
      bool jumped = jump_.add(p.gapPa, nowMs);
      if (jumped && (mode_ == Mode::Run || mode_ == Mode::Scan || mode_ == Mode::Fault)) {
        jump_.reset();
        enterFill("the gap pressure jumped (a coupler went on)", nowMs);
        return;
      }
    }
  }
  int32_t room;
  if (mode_ != Mode::Fill && p.gapOk && roomReading(&room, nowMs)) leadWatch_.add(p.gapPa - room, nowMs);
  if (mode_ == Mode::Fill) refreshGauge(nowMs);
}

bool Controller::roomReading(int32_t* roomPa, uint64_t nowMs) const {
  if (havePres_ && pres_.roomOk) {
    *roomPa = pres_.roomPa;
    return true;
  }
  if (haveRoom_ && nowMs - lastRoomMs_ <= cfg::kRoomStaleMs) {
    *roomPa = lastRoomPa_;
    return true;
  }
  return false;
}

void Controller::refreshGauge(uint64_t nowMs) {
  int32_t room = 0;
  bool roomOk = roomReading(&room, nowMs);
  gauge_ = gaugeView(pres_.gapOk, pres_.gapPa, roomOk, room, defaultGaugeParams());
  if (gauge_.zone == GaugeZone::Band) {
    if (!bandTiming_ || abs(gauge_.leadPa - bandRefLead_) > cfg::kFillStablePa) {
      bandTiming_ = true;
      bandSinceMs_ = nowMs;
      bandRefLead_ = gauge_.leadPa;
    }
  } else {
    bandTiming_ = false;
  }
  if (!linkUp_) return;
  if (sentMode_ != 'p') sendM('p');  // L is ignored in modes a and o
  sendL(0, 0, 0, 0);
  for (int i = 0; i < gauge_.nPatterns; ++i)
    sendL(gauge_.pat[i].x, gauge_.pat[i].y, cfg::kGaugeHoldMs, gauge_.pat[i].blinkMs);
}

// ---------------------------------------------------------------- health, light, outputs

void Controller::healthTick(uint64_t nowMs) {
  bool hvOk = mode_ == Mode::Run && haveTel_ && tel_.state == HvState::On && nowMs - telMs_ < 3000;
  if (!hvOk) curMinValid_ = false;
  if (nowMs - curMinStartMs_ < 60000) return;
  minCount_[minHead_] = (uint16_t)(curMinCount_ > 65535 ? 65535 : curMinCount_);
  minValid_[minHead_] = curMinValid_;
  minHead_ = (minHead_ + 1) % kMinBins;
  if (minN_ < kMinBins) ++minN_;
  curMinCount_ = 0;
  curMinValid_ = hvOk;
  curMinStartMs_ = nowMs;
  if (mode_ == Mode::Run && !p_.rateRefFromRun && minN_ == kMinBins) {
    Health h = health(nowMs);
    if (h.rate6hValid) {
      p_.rateRefHz = h.rate6hHz;
      p_.rateRefFromRun = true;
      markDirty(true);
      notef("usual rate set to %.1f Hz (6 h mean)", h.rate6hHz);
    }
  }
}

void Controller::computeLight(uint64_t nowMs) {
  Light l = Light::Blue;
  bool b = true;
  switch (mode_) {
    case Mode::Boot:
    case Mode::Scan:
      break;
    case Mode::Fill:
      switch (gauge_.zone) {
        case GaugeZone::NoReading:
        case GaugeZone::Over: l = Light::Red; b = true; break;
        case GaugeZone::Above: l = Light::Amber; b = true; break;
        case GaugeZone::Band: l = Light::Green; b = false; break;
        case GaugeZone::Below: l = Light::Amber; b = false; break;
      }
      break;
    case Mode::Fault:
      l = Light::Red;
      b = false;
      break;
    case Mode::Run:
      if (haveTel_ && tel_.state == HvState::Ramp) {
        l = Light::Blue;
        b = true;
      } else {
        l = health(nowMs).amber() ? Light::Amber : Light::Green;
        b = false;
      }
      break;
  }
  light_ = l;
  blink_ = b;
}

void Controller::applyOutputs(uint64_t nowMs) {
  if (!linkUp_) return;
  char wantM = mode_ == Mode::Fill ? 'p' : p_.ledMode;
  if (wantM != sentMode_) sendM(wantM);
  // G before any V (the RP2040 starts at 1.0 after each reboot), and again with each keep-alive.
  if (!calSent_ || nowMs - lastKeepaliveMs_ >= cfg::kKeepaliveMs) sendG();
  if (mode_ != Mode::Fault && wantV_ >= 0 && wantV_ != sentV_) sendV(wantV_, nowMs);
  if (!lightSent_ || light_ != sentLight_ || blink_ != sentBlink_ || nowMs - lightSentMs_ >= cfg::kLightRefreshMs) {
    sendC();
    lightSentMs_ = nowMs;
  }
  if (!keepaliveSent_ || nowMs - lastKeepaliveMs_ >= cfg::kKeepaliveMs) sendD(nowMs);
}

// ---------------------------------------------------------------- senders

void Controller::sendV(int v, uint64_t nowMs) {
  char b[24];
  if (cmdV(b, sizeof b, v)) out_.send(b);
  sentV_ = v;
  lastVSendMs_ = nowMs;
  vMismatch_ = 0;
}

void Controller::sendG() {
  char b[24];
  if (cmdG(b, sizeof b, p_.hvCal)) out_.send(b);
  calSent_ = true;
}

void Controller::sendM(char m) {
  char b[8];
  if (cmdM(b, sizeof b, m)) out_.send(b);
  sentMode_ = m;
}

void Controller::sendC() {
  char b[24];
  if (cmdC(b, sizeof b, lightName(light_), blink_)) out_.send(b);
  sentLight_ = light_;
  sentBlink_ = blink_;
  lightSent_ = true;
}

void Controller::sendD(uint64_t nowMs) {
  char b[16];
  if (cmdD(b, sizeof b, p_.thresholdMv)) out_.send(b);
  lastKeepaliveMs_ = nowMs;
  keepaliveSent_ = true;
}

void Controller::sendQ(uint64_t nowMs) {
  char b[4];
  if (cmdQ(b, sizeof b)) out_.send(b);
  lastQMs_ = nowMs;
  qPending_ = true;
}

void Controller::sendL(uint32_t x, uint32_t y, uint32_t holdMs, uint32_t blinkMs) {
  char b[48];
  if (cmdL(b, sizeof b, x, y, holdMs, blinkMs)) out_.send(b);
}

void Controller::notef(const char* fmt, ...) {
  char b[160];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(b, sizeof b, fmt, ap);
  va_end(ap);
  out_.note(b);
}

}  // namespace mp
