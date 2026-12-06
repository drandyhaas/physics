#include "gas.h"

#include <math.h>

#include "config.h"

namespace mp {

double gapDensity(int32_t gapPa, int32_t gapC100) {
  double tK = gapC100 / 100.0 + 273.15;
  if (tK < 100.0) tK = 100.0;  // nonsense guard
  return gapPa / tK;
}

int scaleHv(int workV, double rho, double rhoRef, int minV, int maxV) {
  double v = workV;
  if (rho > 0 && rhoRef > 0) v = workV * (rho / rhoRef);
  long r = lround(v);
  if (r < minV) r = minV;
  if (r > maxV) r = maxV;
  return (int)r;
}

const char* gaugeZoneName(GaugeZone z) {
  switch (z) {
    case GaugeZone::NoReading: return "no reading";
    case GaugeZone::Below: return "below";
    case GaugeZone::Band: return "in band";
    case GaugeZone::Above: return "above";
    case GaugeZone::Over: return "over";
  }
  return "?";
}

GaugeParams defaultGaugeParams() {
  GaugeParams p;
  p.bandLowPa = cfg::kFillBandLowPa;
  p.bandHighPa = cfg::kFillBandHighPa;
  p.overPa = cfg::kOverPressurePa;
  p.paPerRow = cfg::kGaugePaPerRow;
  p.sensorMinPa = cfg::kGapSensorMinPa;
  p.sensorMaxPa = cfg::kGapSensorMaxPa;
  return p;
}

GaugeView gaugeView(bool gapOk, int32_t gapPa, bool roomOk, int32_t roomPa, const GaugeParams& p) {
  GaugeView g;
  const uint32_t allX = cfg::kAllColumns, allY = cfg::kAllRows;
  bool offScale = !gapOk || gapPa <= p.sensorMinPa || gapPa >= p.sensorMaxPa;
  if (offScale || !roomOk) {
    g.zone = GaugeZone::NoReading;
    g.flash = true;
  } else {
    g.leadPa = gapPa - roomPa;
    if (g.leadPa >= p.overPa) {
      g.zone = GaugeZone::Over;
      g.flash = true;
    } else if (g.leadPa < p.bandLowPa) {
      g.zone = GaugeZone::Below;
    } else if (g.leadPa <= p.bandHighPa) {
      g.zone = GaugeZone::Band;
    } else {
      g.zone = GaugeZone::Above;
    }
  }
  if (g.flash) {
    g.rows = cfg::kRows;
    g.nPatterns = 1;
    g.pat[0] = {allX, allY, cfg::kGaugeBlinkMs};
    return g;
  }
  // Bar: rows 0..rows-1, rounded to the nearest row.
  int32_t lead = g.leadPa > 0 ? g.leadPa : 0;
  int rows = (int)((lead + p.paPerRow / 2) / p.paPerRow);
  if (rows > cfg::kRows) rows = cfg::kRows;
  g.rows = rows;
  // Band markers: every row whose span [i, i+1) * paPerRow meets the band.
  uint32_t band = 0;
  for (int i = 0; i < cfg::kRows; ++i) {
    int32_t lo = i * p.paPerRow, hi = (i + 1) * p.paPerRow;
    if (hi > p.bandLowPa && lo <= p.bandHighPa) band |= 1u << i;
  }
  const uint32_t inner = allX & ~(1u | (1u << (cfg::kColumns - 1)));
  const uint32_t edges = 1u | (1u << (cfg::kColumns - 1));
  g.nPatterns = 0;
  if (rows > 0) g.pat[g.nPatterns++] = {inner, (rows >= 32 ? 0xFFFFFFFFu : ((1u << rows) - 1)) & allY, 0};
  g.pat[g.nPatterns++] = {edges, band, 0};
  return g;
}

bool JumpDetector::add(int32_t gapPa, uint64_t nowMs) {
  // Drop samples older than the window.
  int keep = 0;
  for (int i = 0; i < n_; ++i) {
    if (nowMs - t_[i] <= win_) {
      p_[keep] = p_[i];
      t_[keep] = t_[i];
      ++keep;
    }
  }
  n_ = keep;
  if (n_ == kCap) {  // shouldn't happen at 1/s; drop the oldest
    for (int i = 1; i < n_; ++i) {
      p_[i - 1] = p_[i];
      t_[i - 1] = t_[i];
    }
    --n_;
  }
  p_[n_] = gapPa;
  t_[n_] = nowMs;
  ++n_;
  int32_t lo = p_[0], hi = p_[0];
  for (int i = 1; i < n_; ++i) {
    if (p_[i] < lo) lo = p_[i];
    if (p_[i] > hi) hi = p_[i];
  }
  return hi - lo > thr_;
}

void LeadWatch::add(int32_t leadPa, uint64_t nowMs) {
  if (!isLost_ && leadPa < lost_) {
    isLost_ = true;
    lostSinceMs_ = nowMs;
  } else if (isLost_ && leadPa > regain_) {
    isLost_ = false;
  }
}

LineFit fitLine(const double* x, const double* y, int n) {
  LineFit f;
  f.n = n;
  if (n < 2) return f;
  double mx = 0, my = 0;
  for (int i = 0; i < n; ++i) {
    mx += x[i];
    my += y[i];
  }
  mx /= n;
  my /= n;
  double sxx = 0, sxy = 0;
  for (int i = 0; i < n; ++i) {
    sxx += (x[i] - mx) * (x[i] - mx);
    sxy += (x[i] - mx) * (y[i] - my);
  }
  if (sxx <= 0) return f;
  f.slope = sxy / sxx;
  f.intercept = my - f.slope * mx;
  f.ok = true;
  return f;
}

void History::addPressure(bool gapOk, int32_t gapPa, int32_t gapC100, bool roomOk, int32_t roomPa,
                          int32_t roomC100, bool rhOk, int32_t rh100) {
  if (gapOk) {
    gapPaSum_ += gapPa;
    gapCSum_ += gapC100;
    ++nGap_;
  }
  if (roomOk) {
    roomPaSum_ += roomPa;
    roomCSum_ += roomC100;
    ++nRoom_;
  }
  if (rhOk) {
    rhSum_ += rh100;
    ++nRh_;
  }
}

void History::tick(uint64_t nowMs, int hvV) {
  if (!started_) {
    started_ = true;
    binStartMs_ = nowMs;
    return;
  }
  if (nowMs - binStartMs_ < kBinMs) return;
  double secs = (nowMs - binStartMs_) / 1000.0;
  HistRecord r;
  r.minute = (uint32_t)(nowMs / 60000);
  double rate = hits_ / secs * 100.0, crate = coinc_ / secs * 100.0;
  r.rate_cHz = (uint16_t)(rate > 65535 ? 65535 : lround(rate));
  r.coinc_cHz = (uint16_t)(crate > 65535 ? 65535 : lround(crate));
  r.gapPa = nGap_ ? (int32_t)lround(gapPaSum_ / nGap_) : 0;
  r.gapC100 = nGap_ ? (int16_t)lround(gapCSum_ / nGap_) : 0;
  r.roomPa = nRoom_ ? (int32_t)lround(roomPaSum_ / nRoom_) : 0;
  r.roomC100 = nRoom_ ? (int16_t)lround(roomCSum_ / nRoom_) : 0;
  r.roomRh100 = nRh_ ? (uint16_t)lround(rhSum_ / nRh_) : 0;
  r.hvV = (uint16_t)(hvV < 0 ? 0 : hvV);
  rec_[head_] = r;
  head_ = (head_ + 1) % kCap;
  if (n_ < kCap) ++n_;
  binStartMs_ = nowMs;
  hits_ = coinc_ = 0;
  gapPaSum_ = gapCSum_ = roomPaSum_ = roomCSum_ = rhSum_ = 0;
  nGap_ = nRoom_ = nRh_ = 0;
}

bool History::leakPaPerDay(double minHours, double& paPerDay) const {
  // Two passes over the records (no copies): x = days, y = the gap's
  // pressure at 20 degC, which only changes when gas leaves.
  auto use = [&](const HistRecord& r) { return r.gapPa != 0 && r.minute >= fillMinute_; };
  auto xOf = [](const HistRecord& r) { return r.minute / 1440.0; };
  auto yOf = [](const HistRecord& r) { return gapDensity(r.gapPa, r.gapC100) * 293.15; };
  int n = 0;
  double mx = 0, my = 0, first = 0, last = 0;
  for (int i = 0; i < n_; ++i) {
    const HistRecord& r = at(i);
    if (!use(r)) continue;
    if (n == 0) first = xOf(r);
    last = xOf(r);
    mx += xOf(r);
    my += yOf(r);
    ++n;
  }
  if (n < 3 || (last - first) * 24.0 < minHours) return false;
  mx /= n;
  my /= n;
  double sxx = 0, sxy = 0;
  for (int i = 0; i < n_; ++i) {
    const HistRecord& r = at(i);
    if (!use(r)) continue;
    double dx = xOf(r) - mx;
    sxx += dx * dx;
    sxy += dx * (yOf(r) - my);
  }
  if (sxx <= 0) return false;
  paPerDay = sxy / sxx;
  return true;
}

}  // namespace mp
