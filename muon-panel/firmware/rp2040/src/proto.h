// Line framing for the RP2040 <-> ESP32-C3 link (firmware/PROTOCOL.md). Pure C.
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define PROTO_MAX_LINE   200
#define PROTO_MAX_FIELDS 16

typedef struct {
    char letter;                       // first character of the line
    int nfields;                       // fields after the letter
    char *field[PROTO_MAX_FIELDS];
    char buf[PROTO_MAX_LINE + 1];
} proto_msg_t;

uint8_t proto_checksum(const char *s, size_t n);

// Formats "<body>*<cs>\n" into out (size outsz). Returns the length, or 0 if it didn't fit.
size_t proto_frame(char *out, size_t outsz, const char *body);

// Parses one received line (without its '\n'; a trailing '\r' is ignored). With require_cs,
// a line without a valid "*hh" checksum is rejected; otherwise a checksum is checked only if
// present (the USB console). Returns false for empty, overlong, or bad lines.
bool proto_parse(const char *line, bool require_cs, proto_msg_t *msg);

// Field helpers: false if the field is missing or malformed.
bool proto_u64(const proto_msg_t *m, int i, uint64_t *v);
bool proto_hex32(const proto_msg_t *m, int i, uint32_t *v);
bool proto_f(const proto_msg_t *m, int i, float *v);
