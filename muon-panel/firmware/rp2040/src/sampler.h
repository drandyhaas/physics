// Core 1: read the 74HC165 snapshots from the PIO and build hit events.
#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    uint64_t t_us;     // time of the event's first snapshot (RP2040 us counter)
    uint64_t band;     // channels that fired, band order (chanmap.h)
    uint16_t nsnap;    // snapshots it lasted
} hit_event_t;

typedef struct {
    uint32_t snapshots;   // total snapshots read
    uint32_t events;      // events queued
    uint32_t dropped;     // events lost to a full queue
    uint64_t stuck;       // band mask of channels masked as stuck right now
} sampler_stats_t;

void sampler_start(void);                    // starts the PIO and launches core 1
bool sampler_get(hit_event_t *ev);           // core 0: next event, false if none
bool sampler_get_stuck(uint64_t *newly);     // core 0: channels newly found stuck, false if none
void sampler_stats(sampler_stats_t *s);
