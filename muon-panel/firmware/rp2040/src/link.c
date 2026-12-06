#include "link.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

// ----------------------------------------------------------------------------- clock fit
void link_clock_reset(link_clock_t *c) {
    uint32_t resets = c->resets, outliers = c->outliers;
    memset(c, 0, sizeof *c);
    c->resets = resets;
    c->outliers = outliers;
}

int64_t link_clock_offset(const link_clock_t *c, uint64_t t) {
    double dt = (double)(int64_t)(t - c->t_ref);
    return (int64_t)llround(c->d0 + c->slope * dt);
}

static void refit(link_clock_t *c) {
    // least squares of d against t, relative to the newest pair
    double st = 0, sd = 0, stt = 0, std = 0;
    for (int k = 0; k < c->n; k++) {
        int i = (c->head + LINK_CLK_PAIRS - 1 - k) % LINK_CLK_PAIRS;
        double t = (double)(int64_t)(c->t[i] - c->t_ref), d = (double)c->d[i];
        st += t;
        sd += d;
        stt += t * t;
        std += t * d;
    }
    double n = c->n, var = stt - st * st / n;
    c->slope = 0;
    if (c->n >= 2 && var > 0) {
        c->slope = (std - st * sd / n) / var;
        double lim = LINK_CLK_MAX_PPM * 1e-6;
        if (c->slope > lim) c->slope = lim;
        if (c->slope < -lim) c->slope = -lim;
    }
    c->d0 = sd / n - c->slope * st / n;        // the line through the means, at t_ref
}

bool link_clock_add(link_clock_t *c, uint64_t t, uint64_t chain) {
    int64_t d = (int64_t)(chain - t);
    if (c->n) {
        int64_t err = d - link_clock_offset(c, t);
        if (err > LINK_CLK_OUTLIER_US || err < -LINK_CLK_OUTLIER_US) {
            c->outliers++;
            if (++c->outlier_run < 2) return false;
            link_clock_reset(c);               // a clock jumped (a new head, a reboot): start again from here
            c->resets++;
        }
    }
    c->outlier_run = 0;
    c->t[c->head] = t;
    c->d[c->head] = d;
    c->head = (c->head + 1) % LINK_CLK_PAIRS;
    if (c->n < LINK_CLK_PAIRS) c->n++;
    c->t_ref = t;
    refit(c);
    return true;
}

// ----------------------------------------------------------------------------- queues
static void q_clear(link_queue_t *q) {
    q->head = q->n = 0;
}

static void q_push(link_queue_t *q, const char *body) {
    if (q->n == LINK_QUEUE) {                  // full: the oldest goes
        q->n--;
        q->dropped++;
    }
    int i = (q->head + q->n) % LINK_QUEUE;
    size_t n = strnlen(body, PROTO_MAX_LINE);
    memcpy(q->line[i], body, n);
    q->line[i][n] = 0;
    q->n++;
}

static const char *q_front(const link_queue_t *q) { return q->n ? q->line[q->head] : NULL; }

static void q_pop(link_queue_t *q) {
    if (!q->n) return;
    q->head = (q->head + 1) % LINK_QUEUE;
    q->n--;
}

// framed length of a body: "<body>*hh\n"
static size_t framed_len(const char *body) { return strlen(body) + 4; }

static size_t put(char *buf, size_t cap, size_t at, const char *body) {
    if (at >= cap) return 0;
    return proto_frame(buf + at, cap - at, body);
}

// ----------------------------------------------------------------------------- the link
void link_init(link_t *l, uint16_t unit) {
    memset(l, 0, sizeof *l);
    l->unit = unit;
}

void link_tick(link_t *l, uint64_t now) {
    if (l->up && (int64_t)(now - l->up_last_us) > LINK_LOST_US) {
        l->up = false;                         // we are the head again
        l->pos = 0;
        l->turn_owed = false;
        q_clear(&l->q[LINK_IN]);
        link_clock_reset(&l->clk);
    }
    if (l->down && (int64_t)(now - l->down_last_us) > LINK_LOST_US) {
        l->down = false;
        l->below_down = 0;
        l->granted = false;
        q_clear(&l->q[LINK_OUT]);
    }
}

static bool is_hex(const char *s) {
    if (!*s) return false;
    for (; *s; s++)
        if (!((*s >= '0' && *s <= '9') || (*s >= 'a' && *s <= 'f') || (*s >= 'A' && *s <= 'F'))) return false;
    return true;
}

