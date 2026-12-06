#include "sampler.h"

#include "board.h"
#include "chanmap.h"
#include "hardware/pio.h"
#include "pico/multicore.h"
#include "pico/stdlib.h"
#include "pico/util/queue.h"
#include "sr165.pio.h"

// A hit lasts 1-4 snapshots (the pad pulse is 5-20 us); an event closes on the first idle
// snapshot, or after EVENT_MAX_SNAPS so that a noisy channel can't hold one open.
#define EVENT_MAX_SNAPS   8
// A channel low in every snapshot for ~10 ms is stuck: mask it for 1 s and report it.
#define STUCK_SNAPS       1700
#define STUCK_MASK_US     1000000

static queue_t evq, stuckq;
static volatile uint32_t n_snap, n_ev, n_drop;
static volatile uint64_t stuck_now;
static PIO pio = pio0;
static uint sm;

static void core1_main(void) {
    bool open = false;
    hit_event_t ev = {0};
    uint64_t still = 0, stuck = 0, stuck_until = 0;
    uint32_t run = 0;
    for (;;) {
        uint32_t w0 = pio_sm_get_blocking(pio, sm);
        uint32_t w1 = pio_sm_get_blocking(pio, sm);
        uint64_t now = time_us_64();
        n_snap++;
        uint64_t raw = snap_active(snap_join(w0, w1));
        // stuck detection on the raw bits
        if (raw) {
            uint64_t s = still ? (still & raw) : raw;
            run = (s == still) ? run + 1 : 1;
            still = s;
        } else {
            still = 0;
            run = 0;
        }
        if (run >= STUCK_SNAPS) {
            uint64_t newly = still & ~stuck;
            stuck |= still;
            stuck_until = now + STUCK_MASK_US;
            stuck_now = stuck;
            if (newly) queue_try_add(&stuckq, &newly);
            still = 0;
            run = 0;
        }
        if (stuck && now > stuck_until) {
            stuck = 0;
            stuck_now = 0;
        }
        uint64_t active = raw & ~stuck;
        if (active) {
            if (!open) {
                open = true;
                ev.t_us = now;
                ev.band = 0;
                ev.nsnap = 0;
            }
            ev.band |= active;
            ev.nsnap++;
        }
        if (open && (!active || ev.nsnap >= EVENT_MAX_SNAPS)) {
            if (queue_try_add(&evq, &ev)) n_ev++;
            else n_drop++;
            open = false;
        }
    }
}

void sampler_start(void) {
    queue_init(&evq, sizeof(hit_event_t), 256);
    queue_init(&stuckq, sizeof(uint64_t), 8);
    sm = pio_claim_unused_sm(pio, true);
    uint offset = pio_add_program(pio, &sr165_program);
    sr165_program_init(pio, sm, offset, PIN_SR_LOAD, PIN_SR_CLK, PIN_SR_DATA);
    multicore_launch_core1(core1_main);
}

bool sampler_get(hit_event_t *ev) { return queue_try_remove(&evq, ev); }

bool sampler_get_stuck(uint64_t *newly) { return queue_try_remove(&stuckq, newly); }

void sampler_stats(sampler_stats_t *s) {
    s->snapshots = n_snap;
    s->events = n_ev;
    s->dropped = n_drop;
    s->stuck = stuck_now;
}
