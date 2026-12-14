// Several units (design doc §2.12): the ESP-NOW packet format, the last
// second of everyone's hits, coincidence matching, and the logs the
// dashboard and the laptop stream read from.
//
// Plain C++, no Arduino includes.
#pragma once
#include <stddef.h>
#include <stdint.h>

#include "config.h"

namespace mp {

// A hit on a shared clock: the Wi-Fi TSF, or (kHitChain) a wired chain's clock.
struct NetHit {
  int64_t tsf;    // us, on the clock the flags name
  uint32_t x;     // cfg::kColumns bits
  uint32_t y;     // cfg::kRows bits
  uint8_t n;      // snapshots, clamped to 255
  uint8_t flags;  // kHit*
  uint64_t t = 0; // this unit's RP2040 counter (local hits only; not sent)
};
enum : uint8_t {
  kHitSynced = 1,  // tsf is on the shared clock (the fit was ready)
  kHitCoinc = 2,   // matched a hit from another unit
  kHitLocalClock = 4,  // no Wi-Fi TSF: tsf is this unit's own us clock
  kHitChain = 8,       // tsf is the wired chain's clock (the head panel's RP2040 counter), not the TSF
};
// Hits on different clocks are never matched: a chain's units match each other by the chain clock,
// units on Wi-Fi by the TSF.
constexpr uint8_t kHitClockBits = kHitSynced | kHitLocalClock | kHitChain;

// ---- ESP-NOW packets ------------------------------------------------------
// Header (8 bytes): 'M' 'P' version type seq(u16 LE) count reserved.
// The same packets travel along a wired chain (PROTOCOL.md "The chain"), the sender's MAC first.
// Hits: 16 bytes each: tsf (i64 LE), x (u24 LE), y (u24 LE), n, flags.
// Status: one UnitStatus, 28 bytes (24 before the input's vinMv and iinMa: still read, with both 0).

constexpr uint8_t kPktMagic0 = 'M', kPktMagic1 = 'P', kPktVersion = 1;
constexpr uint8_t kPktHits = 1, kPktStatus = 2;
constexpr size_t kPktHeader = 8, kPktHitSize = 16, kPktMax = 250;
constexpr size_t kHitsPerPkt = (kPktMax - kPktHeader) / kPktHitSize;  // 15

struct UnitStatus {
  uint16_t unitId = 0;   // last two bytes of the base MAC (as in its "MuonPanel-XXXX")
  uint8_t mode = 0;      // Controller::Mode
  uint8_t light = 0;     // Light
  uint8_t flags = 0;     // bit0 synced, bit1 blink, bit2 coincidence LED mode
  uint16_t hvV = 0;
  float rateHz = 0;
  float coincHz = 0;
  uint32_t ip = 0;       // IPv4, first octet in the low byte
  int32_t leadPa = 0;
  uint16_t vinMv = 0;    // the input on J1: mV (0 = not known) and mA
  uint16_t iinMa = 0;
};
constexpr size_t kPktStatusBody = 28, kPktStatusBodyMin = 24;

size_t encodeHits(uint16_t seq, const NetHit* h, size_t n, uint8_t* out, size_t cap);
size_t encodeStatus(uint16_t seq, const UnitStatus& s, uint8_t* out, size_t cap);
// Returns kPktHits or kPktStatus, or 0 if the packet is not ours / malformed.
// For hits, up to kHitsPerPkt are written to hits[] and nHits set.
int decodePacket(const uint8_t* in, size_t len, uint16_t& seq, NetHit* hits, size_t& nHits, UnitStatus& st);

// ---- Matching --------------------------------------------------------------

// Spreads each set bit by +-tol positions within nbits.
uint32_t dilate(uint32_t mask, int tol, int nbits);
// Do the two hits share an X-Y cell within +-tol channels?
bool cellsMatch(const NetHit& a, const NetHit& b, int tol);

struct CoincOptions {
  int64_t windowUs = 100;
  bool xyMatch = false;
  int xyTol = 1;
  uint32_t holdMs = 20;
};

class CoincEngine {
 public:
  static constexpr int kMaxPeers = 8;
  static constexpr int kPeerRing = 128;  // >1 s at ~100 Hz
  static constexpr int kPending = 64;
  static constexpr int kDtBins = 41;     // time-difference histogram over +-window

  struct Peer {
    bool used = false;
    uint8_t mac[6] = {};
    uint64_t lastMs = 0;
    NetHit ring[kPeerRing];
    int head = 0, n = 0;
    uint32_t hits = 0, coinc = 0;  // totals (their hits received; our hits matched to them)
    uint64_t chainMs = 0;  // last packet over the wired chain (0 = never)
    uint16_t lastSeq = 0;
    uint32_t lostPkts = 0;
    bool haveSeq = false;
    bool haveStatus = false;
    UnitStatus status;
  };
  struct Decided {
    NetHit hit;
    int peer;      // matched peer, -1 if none
    int32_t dtUs;  // their time - ours
  };

  void setOptions(const CoincOptions& o) { opt_ = o; }
  const CoincOptions& options() const { return opt_; }

