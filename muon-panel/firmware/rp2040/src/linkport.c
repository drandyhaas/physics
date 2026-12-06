#include "linkport.h"

#include <string.h>

#include "board.h"
#include "hardware/dma.h"
#include "hardware/irq.h"
#include "hardware/pio.h"
#include "hardware/structs/timer.h"
#include "hardware/sync.h"
#include "hardware/uart.h"
#include "link.pio.h"
#include "pico/stdlib.h"

// UART1's receive interrupt fires as the stop bit is sampled, 9.5 bit times after the start bit's edge;
// reading the timer takes a little more.
#define IN_RX_DELAY_US 10

#define RXN 2048                       // per port; a power of two

static PIO const pio = pio1;
static uint tx_offset;
static uint sm_tx[2], sm_out_rx;
static int dma_tx[2];
static uint8_t txbuf[2][1024];
static volatile bool mute[2];          // sending: drop what the receiver hears

static volatile uint8_t rx_c[2][RXN];
static volatile uint32_t rx_t[RXN];    // IN only: the low 32 bits of the time each byte arrived
static volatile uint32_t rx_head[2], rx_tail[2];
static volatile uint32_t dropped[2];

typedef struct {
    char buf[PROTO_MAX_LINE + 8];
    size_t len;
    bool drop;
    uint32_t t0;
} assembler_t;
static assembler_t as[2];

// time_us_64 without a call into flash (the IN interrupt runs from RAM)
static inline uint64_t __attribute__((always_inline)) now_us(void) {
    uint32_t hi = timer_hw->timerawh, lo;
    for (;;) {
        lo = timer_hw->timerawl;
        uint32_t hi2 = timer_hw->timerawh;
        if (hi2 == hi) break;
        hi = hi2;
    }
    return ((uint64_t)hi << 32) | lo;
}

static inline void __attribute__((always_inline)) rx_push(int p, uint8_t c, uint32_t t) {
    uint32_t h = rx_head[p], n = (h + 1) & (RXN - 1);
    if (n == rx_tail[p]) {
        dropped[p]++;
        return;
    }
    rx_c[p][h] = c;
    if (p == LINK_IN) rx_t[h] = t;
    rx_head[p] = n;
}

// IN: one byte at a time (UART1's FIFO is off), at the highest priority, so each byte's time is good to
// about a microsecond. Bytes with a framing, parity or break error are dropped.
static void __not_in_flash_func(on_in_rx)(void) {
    uint32_t t = (uint32_t)now_us();
    uart_hw_t *u = uart_get_hw(uart1);
    while (!(u->fr & UART_UARTFR_RXFE_BITS)) {
        uint32_t dr = u->dr;
        if (mute[LINK_IN]) continue;
        if (dr & (UART_UARTDR_FE_BITS | UART_UARTDR_PE_BITS | UART_UARTDR_BE_BITS | UART_UARTDR_OE_BITS)) {
            dropped[LINK_IN]++;
            continue;
        }
        rx_push(LINK_IN, (uint8_t)dr, t);
    }
}

// OUT: drains the PIO receiver's 8-word FIFO.
static void __not_in_flash_func(on_out_rx)(void) {
    while (!pio_sm_is_rx_fifo_empty(pio, sm_out_rx)) {
        uint8_t c = (uint8_t)(pio->rxf[sm_out_rx] >> 24);
        if (!mute[LINK_OUT]) rx_push(LINK_OUT, c, 0);
    }
}

