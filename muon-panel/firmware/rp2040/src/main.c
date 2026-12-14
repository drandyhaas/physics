// Muon Panel readout board, RP2040 firmware (design doc 4.7; firmware/PROTOCOL.md).
//
// Core 1 clocks the 74LV165A chain through the PIO and builds hit events (sampler.c).
// A 1 kHz timer interrupt runs the HV loop (hvctl.c) from the ADC.
// Core 0's main loop does everything else: the UART link to the ESP32-C3, the chain link to the
// panels before and after this one (link.c, linkport.c), the USB console, the LED grid, the sensors,
// telemetry and the watchdog. Nothing in it may block for long: the chain link answers within 300 us.
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#include "board.h"
#include "chanmap.h"
#include "hardware/adc.h"
#include "hardware/gpio.h"
#include "hardware/pwm.h"
#include "hardware/sync.h"
#include "hardware/uart.h"
#include "hardware/structs/vreg_and_chip_reset.h"
#include "hardware/watchdog.h"
#include "hvctl.h"
#include "leds.h"
#include "link.h"
#include "linkport.h"
#include "pico/stdio_usb.h"
#include "pico/stdlib.h"
#include "pico/unique_id.h"
#include "proto.h"
#include "sampler.h"
#include "sensors.h"
#include "tusb.h"

#define FW_VERSION "rp-0.1"

// ----------------------------------------------------------------------------- shared state
static hvctl_t hv;                     // touched by the timer IRQ; core 0 uses it with IRQs off
static volatile hv_meas_t hv_meas;     // last measurement (for telemetry)
static volatile float v5_avg;          // the 5.2 V rail averaged over ~4 ms (V)
static volatile float v5_low = 1e9f;   // and the lowest that average reached since the last T line
static volatile bool gap_ok;           // from the 1 Hz sensor read
static volatile float hv_cal = 1.0f;   // this unit's V_MON calibration (command G, board.h)
static volatile uint32_t hv_ticks;
static volatile bool sync_flag;
static volatile uint64_t sync_t;
static sensors_t sens;
static uint32_t vth_mv = VTH_DEFAULT_MV;
static stat_colour_t stat_want = STAT_BLUE;
static bool stat_want_blink = true;
static uint32_t link_last_ms;          // last valid line from the ESP32 (0 = never)
static bool monitor;                   // console "mon": copy the link's outgoing lines to USB
static bool from_console;              // the command being handled came from the USB console
static uint hv_slice, vth_slice;
static link_t lk;                      // the chain link (core 0 only)
static bool usb_off;                   // USB disconnected: a panel is upstream on J1's D+/D-

// ----------------------------------------------------------------------------- UART0 TX
// Lines to the ESP32 go through a ring that UART0's interrupt drains, so the main loop never waits on
// the UART (a T line takes ~1 ms at 921600 baud).
#define TXN 4096
static uint8_t txbuf[TXN];
static volatile uint32_t tx_head, tx_tail;

static void tx_fill(void) {                    // with interrupts off, or from the interrupt
    while (tx_tail != tx_head && uart_is_writable(uart0)) {
        uart_get_hw(uart0)->dr = txbuf[tx_tail];
        tx_tail = (tx_tail + 1) % TXN;
    }
    // The PL011 raises its TX interrupt only as the FIFO drains through its trigger level, so it is
    // enabled only while the FIFO is full and the ring still holds more.
    if (tx_tail != tx_head) hw_set_bits(&uart_get_hw(uart0)->imsc, UART_UARTIMSC_TXIM_BITS);
    else hw_clear_bits(&uart_get_hw(uart0)->imsc, UART_UARTIMSC_TXIM_BITS);
}

static void tx_write(const char *s, size_t n) {
    for (size_t i = 0; i < n; i++) {
        uint32_t next = (tx_head + 1) % TXN;
        while (next == tx_tail) tight_loop_contents();   // full (4 KB behind): the interrupt drains it
        txbuf[tx_head] = (uint8_t)s[i];
        tx_head = next;
    }
    uint32_t irq = save_and_disable_interrupts();
    tx_fill();
    restore_interrupts(irq);
}

