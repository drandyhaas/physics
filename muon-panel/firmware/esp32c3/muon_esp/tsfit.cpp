#include "tsfit.h"

#include <math.h>

#include "config.h"

namespace mp {

TsfFit::TsfFit(int pairs, int64_t outlierUs, int outliersToReset, double maxPpm)
    : cap_(pairs < 1 ? 1 : (pairs > kMaxPairs ? kMaxPairs : pairs)),
      outlierUs_(outlierUs),
      outliersToReset_(outliersToReset),
      maxPpm_(maxPpm) {}

TsfFit::TsfFit() : TsfFit(cfg::kFitPairs, cfg::kFitOutlierUs, cfg::kFitOutliersToReset, cfg::kFitMaxPpm) {}

void TsfFit::reset() {
  head_ = n_ = 0;
  c_ = d_ = rms_ = 0;
  outlierRun_ = 0;
}

int64_t TsfFit::toTsf(uint64_t t) const {
  double dt = (double)(int64_t)(t - tRef_);
  return sRef_ + (int64_t)(t - tRef_) + (int64_t)llround(d_ + c_ * dt);
}

bool TsfFit::add(uint64_t t, int64_t tsf) {
  if (n_ > 0) {
    // A pair must move forward on both clocks.
    const int newest = (head_ + cap_ - 1) % cap_;
    bool backwards = t <= t_[newest] || tsf <= s_[newest];
    int64_t err = tsf - toTsf(t);
    if (backwards || err > outlierUs_ || err < -outlierUs_) {
      ++outliersTotal_;
      if (++outlierRun_ < outliersToReset_ && !backwards) return false;
      reset();
      ++resets_;
    }
  }
  outlierRun_ = 0;
  t_[head_] = t;
  s_[head_] = tsf;
  head_ = (head_ + 1) % cap_;
  if (n_ < cap_) ++n_;
  refit();
  if (fabs(c_) * 1e6 > maxPpm_) {  // a nonsense slope: start again from this pair
    reset();
    ++resets_;
    t_[0] = t;
    s_[0] = tsf;
    head_ = 1 % cap_;
    n_ = 1;
    refit();
  }
  return true;
}

void TsfFit::refit() {
  const int newest = (head_ + cap_ - 1) % cap_;
  tRef_ = t_[newest];
  sRef_ = s_[newest];
  if (n_ == 1) {
    c_ = d_ = rms_ = 0;
    return;
  }
  // y = (tsf - sRef) - (t - tRef): the departure from slope 1, small.
  double mx = 0, my = 0;
  double xs[kMaxPairs], ys[kMaxPairs];
  for (int i = 0; i < n_; ++i) {
    int k = (head_ + cap_ - n_ + i) % cap_;
    double dx = (double)(int64_t)(t_[k] - tRef_);
    double dy = (double)(s_[k] - sRef_) - dx;
    xs[i] = dx;
    ys[i] = dy;
    mx += dx;
    my += dy;
  }
  mx /= n_;
  my /= n_;
  double sxx = 0, sxy = 0;
  for (int i = 0; i < n_; ++i) {
    sxx += (xs[i] - mx) * (xs[i] - mx);
    sxy += (xs[i] - mx) * (ys[i] - my);
  }
  c_ = sxx > 0 ? sxy / sxx : 0;
  d_ = my - c_ * mx;
  double ss = 0;
  for (int i = 0; i < n_; ++i) {
    double r = ys[i] - (d_ + c_ * xs[i]);
    ss += r * r;
  }
  rms_ = sqrt(ss / n_);
}

}  // namespace mp
