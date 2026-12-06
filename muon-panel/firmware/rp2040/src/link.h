// The panel-to-panel chain (design doc 2.12; firmware/PROTOCOL.md "The chain link"). Pure C.
//
// Panels plug their IN port (J1) into the OUT port (J3) of the panel before them. Each cable's D+/D- pair
// is one half-duplex RS-485 link, point to point, with an SP3485 at each end. The panel at a link's OUT
// end (upstream) runs it: every LINK_SLOT_US it sends its lines and then B, which hands the line to the
// panel downstream for up to LINK_UP_US; that one sends its lines and then E. A line is a PROTOCOL.md line
// (letter, fields, *checksum):
//
//   B <pos> <unit>          down: "a panel at chain position <pos>": your turn
//   U <pos> <unit> <below>  up, first in a turn: the sender's position, and the panels from it to the end
//   E                       up: end of turn
//   Y <chain_us>            down, first in a turn, every LINK_SYNC_SLOTS slots while a panel answers: the
//                           chain clock at the start bit of the Y
//   N <unit> <hex>          either way: a packet from panel <unit>'s ESP32, passed along the chain
//
// The head (no panel upstream) is position 0, and its microsecond counter is the chain clock. Each panel
// fits the chain clock against its own from the Ys, and stamps its own Ys from that fit, so the clock
// passes down the chain one hop at a time.
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "proto.h"

#define LINK_BAUD           1000000
#define LINK_US_PER_BYTE    10          // 8N1 at LINK_BAUD
#define LINK_SLOT_US        5000        // the upstream end starts a turn this often
#define LINK_PROBE_US       100000      // ... or this often while nothing answers on OUT
#define LINK_DOWN_US        2500        // its lines per slot, Y and B included
#define LINK_UP_US          2000        // the downstream end's turn, counted from the end of the B
#define LINK_GAP_US         20          // the downstream end waits this long after the B (the other driver turning off)
#define LINK_REACT_US       300         // ... and starts its turn within this of the B's end, or skips it
#define LINK_GUARD_US       200         // slack before the upstream end takes the line back
#define LINK_SYNC_SLOTS     20          // a Y every 100 ms
#define LINK_SYNC_LEAD_US   20          // a Y's start bit goes out this long after its turn is planned
#define LINK_LOST_US        1000000     // a port that hears nothing valid for this long has nothing on it
#define LINK_QUEUE          16          // lines waiting, per port
#define LINK_CLK_PAIRS      16          // Ys in the clock fit (1.6 s)
#define LINK_CLK_OUTLIER_US 50          // a Y this far off the fit is dropped; two in a row restart it
#define LINK_CLK_MAX_PPM    300.0

typedef enum { LINK_IN = 0, LINK_OUT = 1 } link_port_t;

// chain - local, fitted as a straight line in local time over the last LINK_CLK_PAIRS Ys.
typedef struct {
    uint64_t t[LINK_CLK_PAIRS];        // local us at a Y's start bit
    int64_t d[LINK_CLK_PAIRS];         // chain us - local us there
    int n, head;
    uint64_t t_ref;                    // the newest pair's t
    double d0, slope;                  // d(t) = d0 + slope * (t - t_ref)
    int outlier_run;
    uint32_t resets, outliers;
} link_clock_t;

typedef struct {
    char line[LINK_QUEUE][PROTO_MAX_LINE + 1];   // bodies, no checksum
    int head, n;
    uint32_t dropped;
} link_queue_t;

typedef struct {
    uint16_t unit;                     // this panel's id (from the RP2040's unique ID)
    // IN: the panel upstream, if any
    bool up;                           // a B heard within LINK_LOST_US
    uint64_t up_last_us;
    int pos;                           // chain position, 0 = head
    bool turn_owed;                    // a B ended at b_end_us and our turn is not taken yet
    uint64_t b_end_us;
    // OUT: the panel downstream, if any
    bool down;                         // a valid line from it within LINK_LOST_US
    uint64_t down_last_us;
    int below_down;                    // panels from it to the end of the chain
    uint64_t next_slot_us;
    uint32_t slots;
    bool granted;                      // it holds the line until E or grant_until_us
    uint64_t grant_until_us;
    // both
    link_queue_t q[2];
    link_clock_t clk;
    char deliver[PROTO_MAX_LINE + 1];  // link_rx's line for the ESP32
    uint32_t rx_ok, rx_bad, relayed, syncs, turns_missed;
} link_t;

void link_init(link_t *l, uint16_t unit);

// Timeouts: a port silent for LINK_LOST_US is empty. Call often.
void link_tick(link_t *l, uint64_t now);

// One line received on a port (without its '\n'). t_start is the local us at its first start bit (the IN
// port's receiver stamps it; for OUT, pass now). Returns an "N <unit> <hex>" body for this panel's ESP32,
// or NULL.
const char *link_rx(link_t *l, link_port_t p, const char *line, uint64_t t_start, uint64_t now);

// A packet from this panel's ESP32 (hex, at most LINK_MAX_HEX digits): queued both ways along the chain.
#define LINK_MAX_HEX (PROTO_MAX_LINE - 12)
bool link_local(link_t *l, const char *hex);

// OUT: is a turn due (its slot has come, and the downstream panel's turn is over)?
bool link_out_due(const link_t *l, uint64_t now);
// Writes this turn's framed lines into buf, B last, and returns their length. *sync_at is 0, or the local
// us at which the first line (a Y) must start: hold its first byte until then.
size_t link_out_turn(link_t *l, uint64_t now, char *buf, size_t cap, uint64_t *sync_at);

// IN: has a B handed us the line (LINK_GAP_US ago), and is there still time to use it?
bool link_in_due(link_t *l, uint64_t now);
// Writes our turn's framed lines into buf (U, then queued lines that fit, then E); returns their length.
size_t link_in_turn(link_t *l, uint64_t now, char *buf, size_t cap);

// The chain clock at local time t. The head's is its own; others' need a Y first (false until then).
bool link_chain_time(const link_t *l, uint64_t t, uint64_t *chain);

static inline bool link_in_chain(const link_t *l) { return l->up || l->down; }
static inline int link_below(const link_t *l) { return 1 + (l->down ? l->below_down : 0); }
static inline int link_panels(const link_t *l) { return l->pos + link_below(l); }

// The clock fit on its own (for the tests).
void link_clock_reset(link_clock_t *c);
bool link_clock_add(link_clock_t *c, uint64_t t, uint64_t chain);
int64_t link_clock_offset(const link_clock_t *c, uint64_t t);   // chain - local at t