// ----------------------------------------------------------------------------- output
static void __attribute__((format(printf, 2, 0))) vsend(bool to_link, const char *fmt, va_list ap) {
    char body[PROTO_MAX_LINE], line[PROTO_MAX_LINE + 8];
    vsnprintf(body, sizeof body, fmt, ap);
    size_t n = proto_frame(line, sizeof line, body);
    if (!n) return;
    if (to_link) tx_write(line, n);
    if ((!to_link || monitor) && stdio_usb_connected()) fputs(line, stdout);
}

// A line to the ESP32 (and to the console with "mon").
static void __attribute__((format(printf, 1, 2))) send(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vsend(true, fmt, ap);
    va_end(ap);
}

// A line to the ESP32, or to the console only.
static void __attribute__((format(printf, 2, 3))) emit(bool to_link, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vsend(to_link, fmt, ap);
    va_end(ap);
}

// A reply to whichever side sent the command.
static void __attribute__((format(printf, 1, 2))) reply(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vsend(!from_console, fmt, ap);
    va_end(ap);
}

// ----------------------------------------------------------------------------- UART RX
#define RXN 2048
static volatile uint8_t rxbuf[RXN];
static volatile uint32_t rx_head, rx_tail;

static void on_uart0(void) {
    while (uart_is_readable(uart0)) {
        uint8_t c = (uint8_t)uart_getc(uart0);
        uint32_t n = (rx_head + 1) % RXN;
        if (n != rx_tail) {
            rxbuf[rx_head] = c;
            rx_head = n;
        }
    }
    tx_fill();
}

// ----------------------------------------------------------------------------- HV + threshold
static void vth_set(uint32_t mv) {
    if (mv < 10) mv = 10;
    if (mv > 1000) mv = 1000;
    vth_mv = mv;
    pwm_set_chan_level(vth_slice, PWM_CHAN_A, (uint16_t)(mv * 4096u / 3300u));
}

static bool hv_tick(repeating_timer_t *rt) {
    (void)rt;
    uint32_t sv = 0, si = 0;
    adc_select_input(ADC_V_MON);
    for (int k = 0; k < 4; k++) sv += adc_read();
    adc_select_input(ADC_I_MON);
    for (int k = 0; k < 4; k++) si += adc_read();
    adc_select_input(ADC_V12);
    uint32_t sb = adc_read();
    adc_select_input(ADC_V5);
    float v5 = adc_read() * (ADC_VREF / ADC_COUNTS) * V5_PER_V;
    v5_avg = v5_avg > 0 ? v5_avg + (v5 - v5_avg) * 0.25f : v5;
    if (v5_avg < v5_low) v5_low = v5_avg;
    hv_meas_t m;
    m.v = (sv / 4.0f) * (ADC_VREF / ADC_COUNTS) * HV_PER_VMON * hv_cal;
    m.i = (ADC_COUNTS - si / 4.0f) / ADC_COUNTS * ADC_VREF / I_MON_OHM;
    m.v12 = sb * (ADC_VREF / ADC_COUNTS) * V12_PER_V;
    m.gap_ok = gap_ok;
    hvctl_step(&hv, &m, 1e-3f, (float)(time_us_64() * 1e-6));
    bool en = hvctl_enabled(&hv);
    pwm_set_chan_level(hv_slice, PWM_CHAN_A, en ? (uint16_t)(hv.duty * (125000000u / HV_PWM_HZ)) : 0);
    gpio_put(PIN_HV_EN, en);
    hv_meas = m;
    hv_ticks++;
    return true;
}

static void gpio_cb(uint gpio, uint32_t events) {
    if (gpio == PIN_SYNC && (events & GPIO_IRQ_EDGE_RISE)) {
        sync_t = time_us_64();
        sync_flag = true;
    }
}

