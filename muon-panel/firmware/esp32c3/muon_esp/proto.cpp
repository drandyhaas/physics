#include "proto.h"

#include <stdio.h>
#include <string.h>

#include "config.h"

namespace mp {

namespace {

const char kHex[] = "0123456789ABCDEF";

int hexVal(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return -1;
}

bool parseU64(const char* s, uint64_t& v) {
  if (!*s) return false;
  uint64_t r = 0;
  for (; *s; ++s) {
    if (*s < '0' || *s > '9') return false;
    uint64_t d = (uint64_t)(*s - '0');
    if (r > (UINT64_MAX - d) / 10) return false;
    r = r * 10 + d;
  }
  v = r;
  return true;
}

bool parseI32(const char* s, int32_t& v) {
  bool neg = false;
  if (*s == '-' || *s == '+') {
    neg = (*s == '-');
    ++s;
  }
  uint64_t u;
  if (!parseU64(s, u)) return false;
  if (u > (neg ? 2147483648ull : 2147483647ull)) return false;
  v = neg ? (int32_t)(-(int64_t)u) : (int32_t)u;
  return true;
}

bool parseHex32(const char* s, uint32_t& v) {
  if (!*s) return false;
  uint64_t r = 0;
  int digits = 0;
  for (; *s; ++s) {
    int h = hexVal(*s);
    if (h < 0) return false;
    if (++digits > 8) return false;
    r = (r << 4) | (uint64_t)h;
  }
  v = (uint32_t)r;
  return true;
}

bool isDash(const char* s) { return s[0] == '-' && s[1] == 0; }

void copyStr(char* dst, size_t cap, const char* src) {
  size_t n = strlen(src);
  if (n >= cap) n = cap - 1;
  memcpy(dst, src, n);
  dst[n] = 0;
}

// Appends v as lower-case hex (no 0x). Returns chars written.
size_t putHex(char* out, size_t cap, uint32_t v) {
  char tmp[9];
  size_t n = 0;
  do {
    tmp[n++] = "0123456789abcdef"[v & 0xF];
    v >>= 4;
  } while (v && n < 8);
  if (n + 1 > cap) return 0;
  for (size_t i = 0; i < n; ++i) out[i] = tmp[n - 1 - i];
  out[n] = 0;
  return n;
}

}  // namespace

uint8_t xorChecksum(const char* s, size_t n) {
  uint8_t c = 0;
  for (size_t i = 0; i < n; ++i) c ^= (uint8_t)s[i];
  return c;
}

size_t frameLine(const char* body, char* out, size_t cap) {
  size_t n = strlen(body);
  if (n + 3 > kMaxLine || n + 5 > cap) return 0;
  memcpy(out, body, n);
  uint8_t cs = xorChecksum(body, n);
  out[n] = '*';
  out[n + 1] = kHex[cs >> 4];
  out[n + 2] = kHex[cs & 0xF];
  out[n + 3] = '\n';
  out[n + 4] = 0;
  return n + 4;
}

size_t fmtU64(char* out, size_t cap, uint64_t v) {
  char tmp[21];
  size_t n = 0;
  do {
    tmp[n++] = (char)('0' + v % 10);
    v /= 10;
  } while (v);
  if (n + 1 > cap) {
    if (cap) out[0] = 0;
    return 0;
  }
  for (size_t i = 0; i < n; ++i) out[i] = tmp[n - 1 - i];
  out[n] = 0;
  return n;
}

size_t fmtI64(char* out, size_t cap, int64_t v) {
  if (v >= 0) return fmtU64(out, cap, (uint64_t)v);
  if (cap < 3) {
    if (cap) out[0] = 0;
    return 0;
  }
  out[0] = '-';
  uint64_t mag = (uint64_t)(-(v + 1)) + 1;  // safe for INT64_MIN
  size_t n = fmtU64(out + 1, cap - 1, mag);
  return n ? n + 1 : 0;
}

const char* hvStateName(HvState s) {
  switch (s) {
    case HvState::Off: return "off";
    case HvState::Ramp: return "ramp";
    case HvState::On: return "on";
    case HvState::Fault: return "fault";
  }
  return "?";
}

const char* parseResultName(ParseResult r) {
  switch (r) {
    case ParseResult::Ok: return "ok";
    case ParseResult::Empty: return "empty";
    case ParseResult::TooLong: return "too long";
    case ParseResult::NoChecksum: return "no checksum";
    case ParseResult::BadChecksum: return "bad checksum";
    case ParseResult::UnknownLetter: return "unknown letter";
    case ParseResult::BadFields: return "bad fields";
  }
  return "?";
}

ParseResult parseLine(const char* line, size_t len, Message& out) {
  while (len && (line[len - 1] == '\r' || line[len - 1] == '\n')) --len;
  if (len == 0) return ParseResult::Empty;
  if (len > kMaxLine) return ParseResult::TooLong;
  // "<body>*XX": the star must be exactly three from the end.
  if (len < 4 || line[len - 3] != '*') return ParseResult::NoChecksum;
  int h1 = hexVal(line[len - 2]), h0 = hexVal(line[len - 1]);
  if (h1 < 0 || h0 < 0) return ParseResult::NoChecksum;
  size_t bodyLen = len - 3;
  if (xorChecksum(line, bodyLen) != (uint8_t)(h1 * 16 + h0)) return ParseResult::BadChecksum;

  // Split the body into tokens on spaces (runs of spaces tolerated).
  char buf[kMaxLine + 1];
  memcpy(buf, line, bodyLen);
  buf[bodyLen] = 0;
  constexpr int kMaxTok = 20;
  char* tok[kMaxTok];
  size_t tokPos[kMaxTok];  // offset of each token in the body (for free text)
  int nt = 0;
  for (size_t i = 0; i < bodyLen && nt < kMaxTok;) {
    while (i < bodyLen && buf[i] == ' ') buf[i++] = 0;
    if (i >= bodyLen) break;
    tok[nt] = &buf[i];
    tokPos[nt] = i;
    ++nt;
    while (i < bodyLen && buf[i] != ' ') ++i;
  }
  // Terminate tokens.
  for (size_t i = 0; i < bodyLen; ++i)
    if (buf[i] == ' ') buf[i] = 0;
  if (nt == 0 || strlen(tok[0]) != 1) return ParseResult::UnknownLetter;

  // Free text after token k, taken from the original line (spaces kept).
  auto restAfter = [&](int k, char* dst, size_t cap) {
    if (nt <= k + 1) {
      dst[0] = 0;
      return;
    }
    size_t from = tokPos[k + 1];
    size_t n = bodyLen - from;
    if (n >= cap) n = cap - 1;
    memcpy(dst, line + from, n);
    dst[n] = 0;
  };

  Message m;
  switch (tok[0][0]) {
    case 'I': {
      if (nt < 4) return ParseResult::BadFields;
      m.kind = MsgKind::Info;
      copyStr(m.info.ver, sizeof m.info.ver, tok[1]);
      copyStr(m.info.reset, sizeof m.info.reset, tok[2]);
      copyStr(m.info.uid, sizeof m.info.uid, tok[3]);
      // the RP2040's grid, columns and rows (older RP2040 firmware sends none: 0 = not said)
      int32_t gc = 0, gr = 0;
      m.info.columns = m.info.rows = 0;
      if (nt > 5 && parseI32(tok[4], gc) && parseI32(tok[5], gr) && gc > 0 && gc <= 32 && gr > 0 && gr <= 32) {
        m.info.columns = (uint8_t)gc;
        m.info.rows = (uint8_t)gr;
      }
      break;
    }
    case 'H': {
      if (nt < 5) return ParseResult::BadFields;
      m.kind = MsgKind::Hit;
      uint64_t n64;
      if (!parseU64(tok[1], m.hit.t) || !parseHex32(tok[2], m.hit.x) || !parseHex32(tok[3], m.hit.y) ||
          !parseU64(tok[4], n64))
        return ParseResult::BadFields;
      m.hit.x &= cfg::kAllColumns;
      m.hit.y &= cfg::kAllRows;
      m.hit.n = n64 > 0xFFFFFFFFull ? 0xFFFFFFFFu : (uint32_t)n64;
      // tok[5], tok[6]: crosstalk (not used here); tok[7]: the chain clock, in a chain
      m.hit.chained = nt > 7 && parseU64(tok[7], m.hit.ct);
      if (!m.hit.chained) m.hit.ct = 0;
      break;
    }
    case 'S': {
      if (nt < 2) return ParseResult::BadFields;
      m.kind = MsgKind::Sync;
      if (!parseU64(tok[1], m.sync.t)) return ParseResult::BadFields;
      break;
    }
    case 'T': {
      if (nt < 13) return ParseResult::BadFields;
      m.kind = MsgKind::Telemetry;
      TelemetryMsg& t = m.tel;
      if (!parseU64(tok[1], t.t)) return ParseResult::BadFields;
      const char* st = tok[2];
      if (!strcmp(st, "off")) t.state = HvState::Off;
      else if (!strcmp(st, "ramp")) t.state = HvState::Ramp;
      else if (!strcmp(st, "on")) t.state = HvState::On;
      else if (!strcmp(st, "fault")) t.state = HvState::Fault;
      else return ParseResult::BadFields;
      int32_t pg;
      if (!parseI32(tok[3], t.set) || !parseI32(tok[4], t.ramp) || !parseI32(tok[5], t.hv) ||
          !parseI32(tok[6], t.i_na) || !parseI32(tok[7], t.duty) || !parseI32(tok[8], t.vth) ||
          !parseI32(tok[9], t.v12) || !parseI32(tok[10], pg) || !parseI32(tok[12], t.sparks))
        return ParseResult::BadFields;
      t.pg = pg != 0;
      t.inOk = false;                              // older RP2040 firmware ends at sparks
      t.vin = t.iin = 0;
      t.v5 = -1;
      if (nt >= 16) {
        if (!isDash(tok[13]) || !isDash(tok[14])) {
          if (!parseI32(tok[13], t.vin) || !parseI32(tok[14], t.iin)) return ParseResult::BadFields;
          t.inOk = true;
        }
        if (!parseI32(tok[15], t.v5)) return ParseResult::BadFields;
      }
      if (isDash(tok[11])) t.fault[0] = 0;
      else copyStr(t.fault, sizeof t.fault, tok[11]);
      break;
    }
    case 'P': {
      if (nt < 7) return ParseResult::BadFields;
      m.kind = MsgKind::Pressure;
      PressureMsg& p = m.pres;
      if (!parseU64(tok[1], p.t)) return ParseResult::BadFields;
      p.gapOk = !isDash(tok[2]) && !isDash(tok[3]);
      p.gapPa = p.gapC100 = 0;
      if (p.gapOk && (!parseI32(tok[2], p.gapPa) || !parseI32(tok[3], p.gapC100))) return ParseResult::BadFields;
      p.roomOk = !isDash(tok[4]) && !isDash(tok[5]);
      p.roomPa = p.roomC100 = 0;
      if (p.roomOk && (!parseI32(tok[4], p.roomPa) || !parseI32(tok[5], p.roomC100)))
        return ParseResult::BadFields;
      p.rhOk = !isDash(tok[6]);
      p.roomRh100 = 0;
      if (p.rhOk && !parseI32(tok[6], p.roomRh100)) return ParseResult::BadFields;
      break;
    }
    case 'W': {
      if (nt < 6) return ParseResult::BadFields;
      m.kind = MsgKind::Chain;
      int32_t v[5];
      for (int k = 0; k < 5; ++k)
        if (!parseI32(tok[k + 1], v[k])) return ParseResult::BadFields;
      if (v[0] < 0 || v[1] < 1) return ParseResult::BadFields;
      m.chain.pos = v[0];
      m.chain.panels = v[1];
      m.chain.in = v[2] != 0;
      m.chain.out = v[3] != 0;
      m.chain.clk = v[4] != 0;
      break;
    }
    case 'N': {
      if (nt != 3) return ParseResult::BadFields;
      m.kind = MsgKind::Net;
      uint32_t unit;
      size_t hl = strlen(tok[2]);
      if (!parseHex32(tok[1], unit) || unit > 0xFFFF || hl == 0 || hl % 2 || hl / 2 > kNetMax)
        return ParseResult::BadFields;
      m.net.unit = (uint16_t)unit;
      m.net.len = (uint8_t)(hl / 2);
      for (size_t i = 0; i < m.net.len; ++i) {
        int hi = hexVal(tok[2][2 * i]), lo = hexVal(tok[2][2 * i + 1]);
        if (hi < 0 || lo < 0) return ParseResult::BadFields;
        m.net.data[i] = (uint8_t)(hi * 16 + lo);
      }
      break;
    }
    case 'F': {
      if (nt < 2) return ParseResult::BadFields;
      m.kind = MsgKind::Fault;
      copyStr(m.fault.code, sizeof m.fault.code, tok[1]);
      restAfter(1, m.fault.text, sizeof m.fault.text);
      break;
    }
    case 'A': {
      if (nt < 3 || strlen(tok[1]) != 1) return ParseResult::BadFields;
      m.kind = MsgKind::Ack;
      m.ack.letter = tok[1][0];
      if (!strcmp(tok[2], "ok")) m.ack.ok = true;
      else if (!strcmp(tok[2], "err")) m.ack.ok = false;
      else return ParseResult::BadFields;
      restAfter(2, m.ack.text, sizeof m.ack.text);
      break;
    }
    default:
      return ParseResult::UnknownLetter;
  }
  out = m;
  return ParseResult::Ok;
}

bool LineAssembler::push(char c) {
  if (ready_) {
    ready_ = false;
    len_ = 0;
    buf_[0] = 0;
  }
  if (c == '\n') {
    if (overflow_) {
      overflow_ = false;
      len_ = 0;
      return false;
    }
    while (len_ && buf_[len_ - 1] == '\r') --len_;
    buf_[len_] = 0;
    if (len_ == 0) return false;
    ready_ = true;
    return true;
  }
  if (overflow_) return false;
  if (len_ >= kMaxLine + 1) {  // one spare for a trailing '\r'
    overflow_ = true;
    ++overflows_;
    len_ = 0;
    return false;
  }
  buf_[len_++] = c;
  return false;
}

size_t cmdV(char* out, size_t cap, int volts) {
  if (volts < 0) volts = 0;
  if (volts > cfg::kHvMaxV) volts = cfg::kHvMaxV;
  int n = snprintf(out, cap, "V %d", volts);
  return (n > 0 && (size_t)n < cap) ? (size_t)n : 0;
}

size_t cmdG(char* out, size_t cap, float cal) {
  if (cal > cfg::kHvCalMax) cal = cfg::kHvCalMax;
  if (!(cal >= cfg::kHvCalMin)) cal = cal < cfg::kHvCalMin ? cfg::kHvCalMin : 1.0f;  // below, or NaN
  int n = snprintf(out, cap, "G %.4f", (double)cal);
  return (n > 0 && (size_t)n < cap) ? (size_t)n : 0;
}

size_t cmdD(char* out, size_t cap, int mv) {
  if (mv < 10) mv = 10;
  if (mv > 1000) mv = 1000;
  int n = snprintf(out, cap, "D %d", mv);
  return (n > 0 && (size_t)n < cap) ? (size_t)n : 0;
}

size_t cmdM(char* out, size_t cap, char mode) {
  if (mode != 'a' && mode != 'c' && mode != 'p' && mode != 'o') mode = 'a';
  int n = snprintf(out, cap, "M %c", mode);
  return (n > 0 && (size_t)n < cap) ? (size_t)n : 0;
}

size_t cmdL(char* out, size_t cap, uint32_t x, uint32_t y, uint32_t holdMs, uint32_t blinkMs) {
  x &= cfg::kAllColumns;
  y &= cfg::kAllRows;
  char hx[9], hy[9];
  putHex(hx, sizeof hx, x);
  putHex(hy, sizeof hy, y);
  int n = blinkMs ? snprintf(out, cap, "L %s %s %lu %lu", hx, hy, (unsigned long)holdMs, (unsigned long)blinkMs)
                  : snprintf(out, cap, "L %s %s %lu", hx, hy, (unsigned long)holdMs);
  return (n > 0 && (size_t)n < cap) ? (size_t)n : 0;
}

size_t cmdC(char* out, size_t cap, const char* colour, bool blink) {
  int n = blink ? snprintf(out, cap, "C %s 1", colour) : snprintf(out, cap, "C %s", colour);
  return (n > 0 && (size_t)n < cap) ? (size_t)n : 0;
}

size_t cmdQ(char* out, size_t cap) {
  int n = snprintf(out, cap, "Q");
  return (n > 0 && (size_t)n < cap) ? (size_t)n : 0;
}

size_t cmdN(char* out, size_t cap, const uint8_t* data, size_t len) {
  static const char hx[] = "0123456789abcdef";
  if (len == 0 || len > kNetMax || cap < 3 + 2 * len) return 0;
  out[0] = 'N';
  out[1] = ' ';
  for (size_t i = 0; i < len; ++i) {
    out[2 + 2 * i] = hx[data[i] >> 4];
    out[3 + 2 * i] = hx[data[i] & 15];
  }
  out[2 + 2 * len] = 0;
  return 2 + 2 * len;
}

}  // namespace mp
