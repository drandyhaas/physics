// Wi-Fi, ESP-NOW and the once-a-second sync pulse (design doc §2.12,
// PROTOCOL.md "Time"). Arduino/IDF glue; the logic it feeds is in the
// plain C++ files.
#pragma once
#include <Arduino.h>

namespace net {

// One ESP-NOW packet as received (copied out of the Wi-Fi task).
struct RxPacket {
  uint8_t mac[6];
  uint8_t len;
  uint8_t data[250];
};

// One sync edge: the clock reading at the moment IO4 went high.
struct Pulse {
  uint32_t seq;
  int64_t clockUs;   // TSF (or this unit's own clock if there is no TSF)
  int64_t localUs;   // esp_timer_get_time() at the edge
  uint8_t source;    // kClockTsf or kClockLocal
  bool valid;        // the two clock reads around the edge were close
};
constexpr uint8_t kClockNone = 0, kClockTsf = 1, kClockLocal = 2;

struct Status {
  const char* state;      // what the join procedure is doing
  bool staUp;             // joined a network
  bool apUp;              // running our own "MuonPanel-XXXX"
  char ssid[33];          // the network we are on (or run)
  uint32_t ip;            // IPv4, first octet in the low byte
  int rssi;
  int channel;
  int apClients;
  bool nowUp;
  uint32_t nowTx, nowTxFail, nowRx, nowRxDropped;
  uint8_t clockSource;    // of the last pulse
  uint32_t pulses, badPulses;
};

// Starts Wi-Fi (non-blocking), ESP-NOW, mDNS and the sync pulse.
// ssid/pass: the configured network ("" = none).
void begin(const char* ssid, const char* pass);
// Drives the join procedure. Call from loop().
void loop(uint64_t nowMs);

const char* unitId();    // "3F2A": last two bytes of the base MAC
uint16_t unitId16();
const char* hostName();  // "muonpanel-3f2a" (mDNS: muonpanel-3f2a.local)
Status status();

// ESP-NOW broadcast; false if it is down or the driver's queue is full.
bool nowSend(const uint8_t* data, size_t len);
// Pops one received packet; false if none.
bool nowReceive(RxPacket* out);

// The latest sync edge; false if none yet.
bool latestPulse(Pulse* out);

}  // namespace net
