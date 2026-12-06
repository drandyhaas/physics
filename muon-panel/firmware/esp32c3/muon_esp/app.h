// The glue: the objects shared by the main loop and the web task, and the
// main loop itself (UART to the RP2040, hits, the clock fit, ESP-NOW,
// coincidences, saving). Hold app::Guard while touching any shared object.
#pragma once
#include <Arduino.h>

#include "coinc.h"
#include "controller.h"
#include "gas.h"
#include "tsfit.h"

namespace app {

// Recent events for the dashboard and the stream.
struct EventLog {
  static constexpr int kCap = 32;
  struct Line {
    uint32_t seq;
    uint32_t upS;
    char text[120];
  };
  Line lines[kCap];
  int head = 0, n = 0;
  uint32_t seq = 0;
  void add(uint32_t upS, const char* text);
  // i = 0 is the oldest kept.
  const Line& at(int i) const { return lines[(head + kCap - n + i) % kCap]; }
};

struct LinkStats {
  uint32_t ok = 0, bad = 0, sent = 0, hits = 0;
  uint32_t badBy[8] = {};  // by mp::ParseResult
};

// The wired chain, from the RP2040's W lines (PROTOCOL.md "The chain").
struct ChainState {
  bool have = false;      // a W line seen
  uint64_t lastMs = 0;    // when
  mp::ChainMsg msg{};
  uint32_t rx = 0, tx = 0;  // packets in and out along the chain
  uint32_t bad = 0;         // N lines that did not decode
  uint32_t dup = 0;         // ESP-NOW packets dropped: that unit is on the chain
};

struct SyncStats {
  uint8_t source = 0;  // net::kClock*
  uint32_t paired = 0, unpaired = 0, rejected = 0, badEdge = 0;
};

extern mp::Persist persist;
extern mp::Controller ctl;
extern mp::TsfFit fit;
extern mp::CoincEngine coinc;
extern mp::HitLog hits;
extern mp::HitMap hitMap;
extern mp::StripWatch strips;   // dead and noisy strips (run mode only)
extern mp::StartKind espStart;  // why this ESP32 last started
extern mp::RateMeter rate, coincRate;
extern mp::History history;
extern EventLog events;
extern LinkStats linkStats;
extern SyncStats syncStats;
extern ChainState chain;
extern uint32_t pSeq, tSeq;  // bumped by each P / T line (the stream follows them)

void lock();
void unlock();
struct Guard {
  Guard() { lock(); }
  ~Guard() { unlock(); }
  Guard(const Guard&) = delete;
  Guard& operator=(const Guard&) = delete;
};

uint64_t nowMs();
bool inChain(uint64_t nowMs);         // a panel on IN or OUT, as of the last W line
void begin();
void loop();

// For the web task (call with the lock held).
void settingsChanged();               // persist changed outside the controller: save it
void requestRestart(bool forget);     // save (or wipe NVS) and restart in ~1 s
const char* peerId(int peer, char* out, size_t cap);  // "4B11"

}  // namespace app