static void hw_init(void) {
    // the HV off first: gate low, enable low
    gpio_init(PIN_HV_EN);
    gpio_put(PIN_HV_EN, 0);
    gpio_set_dir(PIN_HV_EN, GPIO_OUT);
    gpio_set_function(PIN_HV_GATE, GPIO_FUNC_PWM);
    hv_slice = pwm_gpio_to_slice_num(PIN_HV_GATE);
    pwm_config pc = pwm_get_default_config();
    pwm_config_set_wrap(&pc, 125000000u / HV_PWM_HZ - 1);
    pwm_init(hv_slice, &pc, true);
    pwm_set_chan_level(hv_slice, PWM_CHAN_A, 0);

    gpio_set_function(PIN_VTH_PWM, GPIO_FUNC_PWM);
    vth_slice = pwm_gpio_to_slice_num(PIN_VTH_PWM);
    pwm_config vc = pwm_get_default_config();
    pwm_config_set_wrap(&vc, 4095);            // 30 kHz; the 10k/1uF filter leaves ~3 mV ripple
    pwm_init(vth_slice, &vc, true);
    vth_set(VTH_DEFAULT_MV);

    adc_init();
    adc_gpio_init(26);
    adc_gpio_init(27);
    adc_gpio_init(28);
    adc_gpio_init(29);

    // the ESP32-C3 runs: EN and IO9 high. Their 10k pull-ups fight the RP2040's reset-default
    // pull-downs (to ~2.75 V) until this point; drop those.
    gpio_init(PIN_ESP_EN);
    gpio_disable_pulls(PIN_ESP_EN);
    gpio_put(PIN_ESP_EN, 1);
    gpio_set_dir(PIN_ESP_EN, GPIO_OUT);
    gpio_init(PIN_ESP_BOOT);
    gpio_disable_pulls(PIN_ESP_BOOT);
    gpio_put(PIN_ESP_BOOT, 1);
    gpio_set_dir(PIN_ESP_BOOT, GPIO_OUT);

    gpio_init(PIN_SYNC);
    gpio_set_dir(PIN_SYNC, GPIO_IN);
    gpio_pull_down(PIN_SYNC);
    gpio_set_irq_enabled_with_callback(PIN_SYNC, GPIO_IRQ_EDGE_RISE, true, &gpio_cb);

    uart_init(uart0, ESP_BAUD);
    gpio_set_function(PIN_ESP_TX, GPIO_FUNC_UART);
    gpio_set_function(PIN_ESP_RX, GPIO_FUNC_UART);
    uart_set_fifo_enabled(uart0, true);
    irq_set_exclusive_handler(UART0_IRQ, on_uart0);
    irq_set_enabled(UART0_IRQ, true);
    uart_set_irq_enables(uart0, true, false);

    linkport_init();                           // both DE lines low
}

// ----------------------------------------------------------------------------- ESP32 helpers
static void esp_reset(bool download) {
    gpio_put(PIN_ESP_BOOT, download ? 0 : 1);
    gpio_put(PIN_ESP_EN, 0);
    sleep_ms(20);
    gpio_put(PIN_ESP_EN, 1);
    sleep_ms(100);                             // IO9 is sampled as EN rises
    gpio_put(PIN_ESP_BOOT, 1);
}

// Console "espflash": the ESP32-C3 into its ROM download mode, then a raw USB <-> UART bridge
// at 115200 until the board is reset. Use esptool with --baud 115200 --before no_reset
// --after no_reset (firmware/esp32c3/README.md).
static void esp_bridge(void) {
    uint32_t irq = save_and_disable_interrupts();
    hvctl_set_target(&hv, 0, (const hv_meas_t *)&hv_meas);
    restore_interrupts(irq);
    gpio_put(PIN_HV_EN, 0);
    pwm_set_chan_level(hv_slice, PWM_CHAN_A, 0);
    printf("ESP32-C3 bridge at 115200 baud; reset the board to leave.\n");
    while (tx_tail != tx_head) tight_loop_contents();
    uart_tx_wait_blocking(uart0);
    uart_set_irq_enables(uart0, false, false);
    hw_clear_bits(&uart_get_hw(uart0)->imsc, UART_UARTIMSC_TXIM_BITS);
    uart_set_baudrate(uart0, 115200);
    stdio_set_translate_crlf(&stdio_usb, false);
    esp_reset(true);
    for (;;) {
        watchdog_update();
        int c;
        while ((c = getchar_timeout_us(0)) >= 0) uart_putc_raw(uart0, (char)c);
        while (uart_is_readable(uart0)) putchar_raw(uart_getc(uart0));
    }
}

