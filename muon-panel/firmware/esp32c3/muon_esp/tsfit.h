// Maps the RP2040's microsecond counter onto the shared Wi-Fi TSF clock
// (PROTOCOL.md "Time"): TSF = a + b*t, least squares over the last few
// (t, TSF) pairs from the once-a-second sync pulse.
//
// Plain C++, no Arduino includes.
#pragma once
#include <stdint.h>

namespace mp {

class TsfFit {
 public:
  static constexpr int kMaxPairs = 32;

  TsfFit(int pairs, int64_t outlierUs, int outliersToReset, double maxPpm);
  TsfFit();

  void reset();
  // Adds the pair seen at one sync edge. Returns false if it was rejected
  // as an outlier. Two outliers in a row mean a clock jumped (TSF re-sync,
  // RP2040 reboot): the fit restarts from the newest pair.
  bool add(uint64_t t, int64_t tsf);

  bool ready() const { return n_ > 0; }  // can convert (offset only with one pair)
  int count() const { return n_; }
  // TSF at RP2040 time t (extrapolated from the latest pair).
  int64_t toTsf(uint64_t t) const;
  double ppm() const { return c_ * 1e6; }       // b - 1, in ppm
  double rmsUs() const { return rms_; }          // fit residual
  uint32_t resets() const { return resets_; }
  uint32_t outliers() const { return outliersTotal_; }

 private:
  void refit();

  int cap_;
  int64_t outlierUs_;
  int outliersToReset_;
  double maxPpm_;
  uint64_t t_[kMaxPairs];
  int64_t s_[kMaxPairs];
  int head_ = 0, n_ = 0;
  // Fit relative to the newest pair: tsf = sRef + dt + d + c*dt, dt = t - tRef.
  uint64_t tRef_ = 0;
  int64_t sRef_ = 0;
  double c_ = 0, d_ = 0, rms_ = 0;
  int outlierRun_ = 0;
  uint32_t resets_ = 0, outliersTotal_ = 0;
};

}  // namespace mp
