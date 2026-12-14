#include "ledpat.h"

#include <string.h>

void ledpat_clear(ledpat_t *t) { memset(t, 0, sizeof *t); }

void ledpat_add(ledpat_t *t, uint32_t x, uint32_t y, uint32_t hold, uint32_t blink, uint32_t now) {
    int slot = -1;
    uint32_t oldest = 0;
    for (int k = 0; k < LEDPAT_N; k++) {
        if (!t->p[k].used) { slot = k; break; }
        uint32_t age = now - t->p[k].start_ms;
        if (slot < 0 || age > oldest) { slot = k; oldest = age; }
    }
    t->p[slot] = (ledpat_one_t){true, x, y, now, hold ? now + hold : 0, blink};
    if (hold && t->p[slot].until_ms == 0) t->p[slot].until_ms = 1;   // avoid the "no expiry" value
}

void ledpat_lines(ledpat_t *t, bool mux, uint32_t now, uint32_t *x, uint32_t *y) {
    bool lit[LEDPAT_N];
    uint32_t xs = 0, ys = 0;
    for (int k = 0; k < LEDPAT_N; k++) {
        ledpat_one_t *p = &t->p[k];
        if (p->used && p->until_ms && (int32_t)(now - p->until_ms) >= 0) p->used = false;
        lit[k] = p->used && !(p->blink_ms && ((now - p->start_ms) / p->blink_ms) % 2);
        if (lit[k]) {
            xs |= p->x;
            ys |= p->y;
        }
        if (mux && !(p->x && p->y)) lit[k] = false;   // lights nothing: no turn
    }
    if (mux) {
        // The pattern whose turn it is keeps the grid for its slot (unless it has gone dark), then the
        // next lit one takes it.
        if (!lit[t->slot] || now - t->slot_ms >= LEDPAT_SLOT_MS) {
            for (int j = 1; j <= LEDPAT_N; j++) {
                int k = (t->slot + j) % LEDPAT_N;
                if (lit[k]) { t->slot = k; break; }
            }
            t->slot_ms = now;
        }
        xs = lit[t->slot] ? t->p[t->slot].x : 0;
        ys = lit[t->slot] ? t->p[t->slot].y : 0;
    }
    *x = xs;
    *y = ys;
}