void linkport_init(void) {
    // the transmitters: DE low from here on
    tx_offset = pio_add_program(pio, &link_tx_program);
    uint rx_offset = pio_add_program(pio, &link_rx_program);
    sm_tx[LINK_IN] = (uint)pio_claim_unused_sm(pio, true);
    sm_tx[LINK_OUT] = (uint)pio_claim_unused_sm(pio, true);
    sm_out_rx = (uint)pio_claim_unused_sm(pio, true);
    link_tx_init(pio, sm_tx[LINK_IN], tx_offset, PIN_LINK_IN_TX, PIN_LINK_IN_DE, LINK_BAUD);
    link_tx_init(pio, sm_tx[LINK_OUT], tx_offset, PIN_LINK_OUT_TX, PIN_LINK_OUT_DE, LINK_BAUD);

    for (int p = 0; p < 2; p++) {
        dma_tx[p] = dma_claim_unused_channel(true);
        dma_channel_config c = dma_channel_get_default_config((uint)dma_tx[p]);
        channel_config_set_transfer_data_size(&c, DMA_SIZE_8);
        channel_config_set_read_increment(&c, true);
        channel_config_set_write_increment(&c, false);
        channel_config_set_dreq(&c, pio_get_dreq(pio, sm_tx[p], true));
        dma_channel_configure((uint)dma_tx[p], &c, &pio->txf[sm_tx[p]], txbuf[p], 0, false);
    }

    // IN receiver: UART1, FIFO off, an interrupt per byte at the top priority
    uart_init(uart1, LINK_BAUD);
    uart_set_fifo_enabled(uart1, false);
    gpio_set_function(PIN_LINK_IN_RX, GPIO_FUNC_UART);
    gpio_pull_up(PIN_LINK_IN_RX);
    irq_set_exclusive_handler(UART1_IRQ, on_in_rx);
    irq_set_priority(UART1_IRQ, 0);
    irq_set_enabled(UART1_IRQ, true);
    uart_set_irq_enables(uart1, true, false);

    // OUT receiver: PIO, drained by PIO1_IRQ_0 above the default priority
    link_rx_init(pio, sm_out_rx, rx_offset, PIN_LINK_OUT_RX, LINK_BAUD);
    pio_set_irq0_source_enabled(pio, (enum pio_interrupt_source)(pis_sm0_rx_fifo_not_empty + sm_out_rx), true);
    irq_set_exclusive_handler(PIO1_IRQ_0, on_out_rx);
    irq_set_priority(PIO1_IRQ_0, 0x40);
    irq_set_enabled(PIO1_IRQ_0, true);
}

bool linkport_busy(link_port_t p) {
    if (!mute[p]) return false;
    // done once the DMA has handed over every byte and the state machine is back at its first
    // instruction (the pull that holds DE low) with nothing left in its FIFO
    if (dma_channel_is_busy((uint)dma_tx[p]) || !pio_sm_is_tx_fifo_empty(pio, sm_tx[p]) ||
        pio_sm_get_pc(pio, sm_tx[p]) != tx_offset)
        return true;
    // The receiver has had the last echoed byte by now: its interrupt outranks this code.
    mute[p] = false;
    return false;
}

bool linkport_send(link_port_t p, const char *buf, size_t n, uint64_t at) {
    if (linkport_busy(p) || n == 0) return false;
    if (n > sizeof txbuf[p]) n = sizeof txbuf[p];
    memcpy(txbuf[p], buf, n);
    const uint8_t *from = txbuf[p];
    bool ok = true;
    mute[p] = true;
    if (at) {
        // The state machine sends one bit (1 us) of idle before the start bit. Wait with interrupts on
        // until just before, then only the last stretch with them off (the IN receiver needs its byte
        // read within 10 us).
        while ((int64_t)(at - 3 - now_us()) > 0) tight_loop_contents();
        uint32_t irq = save_and_disable_interrupts();
        if ((int64_t)(now_us() - (at - 1)) > 0) {
            ok = false;                        // an interrupt made us late: leave the timed line out
            const uint8_t *nl = memchr(from, '\n', n);
            if (nl) {
                n -= (size_t)(nl + 1 - from);
                from = nl + 1;
            }
        } else {
            while ((int64_t)(at - 1 - now_us()) > 0) tight_loop_contents();
        }
        if (n) dma_channel_transfer_from_buffer_now((uint)dma_tx[p], from, n);
        restore_interrupts(irq);
    } else {
        dma_channel_transfer_from_buffer_now((uint)dma_tx[p], from, n);
    }
    if (!n) mute[p] = false;
    return ok;
}

bool linkport_line(link_port_t p, char *line, size_t cap, uint64_t *t_start) {
    assembler_t *a = &as[p];
    while (rx_tail[p] != rx_head[p]) {
        uint32_t i = rx_tail[p];
        char c = (char)rx_c[p][i];
        uint32_t t = p == LINK_IN ? rx_t[i] : 0;
        rx_tail[p] = (i + 1) & (RXN - 1);
        if (c == '\n') {
            bool ok = a->len && !a->drop && a->len < cap;
            if (ok) {
                memcpy(line, a->buf, a->len);
                line[a->len] = 0;
                uint64_t now = now_us();
                if (p == LINK_IN) *t_start = now - (uint32_t)((uint32_t)now - a->t0) - IN_RX_DELAY_US;
                else *t_start = now;
            }
            a->len = 0;
            a->drop = false;
            if (ok) return true;
        } else if (a->len < PROTO_MAX_LINE + 4) {
            if (a->len == 0) a->t0 = t;
            a->buf[a->len++] = c;
        } else {
            a->drop = true;
        }
    }
    return false;
}

uint32_t linkport_dropped(link_port_t p) { return dropped[p]; }
