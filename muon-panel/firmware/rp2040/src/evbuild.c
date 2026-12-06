#include "evbuild.h"

#include "chanmap.h"

// Band order: even index 2k is X strip k, odd index 2k+1 is a Y strip.
#define AXIS_X (0x5555555555555555ull & BAND_MASK)
#define AXIS_Y (0xAAAAAAAAAAAAAAAAull & BAND_MASK)

static int popcount64(uint64_t v) {
    int n = 0;
    for (; v; v &= v - 1) n++;
    return n;
}

// The channels of `active` on axis `axis`, if few enough of them are on to be real hits.
static uint64_t clean_on(uint64_t active, uint64_t axis) {
    uint64_t a = active & axis;
    return popcount64(a) <= EV_FLOOD ? a : 0;
}

bool evbuild_step(evbuild_t *b, uint64_t active, uint64_t t_us, hit_event_t *ev) {
    if (active) {
        if (!b->open) {
            b->open = true;
            b->t_us = t_us;
            b->seen = b->keep = b->prev = 0;
            b->nsnap = 0;
        }
        b->keep |= clean_on(active, AXIS_X) | clean_on(active, AXIS_Y) | (active & b->prev);
        b->seen |= active;
        b->prev = active;
        b->nsnap++;
    }
    if (!b->open || (active && b->nsnap < EV_MAX_SNAPS)) return false;
    b->open = false;
    uint64_t band = 0;
    const uint64_t axes[2] = {AXIS_X, AXIS_Y};
    for (int i = 0; i < 2; i++) {
        uint64_t k = b->keep & axes[i];
        band |= k ? k : (b->seen & axes[i]);
    }
    ev->t_us = b->t_us;
    ev->band = band;
    ev->xtalk = b->seen & ~band;
    ev->nsnap = b->nsnap;
    return true;
}
