// Wi-Fi join procedure, ESP-NOW driver and the sync pulse.
//
// Join procedure (§2.12): the configured network if there is one; else an
// existing "MuonPanel-XXXX" (the strongest); else, after a short pause that
// depends on this unit's ID and one more look, start our own. A lone AP with
// nobody connected looks every few minutes for a lower-named MuonPanel AP
// (or the configured network) and moves there, so two units switched on
// together end up on one network.
#include "net.h"

#include <ESPmDNS.h>
#include <WiFi.h>
#include <driver/gpio.h>
#include <esp_idf_version.h>
#include <esp_now.h>
#include <esp_timer.h>
#include <esp_wifi.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <string.h>
#if __has_include(<esp_mac.h>)
#include <esp_mac.h>
#endif
#if __has_include(<esp_rom_sys.h>)
#include <esp_rom_sys.h>
#endif

#include "config.h"

namespace net {
namespace {

enum class St : uint8_t { Idle, StaTry, Scan, UnitTry, ApWait, ApUp, StaUp };

St st = St::Idle;
uint64_t stSinceMs = 0;
char cfgSsid[33] = "", cfgPass[65] = "";
char joinSsid[33] = "";
bool joinIsUnit = false;
int emptyScans = 0;
char apSsid[33] = "";
char idStr[5] = "0000";
uint16_t id16 = 0;
char host[24] = "muonpanel";
uint64_t lastMergeScanMs = 0;
bool mergeScanRunning = false;
uint64_t staLostSinceMs = 0;

bool nowInited = false;
QueueHandle_t rxQueue = nullptr;
volatile uint32_t nowRxCount = 0, nowRxDrop = 0;
uint32_t nowTxCount = 0, nowTxFail = 0;

QueueHandle_t pulseBox = nullptr;
esp_timer_handle_t syncTimer = nullptr;
volatile int tsfIf = -1;  // wifi_interface_t to read the TSF from, -1 = none
uint32_t pulseSeq = 0;
volatile uint32_t pulseCount = 0, pulseBad = 0;
volatile uint8_t lastSource = kClockNone;

portMUX_TYPE statusMux = portMUX_INITIALIZER_UNLOCKED;
Status cached = {};

const char* stName(St s) {
  switch (s) {
    case St::Idle: return "starting";
    case St::StaTry: return "joining the configured network";
    case St::Scan: return "looking for MuonPanel networks";
    case St::UnitTry: return "joining another unit's network";
    case St::ApWait: return "about to start our own network";
    case St::ApUp: return "running our own network";
    case St::StaUp: return "connected";
  }
  return "?";
}

void setState(St s, uint64_t now) {
  st = s;
  stSinceMs = now;
}

// ---------------------------------------------------------------- ESP-NOW

#if ESP_IDF_VERSION_MAJOR >= 5
void onRecv(const esp_now_recv_info_t* info, const uint8_t* data, int len) {
  const uint8_t* mac = info->src_addr;
#else
void onRecv(const uint8_t* mac, const uint8_t* data, int len) {
#endif
  if (len <= 0 || len > 250 || !rxQueue) return;
  RxPacket p;
  memcpy(p.mac, mac, 6);
  p.len = (uint8_t)len;
  memcpy(p.data, data, len);
  // (one writer each: the Wi-Fi task here, the sync interrupt below)
  if (xQueueSend(rxQueue, &p, 0) == pdTRUE) nowRxCount = nowRxCount + 1;
  else nowRxDrop = nowRxDrop + 1;
}

void nowStop() {
  if (nowInited) {
    esp_now_deinit();
    nowInited = false;
  }
}

void nowStart(wifi_interface_t ifx) {
  nowStop();
  if (esp_now_init() != ESP_OK) return;
  esp_now_register_recv_cb(onRecv);
  esp_now_peer_info_t peer;
  memset(&peer, 0, sizeof peer);
  memset(peer.peer_addr, 0xFF, 6);  // broadcast
  peer.channel = 0;                 // whatever channel the network is on
  peer.ifidx = ifx;
  peer.encrypt = false;
  if (esp_now_add_peer(&peer) != ESP_OK) {
    esp_now_deinit();
    return;
  }
  nowInited = true;
}

void mdnsStart() {
  MDNS.end();
  if (MDNS.begin(host)) {
    MDNS.addService("http", "tcp", cfg::kHttpPort);
    MDNS.addService("muonpanel", "tcp", cfg::kStreamPort);
  }
}

// ---------------------------------------------------------------- the sync pulse

inline int64_t clockNow(uint8_t* src) {
  int ifx = tsfIf;
  if (ifx >= 0) {
    int64_t t = esp_wifi_get_tsf_time((wifi_interface_t)ifx);
    if (t > 0) {
      *src = kClockTsf;
      return t;
    }
  }
  *src = kClockLocal;
  return esp_timer_get_time();
}

// Runs in the esp_timer task. Wakes ~1 ms before a whole second of the
// clock, polls up to it, raises IO4 and records the clock at the edge.
void syncCb(void*) {
  uint8_t src;
  int64_t now = clockNow(&src);
  int64_t next = (now / 1000000 + 1) * 1000000;
  int64_t wait = next - now;
  if (wait > (int64_t)cfg::kSyncEarlyUs + 500) {
    esp_timer_start_once(syncTimer, (uint64_t)(wait - cfg::kSyncEarlyUs));
    return;
  }
  uint8_t s0 = src, s1 = src;
  int64_t t0 = now;
  const int64_t guard = esp_timer_get_time();
  while (t0 < next && s0 == src && esp_timer_get_time() - guard < 3000) t0 = clockNow(&s0);
  t0 = clockNow(&s0);
  gpio_set_level((gpio_num_t)cfg::kSyncGpio, 1);
  int64_t t1 = clockNow(&s1);
  Pulse p;
  p.seq = ++pulseSeq;
  p.clockUs = t0 + (t1 - t0) / 2;
  p.localUs = esp_timer_get_time();
  p.source = s1;
  p.valid = s0 == s1 && t1 >= t0 && t1 - t0 <= cfg::kSyncMaxBracketUs;
  xQueueOverwrite(pulseBox, &p);
  pulseCount = pulseCount + 1;
  if (!p.valid) pulseBad = pulseBad + 1;
  lastSource = s1;
  esp_rom_delay_us(cfg::kSyncPulseUs);
  gpio_set_level((gpio_num_t)cfg::kSyncGpio, 0);
  // Next time: ~1 ms before the next whole second.
  now = clockNow(&src);
  int64_t dly = (now / 1000000 + 1) * 1000000 - now - (int64_t)cfg::kSyncEarlyUs;
  if (dly < 2000) dly += 1000000;
  esp_timer_start_once(syncTimer, (uint64_t)dly);
}

void syncBegin() {
  gpio_reset_pin((gpio_num_t)cfg::kSyncGpio);
  gpio_set_direction((gpio_num_t)cfg::kSyncGpio, GPIO_MODE_OUTPUT);
  gpio_set_level((gpio_num_t)cfg::kSyncGpio, 0);
  pulseBox = xQueueCreate(1, sizeof(Pulse));
  esp_timer_create_args_t a;
  memset(&a, 0, sizeof a);
  a.callback = &syncCb;
  a.arg = nullptr;
  a.dispatch_method = ESP_TIMER_TASK;
  a.name = "sync";
  if (esp_timer_create(&a, &syncTimer) == ESP_OK) esp_timer_start_once(syncTimer, 1000000);
}

// ---------------------------------------------------------------- joining

void startSta(const char* ssid, const char* pass, bool isUnit, uint64_t now) {
  nowStop();
  tsfIf = -1;
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);  // ESP-NOW and the TSF want the radio on
  WiFi.setAutoReconnect(true);
  strncpy(joinSsid, ssid, sizeof joinSsid - 1);
  joinSsid[sizeof joinSsid - 1] = 0;
  joinIsUnit = isUnit;
  WiFi.begin(ssid, (pass && pass[0]) ? pass : nullptr);
  setState(isUnit ? St::UnitTry : St::StaTry, now);
}

void startScan(uint64_t now) {
  nowStop();
  tsfIf = -1;
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  WiFi.scanDelete();
  WiFi.scanNetworks(true);  // async
  setState(St::Scan, now);
}

void startAp(uint64_t now) {
  nowStop();
  WiFi.mode(WIFI_AP_STA);  // the STA side stays free for merge scans
  WiFi.setSleep(false);
  WiFi.softAP(apSsid, cfg::kApPassword[0] ? cfg::kApPassword : nullptr, cfg::kApChannel, 0, 8);
  strncpy(joinSsid, apSsid, sizeof joinSsid - 1);
  tsfIf = WIFI_IF_AP;
  nowStart(WIFI_IF_AP);
  mdnsStart();
  lastMergeScanMs = now;
  setState(St::ApUp, now);
}

void onConnected(uint64_t now) {
  tsfIf = WIFI_IF_STA;
  nowStart(WIFI_IF_STA);
  mdnsStart();
  staLostSinceMs = 0;
  emptyScans = 0;
  setState(St::StaUp, now);
}

void apMergeCheck(uint64_t now) {
  if (WiFi.softAPgetStationNum() > 0) return;  // others rely on us: stay
  if (!mergeScanRunning) {
    if (now - lastMergeScanMs < cfg::kApMergeScanMs) return;
    WiFi.scanDelete();
    WiFi.scanNetworks(true);
    mergeScanRunning = true;
    lastMergeScanMs = now;
    return;
  }
  int n = WiFi.scanComplete();
  if (n == WIFI_SCAN_RUNNING) return;
  mergeScanRunning = false;
  char target[33] = "";
  bool targetIsUnit = false;
  for (int i = 0; i < n; ++i) {
    String s = WiFi.SSID(i);
    if (cfgSsid[0] && s == cfgSsid) {
      strncpy(target, s.c_str(), sizeof target - 1);
      targetIsUnit = false;
      break;
    }
    if (s.startsWith(cfg::kApPrefix) && strcmp(s.c_str(), apSsid) < 0 &&
        (!target[0] || strcmp(s.c_str(), target) < 0)) {
      strncpy(target, s.c_str(), sizeof target - 1);
      targetIsUnit = true;
    }
  }
  WiFi.scanDelete();
  if (target[0]) startSta(target, targetIsUnit ? cfg::kApPassword : cfgPass, targetIsUnit, now);
}

void refreshStatus() {
  Status s;
  memset(&s, 0, sizeof s);
  s.state = stName(st);
  s.staUp = st == St::StaUp && WiFi.status() == WL_CONNECTED;
  s.apUp = st == St::ApUp;
  strncpy(s.ssid, joinSsid, sizeof s.ssid - 1);
  IPAddress ip = s.apUp ? WiFi.softAPIP() : WiFi.localIP();
  s.ip = (uint32_t)ip[0] | ((uint32_t)ip[1] << 8) | ((uint32_t)ip[2] << 16) | ((uint32_t)ip[3] << 24);
  s.rssi = s.staUp ? WiFi.RSSI() : 0;
  s.channel = WiFi.channel();
  s.apClients = s.apUp ? WiFi.softAPgetStationNum() : 0;
  s.nowUp = nowInited;
  s.nowTx = nowTxCount;
  s.nowTxFail = nowTxFail;
  s.nowRx = nowRxCount;
  s.nowRxDropped = nowRxDrop;
  s.clockSource = lastSource;
  s.pulses = pulseCount;
  s.badPulses = pulseBad;
  portENTER_CRITICAL(&statusMux);
  cached = s;
  portEXIT_CRITICAL(&statusMux);
}

}  // namespace

void begin(const char* ssid, const char* pass) {
  strncpy(cfgSsid, ssid ? ssid : "", sizeof cfgSsid - 1);
  strncpy(cfgPass, pass ? pass : "", sizeof cfgPass - 1);
  uint8_t mac[6] = {0};
  esp_read_mac(mac, ESP_MAC_WIFI_STA);
  id16 = (uint16_t)((mac[4] << 8) | mac[5]);
  snprintf(idStr, sizeof idStr, "%04X", id16);
  snprintf(apSsid, sizeof apSsid, "%s%s", cfg::kApPrefix, idStr);
  snprintf(host, sizeof host, "muonpanel-%04x", id16);
  rxQueue = xQueueCreate(24, sizeof(RxPacket));
  WiFi.persistent(false);  // our settings live in our own NVS keys
  WiFi.setHostname(host);
  syncBegin();
  setState(St::Idle, 0);
  refreshStatus();
}

void loop(uint64_t now) {
  static uint64_t lastStatusMs = 0;
  switch (st) {
    case St::Idle:
      if (cfgSsid[0]) startSta(cfgSsid, cfgPass, false, now);
      else startScan(now);
      break;
    case St::StaTry:
    case St::UnitTry:
      if (WiFi.status() == WL_CONNECTED) onConnected(now);
      else if (now - stSinceMs > cfg::kStaJoinTimeoutMs) startScan(now);
      break;
    case St::Scan: {
      int n = WiFi.scanComplete();
      if (n == WIFI_SCAN_RUNNING) {
        if (now - stSinceMs > 15000) {  // a scan that never finishes
          WiFi.scanDelete();
          setState(St::ApWait, now);
        }
        break;
      }
      char best[33] = "";
      int bestRssi = -1000;
      for (int i = 0; i < n; ++i) {
        String s = WiFi.SSID(i);
        if (s.startsWith(cfg::kApPrefix) && s != apSsid && WiFi.RSSI(i) > bestRssi) {
          bestRssi = WiFi.RSSI(i);
          strncpy(best, s.c_str(), sizeof best - 1);
        }
      }
      WiFi.scanDelete();
      if (best[0]) {
        startSta(best, cfg::kApPassword, true, now);
      } else if (++emptyScans >= 2) {
        emptyScans = 0;
        startAp(now);
      } else {
        setState(St::ApWait, now);  // pause, then look once more
      }
      break;
    }
    case St::ApWait:
      // 0-3.75 s depending on our ID, so units powered up together don't all start an AP.
      if (now - stSinceMs > 1000u + (id16 % 16u) * 250u) startScan(now);
      break;
    case St::ApUp:
      apMergeCheck(now);
      break;
    case St::StaUp:
      if (WiFi.status() != WL_CONNECTED) {
        if (!staLostSinceMs) staLostSinceMs = now;
        if (now - staLostSinceMs > cfg::kStaLostRejoinMs) {
          staLostSinceMs = 0;
          if (cfgSsid[0]) startSta(cfgSsid, cfgPass, false, now);
          else startScan(now);
        }
      } else {
        staLostSinceMs = 0;
      }
      break;
  }
  if (now - lastStatusMs >= 1000) {
    lastStatusMs = now;
    refreshStatus();
  }
}

const char* unitId() { return idStr; }
uint16_t unitId16() { return id16; }
const char* hostName() { return host; }

Status status() {
  portENTER_CRITICAL(&statusMux);
  Status s = cached;
  portEXIT_CRITICAL(&statusMux);
  return s;
}

bool nowSend(const uint8_t* data, size_t len) {
  if (!nowInited) return false;
  static const uint8_t bc[6] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};
  if (esp_now_send(bc, data, len) == ESP_OK) {
    ++nowTxCount;
    return true;
  }
  ++nowTxFail;
  return false;
}

bool nowReceive(RxPacket* out) { return rxQueue && xQueueReceive(rxQueue, out, 0) == pdTRUE; }

bool latestPulse(Pulse* out) { return pulseBox && xQueuePeek(pulseBox, out, 0) == pdTRUE; }

}  // namespace net
