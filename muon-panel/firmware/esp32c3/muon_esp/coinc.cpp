#include "coinc.h"

#include "config.h"

#include <string.h>

namespace mp {

namespace {

void put16(uint8_t* p, uint16_t v) {
  p[0] = (uint8_t)v;
  p[1] = (uint8_t)(v >> 8);
}
void put24(uint8_t* p, uint32_t v) {
  p[0] = (uint8_t)v;
  p[1] = (uint8_t)(v >> 8);
  p[2] = (uint8_t)(v >> 16);
}
void put32(uint8_t* p, uint32_t v) {
  for (int i = 0; i < 4; ++i) p[i] = (uint8_t)(v >> (8 * i));
}
void put64(uint8_t* p, uint64_t v) {
  for (int i = 0; i < 8; ++i) p[i] = (uint8_t)(v >> (8 * i));
}
uint16_t get16(const uint8_t* p) { return (uint16_t)(p[0] | (p[1] << 8)); }
uint32_t get24(const uint8_t* p) { return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16); }
uint32_t get32(const uint8_t* p) {
  uint32_t v = 0;
  for (int i = 0; i < 4; ++i) v |= (uint32_t)p[i] << (8 * i);
  return v;
}
uint64_t get64(const uint8_t* p) {
  uint64_t v = 0;
  for (int i = 0; i < 8; ++i) v |= (uint64_t)p[i] << (8 * i);
  return v;
}
void putF(uint8_t* p, float f) {
  uint32_t u;
  memcpy(&u, &f, 4);
  put32(p, u);
}
float getF(const uint8_t* p) {
  uint32_t u = get32(p);
  float f;
  memcpy(&f, &u, 4);
  return f;
}
void header(uint8_t* out, uint8_t type, uint16_t seq, uint8_t count) {
  out[0] = kPktMagic0;
  out[1] = kPktMagic1;
  out[2] = kPktVersion;
  out[3] = type;
  put16(out + 4, seq);
  out[6] = count;
  out[7] = 0;
}

}  // namespace

size_t encodeHits(uint16_t seq, const NetHit* h, size_t n, uint8_t* out, size_t cap) {
  if (n > kHitsPerPkt) n = kHitsPerPkt;
  size_t len = kPktHeader + n * kPktHitSize;
  if (len > cap) return 0;
  header(out, kPktHits, seq, (uint8_t)n);
  for (size_t i = 0; i < n; ++i) {
    uint8_t* p = out + kPktHeader + i * kPktHitSize;
    put64(p, (uint64_t)h[i].tsf);
    put24(p + 8, h[i].x & 0x3FFFFF);
    put24(p + 11, h[i].y & 0x1FFFFF);
    p[14] = h[i].n;
    p[15] = h[i].flags & kHitClockBits;  // coincidence is the receiver's call
  }
  return len;
}

size_t encodeStatus(uint16_t seq, const UnitStatus& s, uint8_t* out, size_t cap) {
  size_t len = kPktHeader + kPktStatusBody;
  if (len > cap) return 0;
  header(out, kPktStatus, seq, 1);
  uint8_t* p = out + kPktHeader;
  p[0] = s.mode;
  p[1] = s.light;
  p[2] = s.flags;
  p[3] = 0;
  put16(p + 4, s.hvV);
  put16(p + 6, s.unitId);
  putF(p + 8, s.rateHz);
  putF(p + 12, s.coincHz);
  put32(p + 16, s.ip);
  put32(p + 20, (uint32_t)s.leadPa);
  put16(p + 24, s.vinMv);
  put16(p + 26, s.iinMa);
  return len;
}