// ----------------------------------------------------------------------------- telemetry
// Why the RP2040 last started: its watchdog (the firmware hung), the RUN pin (the RESET button), a
// debugger, or power on (which includes a brownout of its 1.1 V core).
static const char *reset_cause(void) {
    if (watchdog_caused_reboot()) return "wdt";
    uint32_t r = vreg_and_chip_reset_hw->chip_reset;
    if (r & VREG_AND_CHIP_RESET_CHIP_RESET_HAD_RUN_BITS) return "run";
    if (r & VREG_AND_CHIP_RESET_CHIP_RESET_HAD_PSM_RESTART_BITS) return "dbg";
    return "por";
}

static void send_info(bool to_link) {
    char uid[2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES + 1];
    pico_get_unique_board_id_string(uid, sizeof uid);
    emit(to_link, "I %s %s %s %d %d", FW_VERSION, reset_cause(), uid, NX, NY);
}

static void send_t(bool to_link) {
    uint32_t irq = save_and_disable_interrupts();
    hvctl_t h = hv;
    hv_meas_t m = hv_meas;
    float v5 = v5_low < 1e8f ? v5_low : v5_avg;
    v5_low = 1e9f;
    restore_interrupts(irq);
    float now = (float)(time_us_64() * 1e-6);
    char in[24] = "- -";
    if (sens.in_ok) snprintf(in, sizeof in, "%ld %ld", (long)sens.in_mv, (long)sens.in_ma);
    emit(to_link, "T %llu %s %.0f %.0f %.0f %.0f %lu %lu %.0f %d %s %d %s %.0f", (unsigned long long)time_us_64(),
         hvctl_state_name(h.state), h.target, h.sp, m.v, m.i * 1e9f, (unsigned long)(h.duty * 1e6f),
         (unsigned long)vth_mv, m.v12 * 1e3f, m.v12 >= V12_MIN_V ? 1 : 0, h.fault[0] ? h.fault : "-", hvctl_sparks(&h, now),
         in, v5 * 1e3f);
}

static void send_p(bool to_link) {
    char g[40], r[48];
    if (sens.gap_ok) snprintf(g, sizeof g, "%ld %ld", (long)sens.gap_pa, (long)sens.gap_c100);
    else strcpy(g, "- -");
    // the room's humidity field stays in the line, always "-": the room sensor (an LPS22HH) has none
    if (sens.room_ok) snprintf(r, sizeof r, "%ld %ld -", (long)sens.room_pa, (long)sens.room_c100);
    else strcpy(r, "- - -");
    emit(to_link, "P %llu %s %s", (unsigned long long)time_us_64(), g, r);
}

static void print_stat(void) {
    sampler_stats_t s;
    sampler_stats(&s);
    printf("snapshots %lu  events %lu  dropped %lu  crosstalk cut %lu  stuck mask %012llx  LED mode %c  kp %g ki %g  "
           "HV cal %.4f\n",
           (unsigned long)s.snapshots, (unsigned long)s.events, (unsigned long)s.dropped, (unsigned long)s.xtalk,
           (unsigned long long)s.stuck, leds_mode(), hv.kp, hv.ki, (double)hv_cal);
}

// ----------------------------------------------------------------------------- the chain link
static int w_last_pos = -1, w_last_panels = -1, w_last_flags = -1;

// W <pos> <panels> <in> <out> <clk>: where this panel is in the chain (PROTOCOL.md "The chain").
static void send_w(bool to_link) {
    uint64_t ct;
    int clk = link_in_chain(&lk) && link_chain_time(&lk, time_us_64(), &ct) ? 1 : 0;
    emit(to_link, "W %d %d %d %d %d", lk.pos, link_panels(&lk), lk.up ? 1 : 0, lk.down ? 1 : 0, clk);
    w_last_pos = lk.pos;
    w_last_panels = link_panels(&lk);
    w_last_flags = (lk.up ? 1 : 0) | (lk.down ? 2 : 0) | (clk << 2);
}

