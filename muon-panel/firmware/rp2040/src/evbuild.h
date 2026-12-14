// Hit events from comparator snapshots, with the pad array's crosstalk taken out.
// Pure C (no SDK), so the host tests can check it.
//
// A big hit on one strip kicks every channel through the pad array's X-Y capacitance: a step of
// ~20 % of the hit's own height that dies away in ~4 us, under one ~5.9 us snapshot. A big enough
// hit fires a whole axis for that one snapshot, at the hit's start; a real hit (5-20 us) stays on
// for 1-4 snapshots. So a channel is reported only if it was on in two snapshots running, or in a
// snapshot where few channels of its axis were on (EV_FLOOD or fewer). An axis left with nothing
// that way reports every channel it had, as before: the event still says the axis fired.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define EV_MAX_SNAPS 8    // an event closes on its first idle snapshot, or after this many
#define EV_FLOOD     6    // more channels of one axis than this in one snapshot is crosstalk

typedef struct {
    uint64_t t_us;     // time of the event's first snapshot (RP2040 us counter)
    uint64_t band;     // channels that fired, band order (chanmap.h)
    uint64_t xtalk;    // channels on only in crosstalk floods, left out of band
    uint16_t nsnap;    // snapshots it lasted
} hit_event_t;

typedef struct {
    bool open;
    uint64_t t_us, seen, keep, prev;
    uint16_t nsnap;
} evbuild_t;

// Feed one snapshot: the band-order mask of channels on (stuck channels already masked out), read
// at t_us. Returns true, with the event in *ev, when this snapshot closes one.
bool evbuild_step(evbuild_t *b, uint64_t active, uint64_t t_us, hit_event_t *ev);