int decodePacket(const uint8_t* in, size_t len, uint16_t& seq, NetHit* hits, size_t& nHits, UnitStatus& st) {
  nHits = 0;
  if (len < kPktHeader || in[0] != kPktMagic0 || in[1] != kPktMagic1 || in[2] != kPktVersion) return 0;
  seq = get16(in + 4);
  uint8_t count = in[6];
  if (in[3] == kPktHits) {
    if (count > kHitsPerPkt || len != kPktHeader + count * kPktHitSize) return 0;
    for (size_t i = 0; i < count; ++i) {
      const uint8_t* p = in + kPktHeader + i * kPktHitSize;
      hits[i].tsf = (int64_t)get64(p);
      hits[i].x = get24(p + 8) & 0x3FFFFF;
      hits[i].y = get24(p + 11) & 0x1FFFFF;
      hits[i].n = p[14];
      hits[i].flags = p[15] & kHitClockBits;
    }
    nHits = count;
    return kPktHits;
  }
  if (in[3] == kPktStatus) {
    if (len < kPktHeader + kPktStatusBodyMin) return 0;
    const uint8_t* p = in + kPktHeader;
    st.mode = p[0];
    st.light = p[1];
    st.flags = p[2];
    st.hvV = get16(p + 4);
    st.unitId = get16(p + 6);
    st.rateHz = getF(p + 8);
    st.coincHz = getF(p + 12);
    st.ip = get32(p + 16);
    st.leadPa = (int32_t)get32(p + 20);
    bool withInput = len >= kPktHeader + kPktStatusBody;  // older firmware stops at leadPa
    st.vinMv = withInput ? get16(p + 24) : 0;
    st.iinMa = withInput ? get16(p + 26) : 0;
    return kPktStatus;
  }
  return 0;
}

uint32_t dilate(uint32_t mask, int tol, int nbits) {
  uint32_t all = nbits >= 32 ? 0xFFFFFFFFu : ((1u << nbits) - 1);
  uint32_t r = mask & all;
  for (int k = 1; k <= tol; ++k) r |= (mask << k) | (mask >> k);
  return r & all;
}

bool cellsMatch(const NetHit& a, const NetHit& b, int tol) {
  return (dilate(a.x, tol, cfg::kColumns) & b.x) != 0 && (dilate(a.y, tol, cfg::kRows) & b.y) != 0;
}

int CoincEngine::peerFor(const uint8_t mac[6], uint64_t nowMs, uint32_t timeoutMs) {
  int freeSlot = -1;
  for (int i = 0; i < kMaxPeers; ++i) {
    if (peers_[i].used && !memcmp(peers_[i].mac, mac, 6)) return i;
    if (freeSlot < 0 && (!peers_[i].used || nowMs - peers_[i].lastMs > timeoutMs)) freeSlot = i;
  }
  if (freeSlot < 0) return -1;
  Peer& p = peers_[freeSlot];
  p = Peer();
  p.used = true;
  memcpy(p.mac, mac, 6);
  p.lastMs = nowMs;
  return freeSlot;
}

int CoincEngine::peerWithMac(const uint8_t mac[6]) const {
  for (int i = 0; i < kMaxPeers; ++i)
    if (peers_[i].used && !memcmp(peers_[i].mac, mac, 6)) return i;
  return -1;
}

int CoincEngine::peerWithUnit(uint16_t unitId, uint64_t nowMs, uint32_t timeoutMs) const {
  for (int i = 0; i < kMaxPeers; ++i)
    if (peerActive(i, nowMs, timeoutMs) && peers_[i].haveStatus && peers_[i].status.unitId == unitId) return i;
  return -1;
}

void CoincEngine::noteChain(int peer, uint64_t nowMs) {
  if (peer < 0 || peer >= kMaxPeers) return;
  peers_[peer].chainMs = nowMs;
  peers_[peer].lastMs = nowMs;
}

void CoincEngine::addRemote(int peer, const NetHit& h, uint64_t nowMs) {
  if (peer < 0 || peer >= kMaxPeers) return;
  Peer& p = peers_[peer];
  p.ring[p.head] = h;
  p.head = (p.head + 1) % kPeerRing;
  if (p.n < kPeerRing) ++p.n;
  ++p.hits;
  p.lastMs = nowMs;
}

void CoincEngine::noteSeq(int peer, uint16_t seq) {
  if (peer < 0 || peer >= kMaxPeers) return;
  Peer& p = peers_[peer];
  if (p.haveSeq) {
    uint16_t gap = (uint16_t)(seq - p.lastSeq);
    if (gap > 1 && gap < 1000) p.lostPkts += gap - 1u;
  }
  p.lastSeq = seq;
  p.haveSeq = true;
}

