// Muon Panel, ESP32-C3 side: every number a builder may want to tune.
//
// Plain C++ (no Arduino includes): the host tests use it too.
// See ../README.md for what each group does and PROTOCOL.md for the link.
#pragma once
#include <stddef.h>
#include <stdint.h>

// The readout board's grid: 22 x 21 strips on the full unit, 8 x 8 on the Muon Panel Mini. Build for the
// Mini by defining MUON_MINI: uncomment the line below, or pass -DMUON_MINI (README.md). Every grid-sized
// number in this firmware and its dashboard follows from these two. The RP2040 reports its own grid at
// start-up (I line) and a mismatch stops the unit with fault GR.
// #define MUON_MINI
#ifdef MUON_MINI
#define MP_COLUMNS 8
#define MP_ROWS 8
#else
#define MP_COLUMNS 22
#define MP_ROWS 21
#endif

namespace cfg {

// ---- Version -------------------------------------------------------------
constexpr const char* kFirmwareVersion = "esp-0.1";

// ---- Link to the RP2040 (PROTOCOL.md) -----------------------------------
constexpr uint32_t kUartBaud = 921600;
constexpr uint32_t kUartRxBuffer = 8192;      // bytes; hits arrive in bursts
constexpr int kUartRxPin = 20;                // U0RXD (from the RP2040's TX)
constexpr int kUartTxPin = 21;                // U0TXD (to the RP2040's RX)
constexpr uint32_t kLinkTimeoutMs = 3000;     // T comes 2/s, P 1/s: 3 s of silence = link down
constexpr uint32_t kLinkQueryMs = 2000;       // while down, send Q this often
constexpr uint32_t kKeepaliveMs = 10000;      // resend D (idempotent) so the RP2040's 30 s watchdog never fires
constexpr uint32_t kLightRefreshMs = 30000;   // resend C this often even if unchanged
constexpr uint32_t kQReplyWindowMs = 1500;    // an I line this soon after our Q is a reply, not a reboot
constexpr int kThresholdMvDefault = 100;      // comparator threshold sent with D (10-1000 mV)

// ---- HV limits ----------------------------------------------------------
constexpr int kHvMaxV = 14100;                // the RP2040 accepts 0-14 100 (its OV trip is 14.4 kV)
constexpr int kWorkMinV = 3000;               // the density-scaled working point is clamped to this range
constexpr int kWorkMaxV = 13900;              // ... 200 V under the scan's top
constexpr int kDefaultWorkV = 11000;          // used only if the very first scan finds no plateau
constexpr int kHvDeadbandV = 20;              // don't resend V for smaller density corrections
// The RP2040 multiplies its V_MON reading by this unit's calibration (command G), as its ADC's reference
// is the bare +3V3 rail: the rail's measured voltage / 3.300, or the present factor x HV probe / reading.
constexpr float kHvCalMin = 0.90f;
constexpr float kHvCalMax = 1.10f;

// ---- Fill mode and the LED gauge (design doc §2.10, §4.5, §7) ----------
constexpr int32_t kFillTargetPa = 10300;      // 1.5 psi above the room
constexpr int32_t kFillBandLowPa = 9000;      // green from ~1.3 psi ...
constexpr int32_t kFillBandHighPa = 13800;    // ... to ~2.0 psi
constexpr int32_t kOverPressurePa = 20700;    // 3 psi: the alarm (kAlarmColumns x kAlarmRows) flashes
constexpr int32_t kGaugeTopPa = 21000;        // the gauge's full scale, 210 mbar over all the rows ...
constexpr int32_t kGaugePaPerRow = kGaugeTopPa / MP_ROWS;   // ... 10 mbar a row on 21 rows (26.25 on 8)
constexpr uint32_t kGaugeHoldMs = 2500;       // gauge patterns expire unless refreshed (each P line)
constexpr uint32_t kGaugeBlinkMs = 250;       // flash half-period
constexpr uint32_t kFillHoldMs = 60000;       // a minute in the band ends fill mode
constexpr int32_t kFillStablePa = 1000;       // ... and the lead must not move more than this meanwhile
constexpr int32_t kGapSensorMinPa = 26500;    // LPS22HH range is 260-1260 hPa; near the ends = off scale
constexpr int32_t kGapSensorMaxPa = 125500;
constexpr int32_t kJumpPa = 1500;             // gap pressure moving this much ...
constexpr uint32_t kJumpWindowMs = 10000;     // ... within this window = a coupler went on
constexpr double kBootDensityChange = 0.05;   // at boot, gap density this far from the last scan's = refill
constexpr uint32_t kRoomStaleMs = 600000;     // a missing room-sensor reading may reuse the last one this long

// ---- Plateau scan (§2.11, §4.7) -----------------------------------------
constexpr int kScanStartV = 8000;             // first scan starts here (later ones ~1.5 kV below the last knee)
constexpr int kScanBelowKneeV = 1500;
constexpr int kScanMinV = 3000;               // the down-sweep stops here
constexpr int kScanMaxV = kHvMaxV;
constexpr int kScanStepV = 100;
constexpr uint32_t kScanSettleMs = 3000;      // after the HV arrives, before counting
constexpr uint32_t kScanDwellMs = 20000;      // ~600 counts at 30 Hz: ~4 % per point
constexpr uint32_t kScanMinDwellMs = 5000;    // ... cut short if the rate is tiny
constexpr uint32_t kScanLowCounts = 10;       //     (fewer than this many hits in kScanMinDwellMs)
constexpr int kScanArriveTolV = 75;           // |hv - target| counts as arrived (the loop regulates to ~10 V)
constexpr uint32_t kScanUnreachableMs = 20000;// HV not arriving this long after the ramp ends = supply's limit
constexpr int kPlateauPoints = 6;             // flat tail needed (600 V)
constexpr float kPlateauFlatTol = 0.08f;      // tail rise and point scatter, as a fraction of its mean
constexpr float kPlateauMinHz = 5.0f;         // a "plateau" below this is no plateau
constexpr float kKneeFraction = 0.95f;        // knee = 95 % of the plateau
constexpr float kDownSweepUntil = 0.5f;       // extend down until the rate falls below this fraction
constexpr int kWorkAboveKneeV = 500;
constexpr int kScanConfirmAboveKneeV = 800;   // sweep on until flat this far above the knee (working point + 300 V)
constexpr float kScanMaxHz = 1000.0f;         // stop climbing if the rate gets absurd (noise, not muons)

// ---- Health (§4.7 item 4) -----------------------------------------------
constexpr uint32_t kRescanIntervalS = 7u * 24u * 3600u;
constexpr int kKneeDriftAmberV = 300;
constexpr float kRateDropAmber = 0.10f;
constexpr uint32_t kRateWindowMin = 360;      // 6 h trailing mean vs the reference
constexpr uint32_t kLeadLostAmberS = 24u * 3600u;
constexpr int32_t kLeadLostPa = 200;          // lead below 2 mbar counts as lost (sensor tolerance)
constexpr int32_t kLeadRegainPa = 500;
constexpr uint32_t kRetryShortMs = 30000;     // NR, PG, SN: retry this often
constexpr uint32_t kRetryLongMs = 300000;     // OV, OC, SP, DS: retry after 5 min ...
constexpr int kMaxLongRetriesPerHour = 3;     // ... at most this often, then stay red
constexpr uint32_t kFaultGraceMs = 3000;      // ignore T state=fault this long after a retry
// Dead and noisy strips: hits on each strip over windows of kStripWindowHits hits in run mode (~1.5 min),
// against the busier layer's median strip (a muon fires one X and one Y, so both layers' medians match).
constexpr uint32_t kStripWindowHits = 3000;   // ~140 hits a strip
constexpr uint32_t kStripMinMedian = 32;      // judge a window only if the median strip has this many
constexpr uint32_t kStripQuietDiv = 4;        // not firing: under a quarter of the median
constexpr uint32_t kStripNoisyMul = 4;        // noisy: over four times the median
constexpr uint32_t kRestartAmberS = 24u * 3600u;  // a brownout, crash or watchdog restart stays amber this long

// ---- Wi-Fi (§2.12) -------------------------------------------------------
constexpr const char* kApPrefix = "MuonPanel-";
constexpr const char* kApPassword = "muonpanel";  // WPA2 for the units' own network ("" = open)
constexpr int kApChannel = 6;
constexpr uint32_t kStaJoinTimeoutMs = 15000;
constexpr uint32_t kStaLostRejoinMs = 60000;  // disconnected this long: run the join procedure again
constexpr uint32_t kApMergeScanMs = 300000;   // a lone AP looks for a lower-named one this often

// ---- Clock sync (PROTOCOL.md "Time") ------------------------------------
constexpr int kSyncGpio = 4;
constexpr uint32_t kSyncPulseUs = 100;
constexpr uint32_t kSyncEarlyUs = 1000;       // wake this early, then poll the TSF to the whole second
constexpr int64_t kSyncMaxBracketUs = 20;     // TSF reads around the edge further apart = discard
constexpr int kFitPairs = 10;
constexpr int64_t kFitOutlierUs = 500;        // a pair this far off the fit is an outlier ...
constexpr int kFitOutliersToReset = 2;        // ... two in a row restart the fit (TSF or counter jumped)
constexpr double kFitMaxPpm = 1000.0;

// ---- ESP-NOW and coincidences (§2.12) -----------------------------------
constexpr uint32_t kNowBatchMs = 10;
constexpr uint32_t kNowStatusMs = 1000;
constexpr int64_t kCoincWindowUs = 100;
constexpr uint32_t kCoincHoldMs = 20;         // coincidence LED mode: wait this long for the others' hits
constexpr int kXYTolChannels = 1;             // stacked partner: cells must match within +-1 channel
constexpr uint32_t kCoincLedHoldMs = 50;      // how long a matched hit is lit (as the RP2040 does in mode a)
constexpr uint32_t kPeerTimeoutMs = 10000;

// ---- The wired chain (§2.12, PROTOCOL.md "The chain") -------------------
// In a chain, hits carry the chain's clock and go along the chain, not over ESP-NOW.
constexpr uint32_t kChainBatchMs = 20;        // hits go along the chain in packets this often
constexpr size_t kChainHitsPerPkt = 5;        // 6 (MAC) + 8 + 16 * 5 = 94 bytes, the most an N line carries
constexpr int64_t kCoincWindowChainUs = 20;   // the chain clock is good to a couple of us a hop
constexpr uint32_t kCoincHoldChainMs = 100;   // a packet waits up to ~5 ms a hop for its turn on the wire
constexpr uint32_t kChainStaleMs = 3000;      // no W line for this long (1 a second): not in a chain
constexpr int32_t kVinLowMv = 4000;           // the input: warn below (the boost runs to ~3 V; the cable is losing a lot)
constexpr int32_t kIinHighMa = 2700;          // the input: warn above (a 3 A charger's limit is near)
constexpr int32_t kV5LowMv = 5000;            // the 5.2 V rail: warn below (the boost is at its current limit)

// ---- Web --------------------------------------------------------------
constexpr int kHttpPort = 80;
constexpr int kStreamPort = 2323;             // newline-delimited JSON for a laptop: nc <unit> 2323
constexpr int kMaxStreamClients = 3;

// ---- Grid -------------------------------------------------------------
constexpr int kColumns = MP_COLUMNS;          // X strips, bit k = column k, left to right
constexpr int kRows = MP_ROWS;                // Y strips, row 0 nearest the service edge
constexpr int kStrips = kColumns + kRows;     // comparator channels: 43 (16)
static_assert(kColumns <= 32 && kRows <= 32, "strip masks are 32 bits");
constexpr uint32_t kAllColumns = (1u << kColumns) - 1;
constexpr uint32_t kAllRows = (1u << kRows) - 1;
// The grid is a row/column matrix with 1k on every line: a pattern of c columns x r rows lights each of
// its LEDs with ~1.5 mA / (c + r), against 0.75 mA for a hit's one LED. So the gauge lights few lines:
// its bar every third column (3-18 of 22; 3 and 6 of 8), its band markers the two outer columns; the RP2040
// shows the two in turn (mode p). The alarm is a sparse lattice: lines spread evenly over the grid, about
// 2 of every 7 columns and 1 of every 4 rows (6 x 5 = 30 dots on the full grid, ~140 uA each; the 4
// corners of the Mini's, ~375 uA each), at least 3.5 x what the whole grid gives each LED (~35 uA, ~95 uA).
constexpr uint32_t everyThirdInside(int n) {          // columns 3, 6, ... short of the last
  uint32_t m = 0;
  for (int c = 3; c < n - 1; c += 3) m |= 1u << c;
  return m;
}
constexpr uint32_t spread(int lines, int n) {         // `lines` of n, evenly from the first to the last
  uint32_t m = 0;
  for (int i = 0; i < lines; ++i) m |= 1u << ((2 * i * (n - 1) + (lines - 1)) / (2 * (lines - 1)));
  return m;
}
constexpr uint32_t kGaugeBarColumns = everyThirdInside(kColumns);
constexpr uint32_t kGaugeBandColumns = 1u | 1u << (kColumns - 1);
constexpr uint32_t kAlarmColumns = spread(kColumns * 2 / 7, kColumns);
constexpr uint32_t kAlarmRows = spread(kRows / 4, kRows);
static_assert(kColumns * 2 / 7 >= 2 && kRows / 4 >= 2, "the alarm needs two lines each way");

}  // namespace cfg
