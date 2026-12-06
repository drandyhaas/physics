// The plateau scan (design doc §2.11, §4.7): step the HV, count hits at
// each step, find the knee (95 % of the plateau), working point above it.
//
// Plain C++, no Arduino includes.
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace mp {

struct ScanPoint {
  int32_t v;
  float rate;       // Hz
  uint32_t counts;
  float seconds;
};
constexpr int kMaxScanPoints = 64;

struct ScanParams {
  int stepV, minV, maxV;
  uint32_t settleMs, dwellMs, minDwellMs, lowCounts;
  int arriveTolV;
  uint32_t unreachableMs;
  int plateauPoints;
  float flatTol, minPlateauHz, kneeFraction, downUntil;
  int confirmAboveKneeV;  // keep sweeping until the curve is flat this far above the knee
  float maxHz;            // stop the up-sweep above this rate
};
ScanParams defaultScanParams();

struct KneeResult {
  bool ok = false;
  int32_t kneeV = 0;
  float plateauHz = 0;
  int plateauFrom = -1;  // index of the first plateau point
  int plateauTo = -1;    // ... and the last
  bool fitted = false;   // knee from the logistic fit (else from the smoothed crossing)
  const char* why = "";
};

// Are these k points flat: within flatTol of their mean (or 3 sigma of
// counting noise), no slope beyond flatTol across them, mean above
// minPlateauHz? If so, *mean = their mean.
bool windowIsFlat(const ScanPoint* p, int k, const ScanParams& sp, float* mean);

// Points sorted by voltage. Are the last plateauPoints flat?
bool tailIsFlat(const ScanPoint* p, int n, const ScanParams& sp, float* plateauOut);

// The plateau: of all flat windows of plateauPoints whose mean is at least
// 60 % of the highest (3-point smoothed) rate in the scan, the one with the
// highest mean, grown upward over the points that stay within tolerance.
// With needRise, the window must also have a point below it under
// downUntil of its mean (a real rise, not a flat noise floor).
bool findPlateau(const ScanPoint* p, int n, const ScanParams& sp, bool needRise, int* from, int* to, float* mean);

// rate(V) = B + A / (1 + exp(-(V - c) / s)), Poisson-weighted least squares
// (grid over c and s, A and B solved exactly at each). The standard shape
// of an RPC efficiency curve.
struct Logistic {
  bool ok = false;
  double B = 0, A = 0, c = 0, s = 0, chi2 = 0;
  double at(double v) const;
};
Logistic fitLogistic(const ScanPoint* p, int n);

// Knee = where the rate reaches kneeFraction of the plateau (found with
// needRise). With fit: on the logistic fitted to the points up to the end
// of the plateau, at kneeFraction of the fit's own plateau (A + B), when the
// fit is sane (A + B within 15 % of the measured plateau, knee inside the
// scan). Otherwise, or without fit: where the 3-point smoothed rate first
// reaches kneeFraction of the measured plateau walking down from it,
// interpolated between steps.
KneeResult findKnee(const ScanPoint* p, int n, const ScanParams& sp, bool fit = true);

// Runs one scan. Feed it telemetry, hits and time; send V targetV()
// whenever it changes; read result() when done().
//
// Up-sweep from the start voltage. Once a plateau shows, keep going until
// the curve is still flat confirmAboveKneeV above the knee (so the working
// point, knee + 500 V, is measured ground), or the rate climbs above the
// plateau (noise turning on), or the supply can't reach the next step, or
// maxV. If the lowest point is already near the plateau, a down-sweep below
// the start follows until the rate falls under downUntil of the plateau (or
// minV).
class Scanner {
 public:
  enum class Phase : uint8_t { Idle, Ramping, Settling, Dwelling, Done };

  explicit Scanner(const ScanParams& sp) : sp_(sp) {}
  Scanner();
  void start(int32_t startV, uint64_t nowMs);
  void abort();
  // Ends the scan now with the points so far (e.g. a fault after the plateau was found).
  void stopNow(const char* why) {
    if (active()) finish(why);
  }
  void onTelemetry(int32_t set, int32_t ramp, int32_t hv, bool on, uint64_t nowMs);
  void onHit();
  void tick(uint64_t nowMs);

  int32_t targetV() const { return target_; }
  Phase phase() const { return phase_; }
  const char* phaseName() const;
  bool active() const { return phase_ != Phase::Idle && phase_ != Phase::Done; }
  bool done() const { return phase_ == Phase::Done; }
  const ScanPoint* points() const { return pts_; }
  int count() const { return n_; }
  KneeResult result() const { return result_; }
  const char* endReason() const { return why_; }
  uint32_t dwellCounts() const { return counts_; }

 private:
  void goTo(int32_t v, uint64_t nowMs);
  void record(uint64_t nowMs);
  void next(uint64_t nowMs);
  void finishUp(uint64_t nowMs);
  void finish(const char* why);

  ScanParams sp_;
  Phase phase_ = Phase::Idle;
  bool down_ = false;
  bool plateauSeen_ = false;
  int aboveRun_ = 0;
  int32_t target_ = 0, prevTarget_ = 0;
  uint64_t phaseMs_ = 0, rampDoneMs_ = 0, timeoutMs_ = 0;
  bool rampDone_ = false;
  uint32_t counts_ = 0;
  int32_t tSet_ = -1, tRamp_ = -1, tHv_ = 0;
  bool tOn_ = false;
  uint64_t tMs_ = 0;
  bool haveTel_ = false;
  ScanPoint pts_[kMaxScanPoints];
  int n_ = 0;
  float plateau_ = 0;
  const char* why_ = "";
  KneeResult result_;
};

}  // namespace mp