static void link_service(void) {
    char line[PROTO_MAX_LINE + 8];
    static char turn[1024];
    uint64_t t0, now = time_us_64();
    link_tick(&lk, now);
    for (int k = 0; k < 8 && linkport_line(LINK_IN, line, sizeof line, &t0); k++) {
        const char *d = link_rx(&lk, LINK_IN, line, t0, time_us_64());
        if (d) send("%s", d);
    }
    for (int k = 0; k < 8 && linkport_line(LINK_OUT, line, sizeof line, &t0); k++) {
        const char *d = link_rx(&lk, LINK_OUT, line, t0, t0);
        if (d) send("%s", d);
    }
    // our turn on IN, if the panel upstream just handed it over
    now = time_us_64();
    if (!linkport_busy(LINK_IN) && link_in_due(&lk, now)) {
        size_t n = link_in_turn(&lk, now, turn, sizeof turn);
        linkport_send(LINK_IN, turn, n, 0);
    }
    // a turn on OUT
    now = time_us_64();
    if (!linkport_busy(LINK_OUT) && link_out_due(&lk, now)) {
        uint64_t at;
        size_t n = link_out_turn(&lk, now, turn, sizeof turn, &at);
        linkport_send(LINK_OUT, turn, n, at);
    }
    // A panel upstream owns J1's D+/D-: take this RP2040 off USB until it goes.
    if (lk.up != usb_off) {
        usb_off = lk.up;
        if (usb_off) tud_disconnect();
        else tud_connect();
    }
}

static void print_chain(void) {
    uint64_t ct;
    bool clk = link_in_chain(&lk) && link_chain_time(&lk, time_us_64(), &ct);
    printf("chain: unit %04x  position %d of %d  IN %s  OUT %s  clock %s\n", lk.unit, lk.pos, link_panels(&lk),
           lk.up ? "panel" : "-", lk.down ? "panel" : "-", clk ? "ok" : "-");
    if (sens.in_ok)
        printf("  input %.2f V %.2f A (%.1f W)", sens.in_mv / 1e3, sens.in_ma / 1e3, sens.in_mv * (double)sens.in_ma / 1e6);
    else
        printf("  input: no INA226");
    printf("  5.2 V rail %.2f V%s\n", (double)v5_avg, v5_avg < V5_LOW_V ? " (low: the boost is at its limit)" : "");
    printf("  lines ok %lu bad %lu  relayed %lu  syncs %lu  clock fit %d pairs, %.2f ppm, resets %lu  turns missed %lu\n",
           (unsigned long)lk.rx_ok, (unsigned long)lk.rx_bad, (unsigned long)lk.relayed, (unsigned long)lk.syncs,
           lk.clk.n, lk.clk.slope * 1e6, (unsigned long)lk.clk.resets, (unsigned long)lk.turns_missed);
    printf("  queued IN %d OUT %d  queue drops IN %lu OUT %lu  rx drops IN %lu OUT %lu\n", lk.q[LINK_IN].n,
           lk.q[LINK_OUT].n, (unsigned long)lk.q[LINK_IN].dropped, (unsigned long)lk.q[LINK_OUT].dropped,
           (unsigned long)linkport_dropped(LINK_IN), (unsigned long)linkport_dropped(LINK_OUT));
}

