// The ESP32's slow logic (design doc §2.11, §4.7; PROTOCOL.md): fill mode
// and the LED gauge, the plateau scan, density-scaled HV, health and the
// status light, fault retries, and keeping the RP2040 told.
//
// Plain C++, no Arduino includes: the glue feeds it parsed lines, hit
// notifications and the time, and gives it an Out to send commands with.
#pragma once
#include <stdint.h>

#include "config.h"
#include "gas.h"
#include "proto.h"
#include "scan.h"

namespace mp {

enum class Mode : uint8_t { Boot, Fill, Scan, Run, Fault };
enum class Light : uint8_t { Off, Green, Blue, Amber, Red };
const char* modeName(Mode m);
const char* lightName(Light l);

struct SavedPoint {  // one scan point as kept in NVS
  uint16_t v;
  uint16_t seconds;
  float rate;
};

// Everything that must survive a reboot. The glue loads it from NVS before
// begin() and saves it when takeDirty() says so.
struct Persist {
  bool filled = false;
  uint32_t fills = 0;
  bool pendingFillScan = false;  // a fill happened; the next good scan sets the fill knee
  bool scanOk = false;           // a scan has found a plateau (workV/rhoRef are real)
  bool scanFailed = false;       // the latest scan found none (amber)
  int32_t kneeV = 0;
  int32_t workV = 0;             // working point at density rhoRef
  float rhoRef = 0;              // gap P/T at the last scan, Pa/K
  int32_t kneeFillV = 0;         // knee of the first good scan after the last fill
  float rhoFill = 0;             // ... and its density
  int32_t kneeDriftV = 0;        // latest knee scaled to rhoFill, minus kneeFillV
  float plateauHz = 0;
  float rateRefHz = 0;           // "usual" rate for the rate-drop check
  bool rateRefFromRun = false;   // rateRefHz is a 6 h running mean (not the scan's plateau)
  uint32_t scanAgeS = 0;         // powered seconds since the last scan
  uint8_t nCurve = 0;
  SavedPoint curve[kMaxScanPoints];
  // settings
  char ledMode = 'a';            // 'a' all hits, 'c' coincidences, 'o' off
  bool xyMatch = false;
  int32_t thresholdMv = cfg::kThresholdMvDefault;
  float hvCal = 1.0f;            // this unit's V_MON calibration, sent to the RP2040 with G (config.h)
  char ssid[33] = "";
  char pass[65] = "";
  // the ESP32's own starts after a brownout or a crash (panic, watchdog), since the last "forget"
  uint32_t brownouts = 0, crashes = 0;
};

// Why the ESP32 last started (the glue sorts esp_reset_reason() into these).
enum class StartKind : uint8_t { PowerOn, Brownout, Crash, Restart, Reset, Other };
const char* startName(StartKind k);
bool countStart(Persist& p, StartKind k);  // adds a brownout or crash to the totals; true if it did (save)

class Controller {
 public:
  class Out {
   public:
    virtual ~Out() {}
    virtual void send(const char* body) = 0;  // command body; the glue adds "*XX\n"
    virtual void note(const char* text) = 0;  // event log line for the dashboard
  };

  struct Health {
    bool kneeDrift = false, rateDrop = false, leadLost = false, scanFailed = false;
    bool rate6hValid = false;
    float rate6hHz = 0;
    uint64_t leadLostMs = 0;
    bool amber() const { return kneeDrift || rateDrop || leadLost || scanFailed; }
  };

  Controller(Out& out, Persist& p);

  void begin(uint64_t nowMs);
  // Every valid line from the RP2040 (hits are counted here too).
  void onMessage(const Message& m, uint64_t nowMs);
  void tick(uint64_t nowMs);

  // Dashboard actions.
  void setLedMode(char m);
  void setThreshold(int mv);
  bool setHvCal(float cal);  // false (and unchanged) outside kHvCalMin-kHvCalMax
  void requestRescan(uint64_t nowMs);
  void requestFill(uint64_t nowMs);
  void skipFill(uint64_t nowMs);
  void clearFault(uint64_t nowMs);

  // Persist changed since the last call? urgent = save now (else within a minute or so).
  bool takeDirty(bool* urgent);

  // Views.
  Mode mode() const { return mode_; }
  const char* modeReason() const { return reason_; }
  uint64_t modeSinceMs() const { return modeSinceMs_; }
  Light light() const { return light_; }
  bool lightBlink() const { return blink_; }
  bool linkUp() const { return linkUp_; }
  bool coincLights() const { return linkUp_ && mode_ != Mode::Fill && p_.ledMode == 'c'; }
  bool haveTelemetry() const { return haveTel_; }
  const TelemetryMsg& telemetry() const { return tel_; }
  bool havePressure() const { return havePres_; }
  const PressureMsg& pressure() const { return pres_; }
  bool haveInfo() const { return haveInfo_; }
  const InfoMsg& info() const { return info_; }
  int hvTarget() const { return wantV_; }
  bool densityValid() const { return rhoN_ > 0; }
  double density() const { return rhoN_ ? rhoSum_ / rhoN_ : 0; }
  bool lead(int32_t* leadPa) const;  // false if no gap or room reading
  const GaugeView& gauge() const { return gauge_; }
  uint64_t fillInBandMs(uint64_t nowMs) const { return bandTiming_ ? nowMs - bandSinceMs_ : 0; }
  const Scanner& scanner() const { return scanner_; }
  Health health(uint64_t nowMs) const;
  const char* faultCode() const { return faultCode_; }
  const char* faultText() const { return faultText_; }
  bool faultLatched() const { return faultLatched_; }
  int64_t faultRetryInMs(uint64_t nowMs) const;
  uint32_t stuckCount() const { return stuckCount_; }
  const char* lastStuck() const { return lastStuck_; }
  uint32_t rpReboots() const { return rpReboots_; }
  // The RP2040's last restart that we didn't ask for: its cause, and how long ago (-1: none since we started).
  const char* rpRebootWhy() const { return rebootWhy_; }
  int64_t rpRebootAgoMs(uint64_t nowMs) const { return rpReboots_ ? (int64_t)(nowMs - lastRebootMs_) : -1; }
  const Persist& persist() const { return p_; }

