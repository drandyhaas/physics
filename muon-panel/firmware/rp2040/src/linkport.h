// The chain link's two RS-485 ports on the readout board (src/link.h has the protocol):
//   IN  (J1, U7): TX through PIO1, RX on UART1 with a timestamp per byte, DE on PIO1's side-set
//   OUT (J3, U8): TX and RX through PIO1, DE on PIO1's side-set
// Both SP3485 receivers are always on, so each port hears itself while it sends: those bytes are dropped.
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "link.h"

void linkport_init(void);

// The next complete line received on port p, without its '\n' (NUL-terminated), and the local us at
// its first start bit (IN only; OUT gives the time it was read). Overlong lines are dropped.
bool linkport_line(link_port_t p, char *line, size_t cap, uint64_t *t_start);

// Is port p still sending (DE on)?
bool linkport_busy(link_port_t p);

// Sends n bytes on port p. With at != 0, the first line must start at local time at: if that can't be
// done (the call came too late), the first line is left out. Returns false if the port was busy or
// the first line was left out.
bool linkport_send(link_port_t p, const char *buf, size_t n, uint64_t at);

// Bytes dropped: receive ring overflows and UART framing errors.
uint32_t linkport_dropped(link_port_t p);
