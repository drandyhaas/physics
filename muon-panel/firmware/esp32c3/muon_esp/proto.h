// The RP2040 <-> ESP32 line protocol (firmware/PROTOCOL.md): framing,
// checksums, parsing the RP2040's lines and formatting our commands.
//
// Plain C++, no Arduino includes, so the host tests can build it.
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace mp {

constexpr size_t kMaxLine = 200;  // longer lines are dropped

// XOR of n bytes.
uint8_t xorChecksum(const char* s, size_t n);

// Writes "<body>*XX\n" and a NUL into out. Returns the length without the
// NUL, or 0 if it does not fit or the line would exceed kMaxLine.
size_t frameLine(const char* body, char* out, size_t cap);

// Decimal 64-bit formatting without printf's %llu (not in every libc build).
size_t fmtU64(char* out, size_t cap, uint64_t v);
size_t fmtI64(char* out, size_t cap, int64_t v);

enum class MsgKind : uint8_t { None, Info, Hit, Sync, Telemetry, Pressure, Fault, Ack, Chain, Net };
enum class HvState : uint8_t { Off, Ramp, On, Fault };
const char* hvStateName(HvState s);

struct InfoMsg {
  char ver[24];
  char reset[8];
  char uid[24];
  uint8_t columns, rows;  // the RP2040's grid (0 if it doesn't say)
};
struct HitMsg {
  uint64_t t;  // RP2040 us counter at the first snapshot
  uint32_t x;  // cfg::kColumns bits
  uint32_t y;  // cfg::kRows bits
  uint32_t n;  // snapshots (~6 us each)
  bool chained = false;  // ct is valid: the panel is in a wired chain and has its clock
  uint64_t ct = 0;       // the chain clock (the head panel's RP2040 us counter) at t
};
struct SyncMsg {
  uint64_t t;
};
struct TelemetryMsg {
  uint64_t t;
  HvState state;
  int32_t set, ramp, hv;  // V
  int32_t i_na;           // ladder current, nA
  int32_t duty;           // ppm
  int32_t vth;            // mV
  int32_t v12;            // mV: the HV board's 12 V rail (the readout's boost)
  bool pg;                // the 12 V rail is up (>= 10.5 V)
  char fault[4];          // "" when the field is '-'
  int32_t sparks;         // in the last 60 s
  bool inOk;              // the input's voltage and current came (the RP2040's INA226 answered)
  int32_t vin, iin;       // the input on J1: mV and mA, averaged over ~1 s
  int32_t v5;             // mV: the 5.2 V rail, its lowest in the last 0.5 s; -1 if the RP2040 doesn't send it
};
struct PressureMsg {
  uint64_t t;
  bool gapOk;
  int32_t gapPa, gapC100;
  bool roomOk;
  int32_t roomPa, roomC100;
  bool rhOk;
  int32_t roomRh100;
};
// W: where the panel is in the wired chain (PROTOCOL.md "The chain").
struct ChainMsg {
  int pos;      // 0 = the head (no panel on its IN port)
  int panels;   // in the whole chain, this one included
  bool in;      // a panel on IN (J1)
  bool out;     // a panel on OUT (J3)
  bool clk;     // ct in H lines is valid
};
// N <unit> <hex>: a packet another panel's ESP32 put on the chain.
constexpr size_t kNetMax = 94;  // bytes: the RP2040 carries up to 188 hex digits
struct NetMsg {
  uint16_t unit;  // the sending panel's RP2040 (the chain's id, not its MAC)
  uint8_t len;
  uint8_t data[kNetMax];
};
struct FaultMsg {
  char code[4];
  char text[80];
};
struct AckMsg {
  char letter;
  bool ok;
  char text[80];
};

struct Message {
  MsgKind kind = MsgKind::None;
  InfoMsg info;
  HitMsg hit;
  SyncMsg sync;
  TelemetryMsg tel;
  PressureMsg pres;
  FaultMsg fault;
  AckMsg ack;
  ChainMsg chain;
  NetMsg net;
};

enum class ParseResult : uint8_t { Ok, Empty, TooLong, NoChecksum, BadChecksum, UnknownLetter, BadFields };
const char* parseResultName(ParseResult r);

// Parses one line (without its '\n'; a trailing '\r' is ignored).
// Only Ok fills `out`.
ParseResult parseLine(const char* line, size_t len, Message& out);

// Collects bytes into lines. Lines longer than kMaxLine are swallowed whole.
class LineAssembler {
 public:
  // Returns true when line()/length() hold a complete line (no '\n').
  bool push(char c);
  const char* line() const { return buf_; }
  size_t length() const { return len_; }
  uint32_t overflows() const { return overflows_; }

 private:
  char buf_[kMaxLine + 2] = {};
  size_t len_ = 0;
  bool ready_ = false;
  bool overflow_ = false;
  uint32_t overflows_ = 0;
};

// Command bodies (no checksum: frameLine adds it). Values are clamped to
// the protocol's ranges. Each returns the body length (0 on overflow).
size_t cmdV(char* out, size_t cap, int volts);
size_t cmdG(char* out, size_t cap, float cal);  // this unit's V_MON calibration, 0.90-1.10
size_t cmdD(char* out, size_t cap, int mv);
size_t cmdM(char* out, size_t cap, char mode);  // 'a', 'c', 'p', 'o'
size_t cmdL(char* out, size_t cap, uint32_t x, uint32_t y, uint32_t holdMs, uint32_t blinkMs);
size_t cmdC(char* out, size_t cap, const char* colour, bool blink);
size_t cmdQ(char* out, size_t cap);
// "N <hex>": a packet for the other panels of the chain (up to kNetMax bytes). The RP2040 sends no A.
size_t cmdN(char* out, size_t cap, const uint8_t* data, size_t len);

}  // namespace mp
