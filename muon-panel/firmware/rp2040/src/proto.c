#include "proto.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

uint8_t proto_checksum(const char *s, size_t n) {
    uint8_t c = 0;
    for (size_t i = 0; i < n; i++) c ^= (uint8_t)s[i];
    return c;
}

size_t proto_frame(char *out, size_t outsz, const char *body) {
    size_t n = strlen(body);
    if (n + 5 > outsz || n > PROTO_MAX_LINE - 4) return 0;
    memcpy(out, body, n);
    int k = snprintf(out + n, outsz - n, "*%02X\n", proto_checksum(body, n));
    return k == 4 ? n + 4 : 0;
}

static int hexval(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}

bool proto_parse(const char *line, bool require_cs, proto_msg_t *msg) {
    size_t n = strlen(line);
    while (n && (line[n - 1] == '\r' || line[n - 1] == '\n')) n--;
    if (n == 0 || n > PROTO_MAX_LINE) return false;
    const char *star = memchr(line, '*', n);
    size_t body = n;
    if (star) {
        body = (size_t)(star - line);
        if (n - body != 3) return false;
        int h = hexval(star[1]), l = hexval(star[2]);
        if (h < 0 || l < 0) return false;
        if (proto_checksum(line, body) != (uint8_t)(h * 16 + l)) return false;
    } else if (require_cs) {
        return false;
    }
    if (body == 0) return false;
    memcpy(msg->buf, line, body);
    msg->buf[body] = 0;
    msg->letter = msg->buf[0];
    msg->nfields = 0;
    char *p = msg->buf + 1;
    if (*p && *p != ' ') {            // a word, not a letter: keep it whole as field 0 of letter 0
        msg->letter = 0;               // (console words such as "espflash")
        p = msg->buf;
    }
    while (*p) {
        while (*p == ' ') *p++ = 0;
        if (!*p) break;
        if (msg->nfields == PROTO_MAX_FIELDS) return false;
        msg->field[msg->nfields++] = p;
        while (*p && *p != ' ') p++;
    }
    return true;
}

bool proto_u64(const proto_msg_t *m, int i, uint64_t *v) {
    if (i >= m->nfields) return false;
    char *end;
    unsigned long long x = strtoull(m->field[i], &end, 10);
    if (*end || end == m->field[i]) return false;
    *v = x;
    return true;
}

bool proto_hex32(const proto_msg_t *m, int i, uint32_t *v) {
    if (i >= m->nfields) return false;
    char *end;
    unsigned long x = strtoul(m->field[i], &end, 16);
    if (*end || end == m->field[i]) return false;
    *v = (uint32_t)x;
    return true;
}

bool proto_f(const proto_msg_t *m, int i, float *v) {
    if (i >= m->nfields) return false;
    char *end;
    float x = strtof(m->field[i], &end);
    if (*end || end == m->field[i]) return false;
    *v = x;
    return true;
}
