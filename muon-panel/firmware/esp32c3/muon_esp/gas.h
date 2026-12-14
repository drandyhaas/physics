// The gas in the gap: density, HV scaling, the fill gauge, pressure-jump
// detection, the lead over the room, and the slow history (leak rate).
//
// Plain C++, no Arduino includes.
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace mp {

// Gas density proxy P/T in Pa/K (the gap is sealed: this only changes with
// fills and leaks, not with the weather).
double gapDensity(int32_t gapPa, int32_t gapC100);

// Working point scaled with the density, keeping E/N where the last scan
// put it: V = workV * rho / rhoRef, rounded to 1 V and clamped.
int scaleHv(int workV, double rho, double rhoRef, int minV, int maxV);

// ---- The LED gauge in fill mode ------------------------------------------

enum class GaugeZone : uint8_t { NoReading, Below, Band, Above, Over };
const char* gaugeZoneName(GaugeZone z);

struct GaugeParams {
  int32_t bandLowPa, bandHighPa, overPa, paPerRow;
  int32_t sensorMinPa, sensorMaxPa;
};
GaugeParams defaultGaugeParams();

struct GaugePattern {
  uint32_t x, y, blinkMs;
};

struct GaugeView {
  GaugeZone zone = GaugeZone::NoReading;
  int32_t leadPa = 0;
  int rows = 0;       // rows lit in the bar
  bool flash = false; // the alarm flashing
  int nPatterns = 0;
  GaugePattern pat[2];
};

// Rows light from the front (row 0, the service edge) in every third
// column (3-18), 10 mbar per row; columns 0 and 21 mark the target band.
// Two patterns, which the RP2040 shows in turn (mode p). Above the
// over-pressure limit, or with the gap sensor off its scale (or missing,
// or no room reading to compare with), the alarm flashes: a lattice of
// dots over the whole grid (config.h).
GaugeView gaugeView(bool gapOk, int32_t gapPa, bool roomOk, int32_t roomPa, const GaugeParams& p);

// ---- A coupler going on: the gap pressure jumps --------------------------

class JumpDetector {
 public:
  JumpDetector(int32_t thresholdPa, uint32_t windowMs) : thr_(thresholdPa), win_(windowMs) {}
  void reset() { n_ = 0; }
  // Feed one gap pressure sample (~1/s). True if it moved more than the
  // threshold within the window.
  bool add(int32_t gapPa, uint64_t nowMs);

 private:
  static constexpr int kCap = 32;
  int32_t thr_;
  uint32_t win_;
  int32_t p_[kCap];
  uint64_t t_[kCap];
  int n_ = 0;
};

// ---- Lead over the room lost: how long, contiguously ---------------------

class LeadWatch {
 public:
  LeadWatch(int32_t lostPa, int32_t regainPa) : lost_(lostPa), regain_(regainPa) {}
  void reset() { lostSinceMs_ = 0; isLost_ = false; }
  void add(int32_t leadPa, uint64_t nowMs);
  bool lost() const { return isLost_; }
  uint64_t lostForMs(uint64_t nowMs) const { return isLost_ ? nowMs - lostSinceMs_ : 0; }

 private:
  int32_t lost_, regain_;
  bool isLost_ = false;
  uint64_t lostSinceMs_ = 0;
};

// ---- Least squares straight line ----------------------------------------

struct LineFit {
  bool ok = false;
  double slope = 0, intercept = 0;
  int n = 0;
};
LineFit fitLine(const double* x, const double* y, int n);

// ---- Slow history: one record per 10 minutes, a week deep ----------------

struct HistRecord {
  uint32_t minute;      // minutes since boot at the end of the bin
  uint16_t rate_cHz;    // local hit rate, 0.01 Hz
  uint16_t coinc_cHz;   // coincidence rate, 0.01 Hz
  int32_t gapPa;        // means over the bin (0 = no reading)
  int16_t gapC100;
  int16_t roomC100;
  int32_t roomPa;
  uint16_t roomRh100;
  uint16_t hvV;
};

class History {
 public:
  static constexpr int kCap = 1008;            // 7 days of 10-minute bins
  static constexpr uint32_t kBinMs = 600000;

  void addPressure(bool gapOk, int32_t gapPa, int32_t gapC100, bool roomOk, int32_t roomPa, int32_t roomC100,
                   bool rhOk, int32_t rh100);
  void addHit() { ++hits_; }
  void addCoinc() { ++coinc_; }
  // Call often; closes a bin every kBinMs. hvV = HV at the time.
  void tick(uint64_t nowMs, int hvV);
  // Marks the start of the leak fit (a fill): records before it are ignored.
  void markFill(uint64_t nowMs) { fillMinute_ = (uint32_t)(nowMs / 60000); }

  int size() const { return n_; }
  // i = 0 is the oldest record kept.
  const HistRecord& at(int i) const { return rec_[(head_ + kCap - n_ + i) % kCap]; }

  // Leak rate from the gap density since the last fill (at least minHours
  // of records): change of the gap's 20 degC pressure, Pa per day (negative
  // = losing gas). False if there is not enough data.
  bool leakPaPerDay(double minHours, double& paPerDay) const;

 private:
  HistRecord rec_[kCap];
  int head_ = 0, n_ = 0;
  uint64_t binStartMs_ = 0;
  bool started_ = false;
  uint32_t fillMinute_ = 0;
  // accumulators
  uint32_t hits_ = 0, coinc_ = 0;
  double gapPaSum_ = 0, gapCSum_ = 0, roomPaSum_ = 0, roomCSum_ = 0, rhSum_ = 0;
  uint32_t nGap_ = 0, nRoom_ = 0, nRh_ = 0;
};

}  // namespace mp