// ----------------------------------------------------------------------------- commands
static void handle(const char *line, bool console) {
    proto_msg_t m;
    if (!proto_parse(line, !console, &m)) {
        if (console) printf("? bad line\n");
        return;
    }
    from_console = console;
    if (!console) link_last_ms = to_ms_since_boot(get_absolute_time());
    uint32_t now = to_ms_since_boot(get_absolute_time());
    char L[2] = {m.letter, 0};
    switch (m.letter) {
    case 'V': {
        float v;
        if (!proto_f(&m, 0, &v)) { reply("A V err bad"); break; }
        uint32_t irq = save_and_disable_interrupts();
        const char *r = hvctl_set_target(&hv, v, (const hv_meas_t *)&hv_meas);
        restore_interrupts(irq);
        if (r) reply("A V err %s", r);
        else reply("A V ok");
        break;
    }
    case 'G': {                                // this unit's V_MON calibration factor
        float g;
        if (!proto_f(&m, 0, &g) || !(g >= HV_CAL_MIN && g <= HV_CAL_MAX)) { reply("A G err bad"); break; }
        hv_cal = g;
        reply("A G ok");
        break;
    }
    case 'D': {
        uint64_t mv;
        if (!proto_u64(&m, 0, &mv) || mv < 10 || mv > 1000) { reply("A D err bad"); break; }
        vth_set((uint32_t)mv);
        reply("A D ok");
        break;
    }
    case 'M':
        if (m.nfields < 1 || !strchr("acpo", m.field[0][0]) || m.field[0][1]) { reply("A M err bad"); break; }
        leds_set_mode(m.field[0][0]);
        reply("A M ok");
        break;
    case 'L': {
        uint32_t x, y;
        uint64_t hold, blink = 0;
        if (!proto_hex32(&m, 0, &x) || !proto_hex32(&m, 1, &y) || !proto_u64(&m, 2, &hold) ||
            (m.nfields > 3 && !proto_u64(&m, 3, &blink))) { reply("A L err bad"); break; }
        if (leds_pattern(x, y, (uint32_t)hold, (uint32_t)blink, now)) reply("A L ok");
        else reply("A L err mode");
        break;
    }
    case 'C': {
        stat_colour_t c;
        if (m.nfields < 1 || !status_parse(m.field[0], &c)) { reply("A C err bad"); break; }
        stat_want = c;
        stat_want_blink = m.nfields > 1 && m.field[1][0] == '1';
        reply("A C ok");
        break;
    }
    case 'Q':
        send_info(!console);
        send_t(!console);
        send_p(!console);
        send_w(!console);
        reply("A Q ok");
        break;
    case 'N':                                  // a packet for the other panels: no reply (they come often)
        if (m.nfields != 1 || !link_local(&lk, m.field[0])) {
            if (console) printf("? N <hex>, up to %d digits\n", LINK_MAX_HEX);
        }
        break;
    case 'K': {                                // console: loop gains
        float kp, ki;
        if (!proto_f(&m, 0, &kp) || !proto_f(&m, 1, &ki)) { reply("A K err bad"); break; }
        uint32_t irq = save_and_disable_interrupts();
        hv.kp = kp;
        hv.ki = ki;
        restore_interrupts(irq);
        reply("A K ok");
        break;
    }
    case 0:                                    // console words
        if (!console) break;
        if (!strcmp(m.field[0], "espflash")) esp_bridge();
        else if (!strcmp(m.field[0], "espreset")) { esp_reset(false); printf("ESP32-C3 reset\n"); }
        else if (!strcmp(m.field[0], "stat")) print_stat();
        else if (!strcmp(m.field[0], "chain")) print_chain();
        else if (!strcmp(m.field[0], "mon")) { monitor = !monitor; printf("monitor %s\n", monitor ? "on" : "off"); }
        else if (!strcmp(m.field[0], "help"))
            printf("commands: V <volts>  D <mV>  M a|c|p|o  L <x> <y> <ms> [blink]  C <colour> [1]  G <cal>  Q\n"
                   "          K <kp> <ki>  stat  chain  mon  espreset  espflash   (see firmware/PROTOCOL.md)\n");
        else printf("? unknown\n");
        break;
    default:
        if (console) printf("? unknown command %s\n", L);
        break;
    }
}

