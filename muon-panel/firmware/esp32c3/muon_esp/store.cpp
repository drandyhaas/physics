#include "store.h"

#include <Preferences.h>
#include <string.h>

namespace store {

namespace {
const char* kNs = "muon";
}

void load(mp::Persist& p) {
  Preferences pr;
  if (!pr.begin(kNs, true)) return;  // first boot: defaults
  p.filled = pr.getBool("filled", p.filled);
  p.fills = pr.getUInt("fills", p.fills);
  p.pendingFillScan = pr.getBool("pendFill", p.pendingFillScan);
  p.scanOk = pr.getBool("scanOk", p.scanOk);
  p.scanFailed = pr.getBool("scanFail", p.scanFailed);
  p.kneeV = pr.getInt("knee", p.kneeV);
  p.workV = pr.getInt("work", p.workV);
  p.rhoRef = pr.getFloat("rhoRef", p.rhoRef);
  p.kneeFillV = pr.getInt("kneeFill", p.kneeFillV);
  p.rhoFill = pr.getFloat("rhoFill", p.rhoFill);
  p.kneeDriftV = pr.getInt("kneeDrift", p.kneeDriftV);
  p.plateauHz = pr.getFloat("plateau", p.plateauHz);
  p.rateRefHz = pr.getFloat("rateRef", p.rateRefHz);
  p.rateRefFromRun = pr.getBool("rateRefRun", p.rateRefFromRun);
  p.scanAgeS = pr.getUInt("scanAge", p.scanAgeS);
  size_t n = pr.getBytesLength("curve");
  if (n % sizeof(mp::SavedPoint) == 0 && n <= sizeof p.curve) {
    p.nCurve = (uint8_t)(n / sizeof(mp::SavedPoint));
    if (n) pr.getBytes("curve", p.curve, n);
  }
  String led = pr.getString("led", String(p.ledMode));
  if (led.length() == 1 && (led[0] == 'a' || led[0] == 'c' || led[0] == 'o')) p.ledMode = led[0];
  p.xyMatch = pr.getBool("xy", p.xyMatch);
  p.thresholdMv = pr.getInt("vth", p.thresholdMv);
  float cal = pr.getFloat("hvCal", p.hvCal);
  if (cal >= cfg::kHvCalMin && cal <= cfg::kHvCalMax) p.hvCal = cal;
  p.brownouts = pr.getUInt("brownouts", p.brownouts);
  p.crashes = pr.getUInt("crashes", p.crashes);
  String ssid = pr.getString("ssid", "");
  String pass = pr.getString("pass", "");
  strncpy(p.ssid, ssid.c_str(), sizeof p.ssid - 1);
  p.ssid[sizeof p.ssid - 1] = 0;
  strncpy(p.pass, pass.c_str(), sizeof p.pass - 1);
  p.pass[sizeof p.pass - 1] = 0;
  pr.end();
}

void save(const mp::Persist& p) {
  Preferences pr;
  if (!pr.begin(kNs, false)) return;
  pr.putBool("filled", p.filled);
  pr.putUInt("fills", p.fills);
  pr.putBool("pendFill", p.pendingFillScan);
  pr.putBool("scanOk", p.scanOk);
  pr.putBool("scanFail", p.scanFailed);
  pr.putInt("knee", p.kneeV);
  pr.putInt("work", p.workV);
  pr.putFloat("rhoRef", p.rhoRef);
  pr.putInt("kneeFill", p.kneeFillV);
  pr.putFloat("rhoFill", p.rhoFill);
  pr.putInt("kneeDrift", p.kneeDriftV);
  pr.putFloat("plateau", p.plateauHz);
  pr.putFloat("rateRef", p.rateRefHz);
  pr.putBool("rateRefRun", p.rateRefFromRun);
  pr.putUInt("scanAge", p.scanAgeS);
  pr.putBytes("curve", p.curve, p.nCurve * sizeof(mp::SavedPoint));
  char led[2] = {p.ledMode, 0};
  pr.putString("led", led);
  pr.putBool("xy", p.xyMatch);
  pr.putInt("vth", p.thresholdMv);
  pr.putFloat("hvCal", p.hvCal);
  pr.putUInt("brownouts", p.brownouts);
  pr.putUInt("crashes", p.crashes);
  pr.putString("ssid", p.ssid);
  pr.putString("pass", p.pass);
  pr.end();
}

void wipe() {
  Preferences pr;
  if (!pr.begin(kNs, false)) return;
  pr.clear();
  pr.end();
}

}  // namespace store
