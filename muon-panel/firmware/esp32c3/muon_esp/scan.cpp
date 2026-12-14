#include "scan.h"

#include <math.h>
#include <stdlib.h>

#include "config.h"
#include "gas.h"

namespace mp {

ScanParams defaultScanParams() {
  ScanParams s;
  s.stepV = cfg::kScanStepV;
  s.minV = cfg::kScanMinV;
  s.maxV = cfg::kScanMaxV;
  s.settleMs = cfg::kScanSettleMs;
  s.dwellMs = cfg::kScanDwellMs;
  s.minDwellMs = cfg::kScanMinDwellMs;
  s.lowCounts = cfg::kScanLowCounts;
  s.arriveTolV = cfg::kScanArriveTolV;
  s.unreachableMs = cfg::kScanUnreachableMs;
  s.plateauPoints = cfg::kPlateauPoints;
  s.flatTol = cfg::kPlateauFlatTol;
  s.minPlateauHz = cfg::kPlateauMinHz;
  s.kneeFraction = cfg::kKneeFraction;
  s.downUntil = cfg::kDownSweepUntil;
  s.confirmAboveKneeV = cfg::kScanConfirmAboveKneeV;
  s.maxHz = cfg::kScanMaxHz;
  return s;
}

namespace {

double sigmaOf(const ScanPoint& p) {
  double sec = p.seconds > 0 ? p.seconds : 1.0;
  return sqrt((double)(p.counts ? p.counts : 1)) / sec;
}

// Within the plateau's tolerance of m?
bool near(const ScanPoint& p, double m, const ScanParams& sp) {
  double tol = sp.flatTol * m;
  if (3 * sigmaOf(p) > tol) tol = 3 * sigmaOf(p);
  return fabs(p.rate - m) <= tol;
}

}  // namespace

bool windowIsFlat(const ScanPoint* t, int k, const ScanParams& sp, float* mean) {
  if (k < 2) return false;
  double m = 0;
  for (int i = 0; i < k; ++i) m += t[i].rate;
  m /= k;
  if (m < sp.minPlateauHz) return false;
  double xs[kMaxScanPoints], ys[kMaxScanPoints];
  for (int i = 0; i < k; ++i) {
    xs[i] = t[i].v;
    ys[i] = t[i].rate;
  }
  LineFit f = fitLine(xs, ys, k);
  if (!f.ok) return false;
  double rise = f.slope * (t[k - 1].v - t[0].v);
  if (fabs(rise) > sp.flatTol * m) return false;
  for (int i = 0; i < k; ++i)
    if (!near(t[i], m, sp)) return false;
  if (mean) *mean = (float)m;
  return true;
}

bool tailIsFlat(const ScanPoint* p, int n, const ScanParams& sp, float* plateauOut) {
  const int k = sp.plateauPoints;
  if (n < k) return false;
  return windowIsFlat(p + (n - k), k, sp, plateauOut);
}

namespace {
void smooth3(const ScanPoint* p, int n, float* s) {
  for (int i = 0; i < n; ++i) {
    float sum = p[i].rate;
    int c = 1;
    if (i > 0) { sum += p[i - 1].rate; ++c; }
    if (i < n - 1) { sum += p[i + 1].rate; ++c; }
    s[i] = sum / c;
  }
}
}  // namespace

bool findPlateau(const ScanPoint* p, int n, const ScanParams& sp, bool needRise, int* from, int* to, float* mean) {
  const int k = sp.plateauPoints;
  float s[kMaxScanPoints];
  smooth3(p, n, s);
  float maxS = 0;
  for (int i = 0; i < n; ++i)
    if (s[i] > maxS) maxS = s[i];
  int best = -1;
  float bestMean = 0;
  float minBelow = 1e30f;  // lowest smoothed rate below window i
  for (int i = 0; i + k <= n; ++i) {
    if (i > 0 && s[i - 1] < minBelow) minBelow = s[i - 1];
    float m;
    if (!windowIsFlat(p + i, k, sp, &m) || m < 0.6f * maxS) continue;
    if (needRise && !(minBelow <= sp.downUntil * m)) continue;
    if (best < 0 || m > bestMean) {
      best = i;
      bestMean = m;
    }
  }
  if (best < 0) return false;
  int f = best, t = best + k - 1;
  double m = bestMean;
  while (t + 1 < n && near(p[t + 1], m, sp)) {
    ++t;
    double sum = 0;
    for (int i = f; i <= t; ++i) sum += p[i].rate;
    m = sum / (t - f + 1);
  }
  *from = f;
  *to = t;
  *mean = (float)m;
  return true;
}

double Logistic::at(double v) const { return B + A / (1.0 + exp(-(v - c) / s)); }

namespace {

// Weighted least squares for B and A at fixed (c, s); returns chi2 (or a
// huge number if degenerate). Weights 1/sigma^2 with sigma^2 = rate/seconds.
double solveAB(const ScanPoint* p, int n, const float* w, float c, float s, double* Bout, double* Aout) {
  double sw = 0, swf = 0, swff = 0, swr = 0, swfr = 0;
  float fs[kMaxScanPoints];
  for (int i = 0; i < n; ++i) {
    float f = 1.0f / (1.0f + expf(-((float)p[i].v - c) / s));
    fs[i] = f;
    sw += w[i];
    swf += w[i] * f;
    swff += w[i] * f * f;
    swr += w[i] * p[i].rate;
    swfr += w[i] * f * p[i].rate;
  }
  double det = sw * swff - swf * swf;
  double B, A;
  if (fabs(det) < 1e-12 * sw * swff) return 1e300;
  B = (swr * swff - swf * swfr) / det;
  A = (sw * swfr - swf * swr) / det;
  if (B < 0) {  // no negative floor
    B = 0;
    A = swff > 0 ? swfr / swff : 0;
  }
  if (A <= 0) return 1e300;
  double chi2 = 0;
  for (int i = 0; i < n; ++i) {
    double r = p[i].rate - (B + A * fs[i]);
    chi2 += w[i] * r * r;
  }
  *Bout = B;
  *Aout = A;
  return chi2;
}

}  // namespace

Logistic fitLogistic(const ScanPoint* p, int n) {
  Logistic best;
  if (n < 5) return best;
  float w[kMaxScanPoints];
  for (int i = 0; i < n; ++i) {
    double sec = p[i].seconds > 0 ? p[i].seconds : 1.0;
    double var = (p[i].rate > 0.5 ? p[i].rate : 0.5) / sec;
    w[i] = (float)(1.0 / var);
  }
  const float vlo = (float)p[0].v - 500, vhi = (float)p[n - 1].v + 500;
  double bestChi = 1e300;
  auto tryAt = [&](float c, float s) {
    double B, A, chi = solveAB(p, n, w, c, s, &B, &A);
    if (chi < bestChi) {
      bestChi = chi;
      best.ok = true;
      best.B = B;
      best.A = A;
      best.c = c;
      best.s = s;
    }
  };
  // Coarse grid: c every 100 V, s from 30 V to ~1 kV in 25 % steps; then
  // two finer 11 x 11 grids around the best. ~1000 evaluations in all
  // (the ESP32-C3 has no FPU: this takes a fraction of a second, once a scan).
  for (float c = vlo; c <= vhi; c += 100)
    for (float s = 30; s <= 1000; s *= 1.25f) tryAt(c, s);
  if (!best.ok) return best;
  const float dc[2] = {20.0f, 4.0f}, ds[2] = {0.04f, 0.008f};
  for (int stage = 0; stage < 2; ++stage) {
    const float c0 = (float)best.c, s0 = (float)best.s;
    for (int i = -5; i <= 5; ++i)
      for (int j = -5; j <= 5; ++j) tryAt(c0 + dc[stage] * i, s0 * (1.0f + ds[stage] * j));
  }
  best.chi2 = bestChi;
  return best;
}

KneeResult findKnee(const ScanPoint* p, int n, const ScanParams& sp, bool fit) {
  KneeResult r;
  int from, to;
  float plateau;
  if (!findPlateau(p, n, sp, true, &from, &to, &plateau)) {
    r.why = findPlateau(p, n, sp, false, &from, &to, &plateau) ? "no rise below the plateau" : "no plateau";
    return r;
  }
  r.plateauHz = plateau;
  r.plateauFrom = from;
  r.plateauTo = to;
  const float thr = sp.kneeFraction * plateau;
  if (p[0].rate >= thr || from == 0) {
    r.why = "knee below the scan range";
    return r;
  }
  if (fit) {
    Logistic L = fitLogistic(p, to + 1);
    if (L.ok && L.A > 0) {
      // 95 % of the fitted plateau: less pulled by noise creeping in at the top.
      double top = L.A + L.B;
      double s95 = (sp.kneeFraction * top - L.B) / L.A;
      if (s95 > 0.02 && s95 < 0.999 && fabs(top / plateau - 1.0) < 0.15) {
        double v = L.c + L.s * log(s95 / (1.0 - s95));
        if (v >= p[0].v - sp.stepV && v <= p[to].v) {
          r.kneeV = (int32_t)lround(v);
          r.fitted = true;
          r.ok = true;
          r.why = "ok";
          return r;
        }
      }
    }
  }
  // Fallback: walk down the smoothed curve from the plateau.
  float s[kMaxScanPoints];
  smooth3(p, n, s);
  int hi;
  if (s[from] >= thr) {
    int i = from;
    while (i > 0 && s[i - 1] >= thr) --i;
    if (i == 0) {
      r.why = "knee below the scan range";
      return r;
    }
    hi = i;
  } else {
    int i = from;
    while (i < to && s[i] < thr) ++i;
    if (s[i] < thr) {
      r.why = "no crossing";
      return r;
    }
    hi = i;
  }
  const int lo = hi - 1;
  double dv = p[hi].v - p[lo].v, ds = s[hi] - s[lo];
  double v = ds > 1e-9 ? p[lo].v + (thr - s[lo]) / ds * dv : p[hi].v;
  r.kneeV = (int32_t)lround(v);
  r.ok = true;
  r.why = "ok";
  return r;
}

Scanner::Scanner() : sp_(defaultScanParams()) {}

const char* Scanner::phaseName() const {
  switch (phase_) {
    case Phase::Idle: return "idle";
    case Phase::Ramping: return "ramping";
    case Phase::Settling: return "settling";
    case Phase::Dwelling: return "counting";
    case Phase::Done: return "done";
  }
  return "?";
}

void Scanner::start(int32_t startV, uint64_t nowMs) {
  n_ = 0;
  down_ = false;
  plateauSeen_ = false;
  aboveRun_ = 0;
  plateau_ = 0;
  why_ = "";
  result_ = KneeResult();
  phase_ = Phase::Idle;  // ramp from wherever the HV is, at worst from 0
  if (startV < sp_.minV) startV = sp_.minV;
  if (startV > sp_.maxV) startV = sp_.maxV;
  goTo(startV, nowMs);
}

void Scanner::abort() {
  phase_ = Phase::Idle;
  target_ = 0;
}

void Scanner::goTo(int32_t v, uint64_t nowMs) {
  prevTarget_ = (phase_ == Phase::Idle || phase_ == Phase::Done) ? 0 : target_;
  target_ = v;
  phase_ = Phase::Ramping;
  phaseMs_ = nowMs;
  rampDone_ = false;
  counts_ = 0;
  // Up at <= 100 V/s, down at once; plus slack for telemetry and settling.
  int32_t up = target_ - prevTarget_;
  timeoutMs_ = (up > 0 ? (uint64_t)up * 10 : 0) + 30000;
}

void Scanner::onTelemetry(int32_t set, int32_t ramp, int32_t hv, bool on, uint64_t nowMs) {
  tSet_ = set;
  tRamp_ = ramp;
  tHv_ = hv;
  tOn_ = on;
  tMs_ = nowMs;
  haveTel_ = true;
}

void Scanner::onHit() {
  if (phase_ == Phase::Dwelling) ++counts_;
}

void Scanner::tick(uint64_t nowMs) {
  switch (phase_) {
    case Phase::Idle:
    case Phase::Done:
      return;
    case Phase::Ramping: {
      bool fresh = haveTel_ && tMs_ > phaseMs_;
      if (fresh && tSet_ == target_ && (tRamp_ == target_ || tOn_)) {
        if (!rampDone_) {
          rampDone_ = true;
          rampDoneMs_ = nowMs;
        }
        if (abs(tHv_ - target_) <= sp_.arriveTolV) {
          phase_ = Phase::Settling;
          phaseMs_ = nowMs;
          return;
        }
        if (nowMs - rampDoneMs_ > sp_.unreachableMs) {
          // The supply can't get there: that's the top of the scan.
          if (!down_) finishUp(nowMs);
          else finish("HV did not arrive");
          return;
        }
      }
      if (nowMs - phaseMs_ > timeoutMs_) {
        if (!down_) finishUp(nowMs);
        else finish("HV did not arrive");
      }
      return;
    }
    case Phase::Settling:
      if (nowMs - phaseMs_ >= sp_.settleMs) {
        phase_ = Phase::Dwelling;
        phaseMs_ = nowMs;
        counts_ = 0;
      }
      return;
    case Phase::Dwelling: {
      uint64_t el = nowMs - phaseMs_;
      if (el >= sp_.dwellMs || (el >= sp_.minDwellMs && counts_ < sp_.lowCounts)) {
        record(nowMs);
        next(nowMs);
      }
      return;
    }
  }
}

void Scanner::record(uint64_t nowMs) {
  if (n_ >= kMaxScanPoints) return;
  ScanPoint pt;
  pt.v = target_;
  pt.seconds = (float)((nowMs - phaseMs_) / 1000.0);
  if (pt.seconds <= 0) pt.seconds = 0.001f;
  pt.counts = counts_;
  pt.rate = counts_ / pt.seconds;
  // Insert, keeping the points sorted by voltage.
  int i = n_;
  while (i > 0 && pts_[i - 1].v > pt.v) {
    pts_[i] = pts_[i - 1];
    --i;
  }
  pts_[i] = pt;
  ++n_;
}

void Scanner::next(uint64_t nowMs) {
  if (down_) {
    const ScanPoint& low = pts_[0];
    // The lowest point's 3-point smoothed rate (with its one neighbour), as findPlateau judges the
    // rise: a raw rate under the cut with a smoothed one above it would leave the knee unconfirmed.
    float lowRate = n_ > 1 ? 0.5f * (pts_[0].rate + pts_[1].rate) : low.rate;
    if (n_ >= kMaxScanPoints || lowRate <= sp_.downUntil * plateau_ || low.v - sp_.stepV < sp_.minV) {
      finish("ok");
      return;
    }
    goTo(low.v - sp_.stepV, nowMs);
    return;
  }
  if (n_ >= kMaxScanPoints || target_ + sp_.stepV > sp_.maxV || pts_[n_ - 1].rate > sp_.maxHz) {
    finishUp(nowMs);
    return;
  }
  float tailMean;
  bool tailFlat = tailIsFlat(pts_, n_, sp_, &tailMean);
  if (tailFlat) plateauSeen_ = true;
  if (plateauSeen_) {
    KneeResult k = findKnee(pts_, n_, sp_, false);  // cheap estimate while sweeping
    if (k.ok) {
      // Noise turning on above the plateau: two points in a row well above it.
      const ScanPoint& top = pts_[n_ - 1];
      if (top.rate > (1 + sp_.flatTol) * k.plateauHz && top.rate - 3 * (sqrt((double)top.counts) / top.seconds) >
                                                              (1 + sp_.flatTol) * k.plateauHz)
        ++aboveRun_;
      else
        aboveRun_ = 0;
      if (aboveRun_ >= 2 || (tailFlat && target_ >= k.kneeV + sp_.confirmAboveKneeV)) {
        finishUp(nowMs);
        return;
      }
    }
  }
  goTo(target_ + sp_.stepV, nowMs);
}

void Scanner::finishUp(uint64_t nowMs) {
  int from, to;
  float pl;
  // No rise required yet: if the scan started on the plateau, the down-sweep finds it.
  if (!findPlateau(pts_, n_, sp_, false, &from, &to, &pl)) {
    finish("no plateau");
    return;
  }
  plateau_ = pl;
  const ScanPoint& low = pts_[0];
  float lowRate = n_ > 1 ? 0.5f * (pts_[0].rate + pts_[1].rate) : low.rate;
  if (n_ < kMaxScanPoints && lowRate > sp_.downUntil * pl && low.v - sp_.stepV >= sp_.minV) {
    down_ = true;
    goTo(low.v - sp_.stepV, nowMs);
    return;
  }
  finish("ok");
}

void Scanner::finish(const char* why) {
  phase_ = Phase::Done;
  why_ = why;
  result_ = findKnee(pts_, n_, sp_, true);
}

}  // namespace mp