 private:
  void onHit();
  int runTarget() const;
  void setMode(Mode m, const char* reason, uint64_t nowMs);
  void decideAtBoot(uint64_t nowMs);
  void enterFill(const char* reason, uint64_t nowMs);
  void exitFill(const char* reason, uint64_t nowMs);
  void startScan(const char* reason, uint64_t nowMs);
  void finishScan(uint64_t nowMs);
  void enterRun(const char* reason, uint64_t nowMs);
  void enterFault(const char* code, const char* text, uint64_t nowMs);
  void retryFault(uint64_t nowMs);
  void reassert(uint64_t nowMs);
  void rpRebooted(const char* why, uint64_t nowMs);

  void onTelemetry(const TelemetryMsg& t, uint64_t nowMs);
  void onPressure(const PressureMsg& p, uint64_t nowMs);
  void refreshGauge(uint64_t nowMs);
  bool roomReading(int32_t* roomPa, uint64_t nowMs) const;
  void healthTick(uint64_t nowMs);
  void computeLight(uint64_t nowMs);
  void applyOutputs(uint64_t nowMs);

  void sendV(int v, uint64_t nowMs);
  void sendG();
  void sendM(char m);
  void sendC();
  void sendD(uint64_t nowMs);
  void sendQ(uint64_t nowMs);
  void sendL(uint32_t x, uint32_t y, uint32_t holdMs, uint32_t blinkMs);
  void notef(const char* fmt, ...);
  void markDirty(bool urgent) {
    dirty_ = true;
    if (urgent) dirtyUrgent_ = true;
  }

  Out& out_;
  Persist& p_;

  uint64_t now_ = 0;
  Mode mode_ = Mode::Boot;
  uint64_t modeSinceMs_ = 0;
  char reason_[64] = "starting";

  // link
  bool linkUp_ = false;
  uint64_t lastRxMs_ = 0, lastQMs_ = 0, linkUpSinceMs_ = 0, lastRebootMs_ = 0;
  bool everLinked_ = false;
  bool qPending_ = false;
  uint32_t rpReboots_ = 0;
  char rebootWhy_[24] = "";
  bool haveInfo_ = false;
  InfoMsg info_ = {};

  // latest readings
  bool haveTel_ = false;
  TelemetryMsg tel_ = {};
  uint64_t telMs_ = 0;
  bool havePres_ = false;
  PressureMsg pres_ = {};
  uint64_t presMs_ = 0;
  bool presSinceLink_ = false;
  int32_t lastRoomPa_ = 0;
  uint64_t lastRoomMs_ = 0;
  bool haveRoom_ = false;

  // density (mean of the last minute of P lines)
  static constexpr int kRhoN = 60;
  double rhoRing_[kRhoN] = {};
  int rhoHead_ = 0, rhoN_ = 0;
  double rhoSum_ = 0;

  // outputs
  int wantV_ = -1;  // -1 = leave the RP2040's target alone
  int sentV_ = -1;
  uint64_t lastVSendMs_ = 0;
  int vMismatch_ = 0;
  char sentMode_ = 0;
  Light light_ = Light::Blue;
  bool blink_ = true;
  Light sentLight_ = Light::Off;
  bool sentBlink_ = false;
  bool lightSent_ = false;
  uint64_t lightSentMs_ = 0;
  uint64_t lastKeepaliveMs_ = 0;
  bool keepaliveSent_ = false;
  bool calSent_ = false;

  // fill
  GaugeView gauge_;
  bool bandTiming_ = false;
  uint64_t bandSinceMs_ = 0;
  int32_t bandRefLead_ = 0;
  JumpDetector jump_{cfg::kJumpPa, cfg::kJumpWindowMs};
  LeadWatch leadWatch_{cfg::kLeadLostPa, cfg::kLeadRegainPa};

  // scan
  Scanner scanner_;
  double scanRhoSum_ = 0;
  int scanRhoN_ = 0;

  // fault
  char faultCode_[4] = "";
  char faultText_[80] = "";
  uint64_t faultSinceMs_ = 0;
  bool faultLatched_ = false;
  Mode returnMode_ = Mode::Run;
  uint64_t longRetries_[cfg::kMaxLongRetriesPerHour] = {};
  uint64_t graceUntilMs_ = 0;
  uint32_t stuckCount_ = 0;
  char lastStuck_[80] = "";

  // health: per-minute hit counts while running with the HV on
  static constexpr int kMinBins = (int)cfg::kRateWindowMin;
  uint16_t minCount_[kMinBins] = {};
  bool minValid_[kMinBins] = {};
  int minHead_ = 0, minN_ = 0;
  uint32_t curMinCount_ = 0;
  bool curMinValid_ = false;
  uint64_t curMinStartMs_ = 0;
  uint64_t lastAgeMs_ = 0;
  uint32_t ageSinceSaveS_ = 0;

  bool dirty_ = false, dirtyUrgent_ = false;
};

}  // namespace mp