// ----------------------------------------------------------------------------- main
int main(void) {
    hvctl_init(&hv);
    hw_init();                                 // HV off before anything else
    stdio_init_all();
    leds_init();
    sensors_init();
    sensors_read(&sens);
    gap_ok = sens.gap_ok;
    sampler_start();
    {
        pico_unique_board_id_t id;             // the chain's unit id: the flash ID folded to 16 bits
        pico_get_unique_board_id(&id);
        uint16_t u = 0;
        for (int k = 0; k + 1 < PICO_UNIQUE_BOARD_ID_SIZE_BYTES; k += 2) u ^= (uint16_t)(id.id[k] << 8 | id.id[k + 1]);
        link_init(&lk, u);
    }

    static repeating_timer_t hv_timer;
    add_repeating_timer_us(-1000, hv_tick, NULL, &hv_timer);
    watchdog_enable(250, true);
    send_info(true);

    char uline[PROTO_MAX_LINE + 8], cline[PROTO_MAX_LINE + 8];
    size_t ulen = 0, clen = 0;
    bool udrop = false;
    uint32_t last_ticks = 0, next_t = 0, next_p = 0;
    for (;;) {
        uint32_t now = to_ms_since_boot(get_absolute_time());
        if (hv_ticks != last_ticks) {          // the HV loop is alive
            last_ticks = hv_ticks;
            watchdog_update();
        }

        link_service();

        // lines from the ESP32-C3
        while (rx_tail != rx_head) {
            char c = (char)rxbuf[rx_tail];
            rx_tail = (rx_tail + 1) % RXN;
            if (c == '\n') {
                uline[ulen] = 0;
                if (ulen && !udrop) handle(uline, false);
                ulen = 0;
                udrop = false;
            } else if (ulen < PROTO_MAX_LINE + 4) {
                uline[ulen++] = c;
            } else {
                udrop = true;                  // overlong (or the ROM's boot log): drop to the newline
            }
        }
        // the USB console
        int ch;
        while ((ch = getchar_timeout_us(0)) >= 0) {
            if (ch == '\r' || ch == '\n') {
                cline[clen] = 0;
                if (clen) handle(cline, true);
                clen = 0;
            } else if (clen < PROTO_MAX_LINE) {
                cline[clen++] = (char)ch;
            }
        }

        link_service();

        // hits, with the chain clock in a chain
        hit_event_t ev;
        for (int n = 0; n < 32 && sampler_get(&ev); n++) {
            uint32_t x, y, cx, cy;
            band_to_xy(ev.band, &x, &y);
            band_to_xy(ev.xtalk, &cx, &cy);
            uint64_t ct;
            if (link_in_chain(&lk) && link_chain_time(&lk, ev.t_us, &ct))
                send("H %llu %lx %lx %u %lx %lx %llu", (unsigned long long)ev.t_us, (unsigned long)x, (unsigned long)y,
                     ev.nsnap, (unsigned long)cx, (unsigned long)cy, (unsigned long long)ct);
            else
                send("H %llu %lx %lx %u %lx %lx", (unsigned long long)ev.t_us, (unsigned long)x, (unsigned long)y,
                     ev.nsnap, (unsigned long)cx, (unsigned long)cy);
            leds_hit(x, y, now);
            link_service();                    // a burst of hits mustn't make the chain miss its turn
        }
        uint64_t st;
        while (sampler_get_stuck(&st)) {
            for (int i = 0; i < NCH; i++) {
                if (!((st >> i) & 1)) continue;
                char nm[4];
                band_name(i, nm);
                send("F ST %s stuck on, masked for 1 s", nm);
            }
        }
        if (sync_flag) {
            sync_flag = false;
            send("S %llu", (unsigned long long)sync_t);
        }

        // HV faults
        char code[3] = {0};
        uint32_t irq = save_and_disable_interrupts();
        if (hv.fault_new) {
            hv.fault_new = false;
            memcpy(code, hv.fault, 3);
        }
        bool faulted = hv.state == HV_FAULT;
        bool on = hv.target > 0;
        hv_meas_t fm = hv_meas;
        restore_interrupts(irq);
        if (!strcmp(code, "MN"))
            send("F MN V_MON %.0f V, I_MON %.0f %% of full scale with the HV off: HV refused", fm.v,
                 100.0f * (1.0f - fm.i * I_MON_OHM / ADC_VREF));
        else if (code[0]) send("F %s HV off", code);
        if (on && link_last_ms && now - link_last_ms > LINK_TIMEOUT_S * 1000u) {
            irq = save_and_disable_interrupts();
            hvctl_set_target(&hv, 0, (const hv_meas_t *)&hv_meas);
            restore_interrupts(irq);
            if (stdio_usb_connected()) printf("# no line from the ESP32-C3 for %d s: HV off\n", LINK_TIMEOUT_S);
        }

        // telemetry and sensors
        if ((int32_t)(now - next_t) >= 0) {
            next_t = now + 500;
            send_t(true);
        }
        if ((int32_t)(now - next_p) >= 0) {
            next_p = now + 1000;
            sensors_read(&sens);
            gap_ok = sens.gap_ok;
            send_p(true);
            send_w(true);
        }
        {   // the chain changed: say so at once
            uint64_t ct;
            int clk = link_in_chain(&lk) && link_chain_time(&lk, time_us_64(), &ct) ? 1 : 0;
            int flags = (lk.up ? 1 : 0) | (lk.down ? 2 : 0) | (clk << 2);
            if (lk.pos != w_last_pos || link_panels(&lk) != w_last_panels || flags != w_last_flags) send_w(true);
        }
        link_service();

        leds_tick(now);
        if (faulted) status_set(STAT_RED, true);
        else status_set(stat_want, stat_want_blink);
        status_tick(now);
    }
}