void CoincEngine::setStatus(int peer, const UnitStatus& s, uint64_t nowMs) {
  if (peer < 0 || peer >= kMaxPeers) return;
  peers_[peer].status = s;
  peers_[peer].haveStatus = true;
  peers_[peer].lastMs = nowMs;
}

void CoincEngine::addLocal(const NetHit& h, uint64_t nowMs) {
  if (pN_ == kPending) {  // full: drop the oldest
    pHead_ = (pHead_ + 1) % kPending;
    --pN_;
  }
  int k = (pHead_ + pN_) % kPending;
  pend_[k] = h;
  pendDue_[k] = nowMs + opt_.holdMs;
  ++pN_;
}

bool CoincEngine::match(const NetHit& h, int* peerOut, int32_t* dtOut) const {
  if (!(h.flags & kHitSynced)) return false;
  bool found = false;
  int64_t best = 0;
  for (int i = 0; i < kMaxPeers; ++i) {
    const Peer& p = peers_[i];
    if (!p.used) continue;
    for (int j = 0; j < p.n; ++j) {
      const NetHit& r = p.ring[(p.head + kPeerRing - 1 - j) % kPeerRing];
      if (!(r.flags & kHitSynced)) continue;
      if ((r.flags & kHitChain) != (h.flags & kHitChain)) continue;  // another clock
      int64_t dt = r.tsf - h.tsf;
      int64_t adt = dt < 0 ? -dt : dt;
      if (adt > opt_.windowUs) continue;
      if (opt_.xyMatch && !cellsMatch(h, r, opt_.xyTol)) continue;
      if (!found || adt < (best < 0 ? -best : best)) {
        found = true;
        best = dt;
        if (peerOut) *peerOut = i;
      }
    }
  }
  if (found && dtOut) *dtOut = (int32_t)best;
  return found;
}

int CoincEngine::poll(uint64_t nowMs, Decided* out, int cap) {
  int n = 0;
  while (pN_ > 0 && n < cap && pendDue_[pHead_] <= nowMs) {
    Decided d;
    d.hit = pend_[pHead_];
    d.peer = -1;
    d.dtUs = 0;
    pHead_ = (pHead_ + 1) % kPending;
    --pN_;
    if (match(d.hit, &d.peer, &d.dtUs)) {
      d.hit.flags |= kHitCoinc;
      ++matched_;
      ++peers_[d.peer].coinc;
      int64_t bw = dtBinUs();
      if (bw < 1) bw = 1;
      int64_t idx = (d.dtUs + opt_.windowUs) / bw;
      if (idx < 0) idx = 0;
      if (idx >= kDtBins) idx = kDtBins - 1;
      ++dtHist_[idx];
    }
    out[n++] = d;
  }
  return n;
}

void CoincEngine::clearHistogram() { memset(dtHist_, 0, sizeof dtHist_); }

uint32_t HitLog::push(uint8_t unit, uint8_t flags, uint8_t n, int64_t tsf, uint64_t t, uint32_t x, uint32_t y) {
  LoggedHit& h = h_[head_];
  h.seq = ++seq_;
  h.unit = unit;
  h.flags = flags;
  h.n = n;
  h.tsf = tsf;
  h.t = t;
  h.x = x;
  h.y = y;
  head_ = (head_ + 1) % kCap;
  if (n_ < kCap) ++n_;
  return seq_;
}

int HitLog::since(uint32_t after, LoggedHit* out, int cap, uint32_t* firstAvail) const {
  uint32_t first = n_ ? h_[(head_ + kCap - n_) % kCap].seq : seq_ + 1;
  if (firstAvail) *firstAvail = first;
  int c = 0;
  for (int i = 0; i < n_ && c < cap; ++i) {
    const LoggedHit& h = h_[(head_ + kCap - n_ + i) % kCap];
    if (h.seq > after) out[c++] = h;
  }
  return c;
}