  // Finds the peer with this MAC, or takes a free / timed-out slot.
  int peerFor(const uint8_t mac[6], uint64_t nowMs, uint32_t timeoutMs);
  // The peer with this MAC, or -1 (takes no slot).
  int peerWithMac(const uint8_t mac[6]) const;
  // The active peer whose status names this unit id, or -1.
  int peerWithUnit(uint16_t unitId, uint64_t nowMs, uint32_t timeoutMs) const;
  void noteChain(int peer, uint64_t nowMs);
  void addRemote(int peer, const NetHit& h, uint64_t nowMs);
  void noteSeq(int peer, uint16_t seq);
  void setStatus(int peer, const UnitStatus& s, uint64_t nowMs);

  // Queues one of our hits; it is decided once holdMs has passed.
  void addLocal(const NetHit& h, uint64_t nowMs);
  // Pops decided hits (oldest first). Unsynced hits never match.
  int poll(uint64_t nowMs, Decided* out, int cap);

  const Peer& peer(int i) const { return peers_[i]; }
  bool peerActive(int i, uint64_t nowMs, uint32_t timeoutMs) const {
    return peers_[i].used && nowMs - peers_[i].lastMs <= timeoutMs;
  }
  const uint32_t* dtHistogram() const { return dtHist_; }
  int64_t dtBinUs() const { return (2 * opt_.windowUs + kDtBins - 1) / kDtBins; }
  void clearHistogram();
  uint32_t matched() const { return matched_; }

  // Best match for h among the peers' hits, or false.
  bool match(const NetHit& h, int* peerOut, int32_t* dtOut) const;

 private:
  CoincOptions opt_;
  Peer peers_[kMaxPeers];
  NetHit pend_[kPending];
  uint64_t pendDue_[kPending];
  int pHead_ = 0, pN_ = 0;
  uint32_t dtHist_[kDtBins] = {};
  uint32_t matched_ = 0;
};

// ---- Hit log: the recent hits of every unit, with sequence numbers --------

struct LoggedHit {
  uint32_t seq;
  uint8_t unit;   // 0 = this unit, 1.. = peer index + 1
  uint8_t flags;
  uint8_t n;
  int64_t tsf;
  uint64_t t;     // RP2040 counter (this unit's hits only)
  uint32_t x, y;
};

class HitLog {
 public:
  static constexpr int kCap = 512;
  uint32_t push(uint8_t unit, uint8_t flags, uint8_t n, int64_t tsf, uint64_t t, uint32_t x, uint32_t y);
  // Copies up to cap hits with seq > after, oldest first. *firstAvail is
  // the oldest seq still kept (a reader that asked for less lost some).
  int since(uint32_t after, LoggedHit* out, int cap, uint32_t* firstAvail) const;
  uint32_t lastSeq() const { return seq_; }

 private:
  LoggedHit h_[kCap];
  int head_ = 0, n_ = 0;
  uint32_t seq_ = 0;
};

// ---- Cumulative hit map: every X-Y crossing of each hit -------------------

// Since the dashboard's last reset: hits in each X x Y cell, and on each strip, whether the other layer
// fired or not (the X and Y histograms).
class HitMap {
 public:
  static constexpr int kCols = cfg::kColumns, kRows = cfg::kRows;
  void add(uint32_t x, uint32_t y);
  void clear();
  uint32_t at(int row, int col) const { return c_[row][col]; }
  uint32_t onX(int col) const { return x_[col]; }
  uint32_t onY(int row) const { return y_[row]; }
  uint32_t total() const { return total_; }

 private:
  uint32_t c_[kRows][kCols] = {};
  uint32_t x_[kCols] = {}, y_[kRows] = {};
  uint32_t total_ = 0;
};

// Strips that stopped firing, or fire far too often: hits on each strip in windows of
// cfg::kStripWindowHits hits, each strip against the busier layer's median (config.h). The verdict of
// the last full window stands until the next one.
class StripWatch {
 public:
  static constexpr int kX = HitMap::kCols, kY = HitMap::kRows;
  bool add(uint32_t x, uint32_t y);  // true when this hit closed a window
  void restartWindow();              // drop a partial window (the unit left run mode)
  uint32_t windows() const { return windows_; }
  uint32_t count() const { return n_; }  // hits in the window so far
  bool judged() const { return judged_; }  // the last window had enough hits a strip to say
  uint32_t median() const { return med_; }
  uint32_t quietX() const { return quietX_; }
  uint32_t quietY() const { return quietY_; }
  uint32_t noisyX() const { return noisyX_; }
  uint32_t noisyY() const { return noisyY_; }

 private:
  void judge();
  uint16_t x_[kX] = {}, y_[kY] = {};
  uint32_t n_ = 0, windows_ = 0, med_ = 0;
  bool judged_ = false;
  uint32_t quietX_ = 0, quietY_ = 0, noisyX_ = 0, noisyY_ = 0;
};

// "X07, Y12": the strips in two masks, X first; writes "" for none. Returns the length.
size_t stripNames(uint32_t xMask, uint32_t yMask, char* out, size_t cap);

// Rates from 1-second bins over the last minute.
class RateMeter {
 public:
  void add(uint32_t n = 1) { cur_ += n; }
  // Call often; closes 1 s bins.
  void tick(uint64_t nowMs);
  float rate(int seconds) const;  // mean over the last `seconds` full bins (<= 60)
  uint32_t lastBin() const { return n_ ? bins_[(head_ + 59) % 60] : 0; }

 private:
  uint32_t bins_[60] = {};
  int head_ = 0, n_ = 0;
  uint32_t cur_ = 0;
  uint64_t binStart_ = 0;
  bool started_ = false;
};

}  // namespace mp
