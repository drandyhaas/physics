#include "app.h"

#include <esp_log.h>
#include <esp_mac.h>
#include <esp_system.h>
#include <esp_timer.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>
#include <freertos/task.h>
#include <string.h>

#include "config.h"
#include "net.h"
#include "proto.h"
#include "store.h"
#include "web.h"

// UART0 (U0RXD = GPIO20, U0TXD = GPIO21) goes to the RP2040. With "USB CDC
// On Boot" disabled that is Serial; with it enabled, Serial is USB and
// UART0 is Serial0.
#if ARDUINO_USB_CDC_ON_BOOT
#define RP_UART Serial0
#else
#define RP_UART Serial
#endif

namespace app {

namespace {

// Commands to the RP2040: framed with their checksum and written to UART0.
class UartOut : public mp::Controller::Out {
 public:
  void send(const char* body) override {
    char buf[mp::kMaxLine + 8];
    size_t n = mp::frameLine(body, buf, sizeof buf);
    if (!n) return;
    RP_UART.write((const uint8_t*)buf, n);
    ++linkStats.sent;
  }
  void note(const char* text) override { events.add((uint32_t)(nowMs() / 1000), text); }
};

UartOut out;
SemaphoreHandle_t gLock = nullptr;
mp::LineAssembler lineAsm;

uint8_t fitSource = net::kClockNone;
uint32_t lastPulseSeq = 0;

// Our hits waiting to go out: over ESP-NOW (on the TSF or our own clock) or, in a chain, along it.
constexpr int kTxCap = 64;
mp::NetHit tx[kTxCap], txChain[kTxCap];
int nTx = 0, nTxChain = 0;
uint16_t txSeq = 0;
uint64_t lastTxMs = 0, lastChainTxMs = 0, lastStatusTxMs = 0, lastTickMs = 0;
uint8_t baseMac[6];     // names us in packets along the chain
bool chainOpts = false; // the coincidence options are the chain's

uint32_t lastFills = 0;
bool lastXy = false;
volatile bool settingsDirty = false;
bool savePending = false;
uint64_t saveDueMs = 0;
uint64_t restartAtMs = 0;
bool restartForget = false;

// In a chain the clock is better (a narrower window) but packets are slower (a longer hold).
void applyCoincOptions(bool chained) {
  mp::CoincOptions o;
  o.windowUs = chained ? cfg::kCoincWindowChainUs : cfg::kCoincWindowUs;
  o.xyMatch = persist.xyMatch;
  o.xyTol = cfg::kXYTolChannels;
  o.holdMs = chained ? cfg::kCoincHoldChainMs : cfg::kCoincHoldMs;
  if (o.windowUs != coinc.options().windowUs) coinc.clearHistogram();  // its bins change width
  coinc.setOptions(o);
  lastXy = persist.xyMatch;
  chainOpts = chained;
}

// After each window of the strip check: log a change in which strips are flagged.
void noteStrips(uint64_t now) {
  static uint32_t lastQ[2], lastN[2];
  uint32_t q[2] = {strips.quietX(), strips.quietY()}, n[2] = {strips.noisyX(), strips.noisyY()};
  if (!memcmp(q, lastQ, sizeof q) && !memcmp(n, lastN, sizeof n)) return;
  char b[200], names[120];
  size_t len = 0;
  if (q[0] | q[1]) {
    mp::stripNames(q[0], q[1], names, sizeof names);
    len += snprintf(b + len, sizeof b - len, "strips not firing: %s. ", names);
  }
  if ((n[0] | n[1]) && len < sizeof b) {
    mp::stripNames(n[0], n[1], names, sizeof names);
    len += snprintf(b + len, sizeof b - len, "noisy strips: %s. ", names);
  }
  if (!len) snprintf(b, sizeof b, "all %d strips firing again", cfg::kStrips);
  events.add((uint32_t)(now / 1000), b);
  memcpy(lastQ, q, sizeof q);
  memcpy(lastN, n, sizeof n);
}

void onLocalHit(const mp::HitMsg& h, uint64_t now) {
  mp::NetHit nh;
  nh.tsf = 0;
  nh.flags = 0;
  nh.x = h.x;
  nh.y = h.y;
  nh.n = (uint8_t)(h.n > 255 ? 255 : h.n);
  nh.t = h.t;
  if (h.chained) {  // in a wired chain: its clock, and only its units can match
    nh.tsf = (int64_t)h.ct;
    nh.flags = mp::kHitSynced | mp::kHitChain;
  } else if (fit.ready()) {
    nh.tsf = fit.toTsf(h.t);
    nh.flags = fitSource == net::kClockTsf ? mp::kHitSynced : mp::kHitLocalClock;
  }
  coinc.addLocal(nh, now);  // logged once its coincidence is decided
  if (nh.flags & mp::kHitChain) {
    if (nTxChain < kTxCap) txChain[nTxChain++] = nh;
  } else if (nTx < kTxCap) {
    tx[nTx++] = nh;
  }
  hitMap.add(h.x, h.y);
  if (ctl.mode() != mp::Mode::Run) {
    if (strips.count()) strips.restartWindow();  // judge strips at the working point only
  } else if (strips.add(h.x, h.y)) {
    noteStrips(now);
  }
  rate.add();
  history.addHit();
  ++linkStats.hits;
}

// Pairs an S line with the edge we made (PROTOCOL.md "Time").
void onSync(const mp::SyncMsg& s) {
  net::Pulse p;
  if (!net::latestPulse(&p)) {
    ++syncStats.unpaired;
    return;
  }
  int64_t age = esp_timer_get_time() - p.localUs;
  if (p.seq == lastPulseSeq || age < 0 || age > 500000) {
    ++syncStats.unpaired;
    return;
  }
  lastPulseSeq = p.seq;
  if (!p.valid) {
    ++syncStats.badEdge;
    return;
  }
  if (p.source != fitSource) {  // Wi-Fi came or went: a different clock
    fit.reset();
    fitSource = p.source;
  }
  if (fit.add(s.t, p.clockUs)) ++syncStats.paired;
  else ++syncStats.rejected;
  syncStats.source = fitSource;
}

void handleChainPacket(const mp::NetMsg& nm, uint64_t now);

void handleLine(uint64_t now) {
  mp::Message m;
  mp::ParseResult r = mp::parseLine(lineAsm.line(), lineAsm.length(), m);
  if (r != mp::ParseResult::Ok) {
    ++linkStats.bad;
    ++linkStats.badBy[(int)r & 7];
    return;
  }
  ++linkStats.ok;
  switch (m.kind) {
    case mp::MsgKind::Hit:
      onLocalHit(m.hit, now);
      break;
    case mp::MsgKind::Sync:
      onSync(m.sync);
      break;
    case mp::MsgKind::Pressure:
      history.addPressure(m.pres.gapOk, m.pres.gapPa, m.pres.gapC100, m.pres.roomOk, m.pres.roomPa,
                          m.pres.roomC100, m.pres.rhOk, m.pres.roomRh100);
      ++pSeq;
      break;
    case mp::MsgKind::Telemetry:
      ++tSeq;
      break;
    case mp::MsgKind::Chain:
      chain.msg = m.chain;
      chain.have = true;
      chain.lastMs = now;
      break;
    case mp::MsgKind::Net:
      handleChainPacket(m.net, now);
      break;
    default:
      break;
  }
  ctl.onMessage(m, now);
}

void storePacket(int peer, int type, uint16_t seq, const mp::NetHit* got, size_t n, const mp::UnitStatus& st,
                 uint64_t now) {
  coinc.noteSeq(peer, seq);
  if (type == mp::kPktHits) {
    for (size_t k = 0; k < n; ++k) {
      coinc.addRemote(peer, got[k], now);
      hits.push((uint8_t)(peer + 1), got[k].flags, got[k].n, got[k].tsf, 0, got[k].x, got[k].y);
    }
  } else {
    coinc.setStatus(peer, st, now);
  }
}

bool heardOnChain(int peer, uint64_t now) {
  if (peer < 0) return false;
  uint64_t c = coinc.peer(peer).chainMs;
  return c && now - c <= cfg::kChainStaleMs;
}

// A packet from ESP-NOW.
void handlePacket(const net::RxPacket& pk, uint64_t now) {
  uint16_t seq;
  mp::NetHit got[mp::kHitsPerPkt];
  size_t n;
  mp::UnitStatus st;
  int type = mp::decodePacket(pk.data, pk.len, seq, got, n, st);
  if (!type) return;
  // A unit on our chain is heard on the chain only. (Its status also comes over Wi-Fi, maybe from
  // its access point's MAC, so look for it by unit id too.)
  int known = coinc.peerWithMac(pk.mac);
  if (known < 0 && type == mp::kPktStatus) known = coinc.peerWithUnit(st.unitId, now, cfg::kPeerTimeoutMs);
  if (heardOnChain(known, now)) {
    ++chain.dup;
    return;
  }
  int peer = coinc.peerFor(pk.mac, now, cfg::kPeerTimeoutMs);
  if (peer < 0) return;
  storePacket(peer, type, seq, got, n, st, now);
}

// A packet another panel's ESP32 put on the chain: its MAC, then the packet as ESP-NOW carries it.
void handleChainPacket(const mp::NetMsg& nm, uint64_t now) {
  uint16_t seq;
  mp::NetHit got[mp::kHitsPerPkt];
  size_t n;
  mp::UnitStatus st;
  int type = nm.len > 6 ? mp::decodePacket(nm.data + 6, nm.len - 6, seq, got, n, st) : 0;
  if (!type) {
    ++chain.bad;
    return;
  }
  ++chain.rx;
  int peer = coinc.peerFor(nm.data, now, cfg::kPeerTimeoutMs);
  if (peer < 0) return;
  coinc.noteChain(peer, now);
  storePacket(peer, type, seq, got, n, st, now);
}

void chainSend(const uint8_t* pkt, size_t len) {
  uint8_t b[mp::kNetMax];
  if (len + 6 > sizeof b) return;
  memcpy(b, baseMac, 6);
  memcpy(b + 6, pkt, len);
  char body[mp::kMaxLine];
  if (mp::cmdN(body, sizeof body, b, len + 6)) {
    out.send(body);
    ++chain.tx;
  }
}

void pollCoincidences(uint64_t now) {
  mp::CoincEngine::Decided d[16];
  int k;
  while ((k = coinc.poll(now, d, 16)) > 0) {
    for (int i = 0; i < k; ++i) {
      const mp::NetHit& h = d[i].hit;
      hits.push(0, h.flags, h.n, h.tsf, h.t, h.x, h.y);
      if (h.flags & mp::kHitCoinc) {
        coincRate.add();
        history.addCoinc();
        if (ctl.coincLights()) {  // LED mode "coincidences only": light it now
          char b[48];
          if (mp::cmdL(b, sizeof b, h.x, h.y, cfg::kCoincLedHoldMs, 0)) out.send(b);
        }
      }
    }
  }
}

void flushTx() {
  for (int i = 0; i < nTx; i += (int)mp::kHitsPerPkt) {
    uint8_t buf[mp::kPktMax];
    size_t len = mp::encodeHits(txSeq++, tx + i, (size_t)(nTx - i), buf, sizeof buf);
    if (len) net::nowSend(buf, len);
  }
  nTx = 0;
}

void flushChain() {
  for (int i = 0; i < nTxChain; i += (int)cfg::kChainHitsPerPkt) {
    size_t k = (size_t)(nTxChain - i) < cfg::kChainHitsPerPkt ? (size_t)(nTxChain - i) : cfg::kChainHitsPerPkt;
    uint8_t buf[mp::kPktMax];
    size_t len = mp::encodeHits(txSeq++, txChain + i, k, buf, sizeof buf);
    if (len) chainSend(buf, len);
  }
  nTxChain = 0;
}

void sendStatusPacket() {
  mp::UnitStatus s;
  s.unitId = net::unitId16();
  s.mode = (uint8_t)ctl.mode();
  s.light = (uint8_t)ctl.light();
  bool chained = inChain(nowMs());
  bool synced = (fitSource == net::kClockTsf && fit.ready()) || (chained && chain.msg.clk);
  s.flags = (uint8_t)((synced ? 1 : 0) | (ctl.lightBlink() ? 2 : 0) | (persist.ledMode == 'c' ? 4 : 0) |
                      (chained ? 8 : 0));
  s.hvV = (uint16_t)(ctl.haveTelemetry() && ctl.telemetry().hv > 0 ? ctl.telemetry().hv : 0);
  if (ctl.haveTelemetry() && ctl.telemetry().inOk) {
    const mp::TelemetryMsg& t = ctl.telemetry();
    s.vinMv = (uint16_t)(t.vin > 1 ? (t.vin < 65535 ? t.vin : 65535) : 1);   // 0 means "not known"
    s.iinMa = (uint16_t)(t.iin > 0 ? (t.iin < 65535 ? t.iin : 65535) : 0);
  }
  s.rateHz = rate.rate(10);
  s.coincHz = coincRate.rate(10);
  s.ip = net::status().ip;
  int32_t lead = 0;
  s.leadPa = ctl.lead(&lead) ? lead : INT32_MIN;
  uint8_t buf[mp::kPktMax];
  size_t len = mp::encodeStatus(txSeq++, s, buf, sizeof buf);
  if (!len) return;
  net::nowSend(buf, len);
  if (chained) chainSend(buf, len);
}

}  // namespace

// ---------------------------------------------------------------- shared objects

mp::Persist persist;
mp::Controller ctl(out, persist);
mp::TsfFit fit;
mp::CoincEngine coinc;
mp::HitLog hits;
mp::HitMap hitMap;
mp::StripWatch strips;
mp::StartKind espStart = mp::StartKind::Other;
mp::RateMeter rate, coincRate;
mp::History history;
EventLog events;
LinkStats linkStats;
SyncStats syncStats;
ChainState chain;
uint32_t pSeq = 0, tSeq = 0;

void EventLog::add(uint32_t upS, const char* text) {
  Line& l = lines[head];
  l.seq = ++seq;
  l.upS = upS;
  strncpy(l.text, text, sizeof l.text - 1);
  l.text[sizeof l.text - 1] = 0;
  head = (head + 1) % kCap;
  if (n < kCap) ++n;
}

void lock() { xSemaphoreTake(gLock, portMAX_DELAY); }
void unlock() { xSemaphoreGive(gLock); }

uint64_t nowMs() { return (uint64_t)(esp_timer_get_time() / 1000); }

bool inChain(uint64_t now) {
  return chain.have && now - chain.lastMs <= cfg::kChainStaleMs && (chain.msg.in || chain.msg.out);
}

void settingsChanged() { settingsDirty = true; }

void requestRestart(bool forget) {
  restartForget = forget;
  restartAtMs = nowMs() + 1000;
}

const char* peerId(int peer, char* outBuf, size_t cap) {
  const mp::CoincEngine::Peer& p = coinc.peer(peer);
  if (p.haveStatus) snprintf(outBuf, cap, "%04X", p.status.unitId);
  else snprintf(outBuf, cap, "%02X%02X", p.mac[4], p.mac[5]);
  return outBuf;
}

// ---------------------------------------------------------------- setup and loop

// Why this start: esp_reset_reason() sorted for the dashboard.
static mp::StartKind startKind() {
  switch (esp_reset_reason()) {
    case ESP_RST_POWERON: return mp::StartKind::PowerOn;
    case ESP_RST_BROWNOUT:
    case ESP_RST_PWR_GLITCH: return mp::StartKind::Brownout;
    case ESP_RST_PANIC:
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT:
    case ESP_RST_CPU_LOCKUP: return mp::StartKind::Crash;
    case ESP_RST_SW: return mp::StartKind::Restart;  // ours: the dashboard's Restart, new Wi-Fi settings
    case ESP_RST_EXT: return mp::StartKind::Reset;   // EN pulled low: the RP2040's espreset or espflash
    default: return mp::StartKind::Other;
  }
}

void begin() {
  gLock = xSemaphoreCreateMutex();
  // UART0 belongs to the RP2040: no log output on it. (The ROM's boot
  // messages still go out at 115200; the RP2040 drops them by checksum.)
  esp_log_level_set("*", ESP_LOG_NONE);
  RP_UART.setRxBufferSize(cfg::kUartRxBuffer);
  RP_UART.setTxBufferSize(1024);
  RP_UART.begin(cfg::kUartBaud, SERIAL_8N1, cfg::kUartRxPin, cfg::kUartTxPin);
  RP_UART.setDebugOutput(false);

  store::load(persist);
  espStart = startKind();
  if (mp::countStart(persist, espStart)) store::save(persist);
  esp_read_mac(baseMac, ESP_MAC_WIFI_STA);
  applyCoincOptions(false);
  lastFills = persist.fills;
  char b[80];
  snprintf(b, sizeof b, "ESP32 started (%s, %s); %s", cfg::kFirmwareVersion, mp::startName(espStart),
           persist.filled ? "filled before" : "never filled");
  events.add(0, b);
  {
    Guard g;
    ctl.begin(nowMs());
  }
  net::begin(persist.ssid, persist.pass);
  web::begin();
}

void loop() {
  uint64_t now = nowMs();
  {
    Guard g;
    // Lines from the RP2040.
    int budget = 4096;
    while (budget-- > 0 && RP_UART.available() > 0) {
      int c = RP_UART.read();
      if (c < 0) break;
      if (lineAsm.push((char)c)) handleLine(now);
    }
  }
  // Other units' packets.
  net::RxPacket pk;
  for (int k = 0; k < 16 && net::nowReceive(&pk); ++k) {
    Guard g;
    handlePacket(pk, now);
  }
  bool saveNow = false;
  {
    Guard g;
    pollCoincidences(now);
    if (now - lastTxMs >= cfg::kNowBatchMs) {
      lastTxMs = now;
      flushTx();
    }
    if (now - lastChainTxMs >= cfg::kChainBatchMs) {
      lastChainTxMs = now;
      flushChain();
    }
    if (now - lastStatusTxMs >= cfg::kNowStatusMs) {
      lastStatusTxMs = now;
      sendStatusPacket();
    }
    if (now - lastTickMs >= 10) {
      lastTickMs = now;
      ctl.tick(now);
      rate.tick(now);
      coincRate.tick(now);
      history.tick(now, ctl.haveTelemetry() ? ctl.telemetry().hv : 0);
    }
    if (persist.fills != lastFills) {  // a fill: the leak fit starts again
      lastFills = persist.fills;
      history.markFill(now);
    }
    if (persist.xyMatch != lastXy || inChain(now) != chainOpts) applyCoincOptions(inChain(now));
    bool urgent = false;
    if (ctl.takeDirty(&urgent) || settingsDirty) {
      if (urgent || settingsDirty) saveDueMs = now;
      else if (!savePending) saveDueMs = now + 60000;
      savePending = true;
      settingsDirty = false;
    }
    saveNow = savePending && now >= saveDueMs;
    if (saveNow) savePending = false;
  }
  if (saveNow || (restartAtMs && now >= restartAtMs)) {
    mp::Persist copy;
    {
      Guard g;
      copy = persist;
    }
    if (restartAtMs && now >= restartAtMs && restartForget) store::wipe();
    else store::save(copy);
  }
  if (restartAtMs && now >= restartAtMs) {
    RP_UART.flush();
    ESP.restart();
  }
  net::loop(now);
  vTaskDelay(1);  // let the idle task and the web task run
}

}  // namespace app