void HitMap::add(uint32_t x, uint32_t y) {
  ++total_;
  for (int c = 0; c < kCols; ++c)
    if (x & (1u << c)) ++x_[c];
  for (int r = 0; r < kRows; ++r) {
    if (!(y & (1u << r))) continue;
    ++y_[r];
    for (int c = 0; c < kCols; ++c)
      if (x & (1u << c)) ++c_[r][c];
  }
}

void HitMap::clear() {
  memset(c_, 0, sizeof c_);
  memset(x_, 0, sizeof x_);
  memset(y_, 0, sizeof y_);
  total_ = 0;
}

bool StripWatch::add(uint32_t x, uint32_t y) {
  for (int i = 0; i < kX; ++i)
    if (x & (1u << i)) ++x_[i];
  for (int i = 0; i < kY; ++i)
    if (y & (1u << i)) ++y_[i];
  if (++n_ < cfg::kStripWindowHits) return false;
  judge();
  restartWindow();
  ++windows_;
  return true;
}

void StripWatch::restartWindow() {
  memset(x_, 0, sizeof x_);
  memset(y_, 0, sizeof y_);
  n_ = 0;
}

static uint32_t medianOf(const uint16_t* v, int n) {
  uint16_t s[32];
  memcpy(s, v, n * sizeof *v);
  for (int i = 1; i < n; ++i)  // insertion sort: a strip count's values
    for (int j = i; j > 0 && s[j - 1] > s[j]; --j) {
      uint16_t t = s[j];
      s[j] = s[j - 1];
      s[j - 1] = t;
    }
  return s[n / 2];
}

void StripWatch::judge() {
  uint32_t mx = medianOf(x_, kX), my = medianOf(y_, kY);
  med_ = mx > my ? mx : my;  // a dead layer has a median near 0: the other one is the yardstick
  judged_ = med_ >= cfg::kStripMinMedian;
  quietX_ = quietY_ = noisyX_ = noisyY_ = 0;
  if (!judged_) return;
  auto flag = [this](const uint16_t* v, int n, uint32_t& quiet, uint32_t& noisy) {
    for (int i = 0; i < n; ++i) {
      if (v[i] * cfg::kStripQuietDiv < med_) quiet |= 1u << i;
      else if (v[i] > med_ * cfg::kStripNoisyMul) noisy |= 1u << i;
    }
  };
  flag(x_, kX, quietX_, noisyX_);
  flag(y_, kY, quietY_, noisyY_);
}

size_t stripNames(uint32_t xMask, uint32_t yMask, char* out, size_t cap) {
  if (!cap) return 0;
  size_t len = 0;
  out[0] = 0;
  for (int layer = 0; layer < 2; ++layer) {
    uint32_t m = layer ? yMask : xMask;
    for (int i = 0; i < 32; ++i) {
      if (!(m & (1u << i))) continue;
      char nm[6] = {',', ' ', layer ? 'Y' : 'X', (char)('0' + i / 10), (char)('0' + i % 10), 0};
      for (const char* p = len ? nm : nm + 2; *p && len + 1 < cap; ++p) out[len++] = *p;
      out[len] = 0;
    }
  }
  return len;
}

void RateMeter::tick(uint64_t nowMs) {
  if (!started_) {
    started_ = true;
    binStart_ = nowMs;
    return;
  }
  int guard = 0;
  while (nowMs - binStart_ >= 1000 && guard < 61) {
    bins_[head_] = cur_;
    cur_ = 0;
    head_ = (head_ + 1) % 60;
    if (n_ < 60) ++n_;
    binStart_ += 1000;
    ++guard;
  }
  if (nowMs - binStart_ >= 1000) binStart_ = nowMs;  // long stall: resync
}

float RateMeter::rate(int seconds) const {
  if (seconds > n_) seconds = n_;
  if (seconds <= 0) return 0;
  uint32_t s = 0;
  for (int i = 1; i <= seconds; ++i) s += bins_[(head_ + 60 - i) % 60];
  return (float)s / seconds;
}

}  // namespace mp