const char *link_rx(link_t *l, link_port_t p, const char *line, uint64_t t_start, uint64_t now) {
    proto_msg_t m;
    if (!proto_parse(line, true, &m)) {
        l->rx_bad++;
        return NULL;
    }
    l->rx_ok++;
    uint64_t pos, below, chain;
    uint32_t unit;
    if (p == LINK_IN) {
        switch (m.letter) {
        case 'B':
            if (!proto_u64(&m, 0, &pos) || !proto_hex32(&m, 1, &unit) || pos > 250) return NULL;
            if (unit == l->unit) return NULL;  // our own (an OUT plugged into our own IN)
            l->up = true;
            l->up_last_us = now;
            l->pos = (int)pos + 1;
            l->turn_owed = true;
            l->b_end_us = t_start + (strlen(line) + 1) * LINK_US_PER_BYTE;
            return NULL;
        case 'Y':
            if (!l->up || !proto_u64(&m, 0, &chain)) return NULL;
            l->up_last_us = now;
            if (link_clock_add(&l->clk, t_start, chain)) l->syncs++;
            return NULL;
        case 'N':
            break;
        default:                               // U and E belong upstream: our own echo, or noise
            return NULL;
        }
    } else {
        switch (m.letter) {
        case 'U':
            if (!proto_u64(&m, 0, &pos) || !proto_hex32(&m, 1, &unit) || !proto_u64(&m, 2, &below) ||
                below > 250 || unit == l->unit) return NULL;
            l->down = true;
            l->down_last_us = now;
            l->below_down = (int)below;
            return NULL;
        case 'E':
            l->down = true;
            l->down_last_us = now;
            l->granted = false;                // the line is ours again
            return NULL;
        case 'N':
            break;
        default:                               // B and Y belong downstream
            return NULL;
        }
    }
    // N <unit> <hex>: deliver it here, and pass it on the other way
    if (m.nfields != 2 || !proto_hex32(&m, 0, &unit) || !is_hex(m.field[1]) ||
        strlen(m.field[1]) > LINK_MAX_HEX || unit == l->unit) return NULL;
    if (p == LINK_IN) {
        l->up_last_us = now;
    } else {
        l->down = true;
        l->down_last_us = now;
    }
    snprintf(l->deliver, sizeof l->deliver, "N %04lx %s", (unsigned long)(unit & 0xFFFF), m.field[1]);
    link_port_t other = p == LINK_IN ? LINK_OUT : LINK_IN;
    if (other == LINK_OUT ? l->down : l->up) {
        q_push(&l->q[other], l->deliver);
        l->relayed++;
    }
    return l->deliver;
}

bool link_local(link_t *l, const char *hex) {
    if (!is_hex(hex) || strlen(hex) > LINK_MAX_HEX) return false;
    char body[PROTO_MAX_LINE + 1];
    snprintf(body, sizeof body, "N %04x %s", l->unit, hex);
    if (l->down) q_push(&l->q[LINK_OUT], body);
    if (l->up) q_push(&l->q[LINK_IN], body);
    return true;
}

bool link_chain_time(const link_t *l, uint64_t t, uint64_t *chain) {
    if (!l->up) {
        *chain = t;
        return true;
    }
    if (!l->clk.n) return false;
    *chain = t + (uint64_t)link_clock_offset(&l->clk, t);
    return true;
}

bool link_out_due(const link_t *l, uint64_t now) {
    if ((int64_t)(now - l->next_slot_us) < 0) return false;
    return !l->granted || (int64_t)(now - l->grant_until_us) >= 0;
}

size_t link_out_turn(link_t *l, uint64_t now, char *buf, size_t cap, uint64_t *sync_at) {
    char body[PROTO_MAX_LINE + 1];
    size_t n = 0;
    uint64_t start = now;
    *sync_at = 0;
    uint64_t chain;
    if (l->down && l->slots % LINK_SYNC_SLOTS == 0) {
        uint64_t at = now + LINK_SYNC_LEAD_US;
        if (link_chain_time(l, at, &chain)) {
            snprintf(body, sizeof body, "Y %llu", (unsigned long long)chain);
            size_t k = put(buf, cap, n, body);
            if (k) {
                n += k;
                *sync_at = at;
                start = at;
            }
        }
    }
    char b[24];
    snprintf(b, sizeof b, "B %d %04x", l->pos, l->unit);
    size_t blen = framed_len(b);
    const char *next;
    while ((next = q_front(&l->q[LINK_OUT])) != NULL) {
        size_t k = framed_len(next);
        if ((start - now) + (n + k + blen) * LINK_US_PER_BYTE > LINK_DOWN_US) break;
        size_t w = put(buf, cap, n, next);
        if (!w) break;
        n += w;
        q_pop(&l->q[LINK_OUT]);
    }
    size_t w = put(buf, cap, n, b);
    n += w;
    l->slots++;
    uint32_t period = l->down ? LINK_SLOT_US : LINK_PROBE_US;
    l->next_slot_us += period;
    if ((int64_t)(l->next_slot_us - now) <= 0) l->next_slot_us = now + period;
    l->granted = true;
    l->grant_until_us = start + n * LINK_US_PER_BYTE + LINK_UP_US + LINK_GUARD_US;
    return n;
}

bool link_in_due(link_t *l, uint64_t now) {
    if (!l->turn_owed) return false;
    int64_t since = (int64_t)(now - l->b_end_us);
    if (since < LINK_GAP_US) return false;
    if (!l->up || since > LINK_REACT_US) {
        l->turn_owed = false;                  // too late: an answer now could run into the next turn
        l->turns_missed++;
        return false;
    }
    return true;
}

size_t link_in_turn(link_t *l, uint64_t now, char *buf, size_t cap) {
    l->turn_owed = false;
    uint64_t end = l->b_end_us + LINK_UP_US;
    char body[PROTO_MAX_LINE + 1];
    size_t n = 0;
    snprintf(body, sizeof body, "U %d %04x %d", l->pos, l->unit, link_below(l));
    n += put(buf, cap, n, body);
    const char *e = "E";
    size_t elen = framed_len(e);
    const char *next;
    while ((next = q_front(&l->q[LINK_IN])) != NULL) {
        size_t k = framed_len(next);
        if (now + (n + k + elen) * LINK_US_PER_BYTE > end) break;
        size_t w = put(buf, cap, n, next);
        if (!w) break;
        n += w;
        q_pop(&l->q[LINK_IN]);
    }
    n += put(buf, cap, n, e);
    return n;
}
