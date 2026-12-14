// Core 1: read the 74LV165A snapshots from the PIO and build hit events.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#include "evbuild.h"     // hit_event_t

typedef struct {
    uint32_t snapshots;   // total snapshots read
    uint32_t events;      // events queued
    uint32_t dropped;     // events lost to a full queue
    uint32_t xtalk;       // events that had crosstalk channels taken out (evbuild.h)
    uint64_t stuck;       // band mask of channels masked as stuck right now
} sampler_stats_t;

void sampler_start(void);                    // starts the PIO and launches core 1
bool sampler_get(hit_event_t *ev);           // core 0: next event, false if none
bool sampler_get_stuck(uint64_t *newly);     // core 0: channels newly found stuck, false if none
void sampler_stats(sampler_stats_t *s);
