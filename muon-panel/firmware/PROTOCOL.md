# RP2040 ↔ ESP32-C3 link, and the chain

The readout board's two processors talk over one UART. Panels wired in a
chain also talk to each other, RP2040 to RP2040, over the USB-C cables'
D+/D- pairs ([The chain](#the-chain), below).

The UART:

| RP2040 | | ESP32-C3-WROOM-02 |
|---|---|---|
| GP0 (UART0 TX) | → | pin 11, U0RXD |
| GP1 (UART0 RX) | ← | pin 12, U0TXD |
| GP19 (input, rising-edge IRQ) | ← | pin 3, IO4: the once-a-second sync pulse |
| GP14 (output) | → | pin 2, EN (10 k pull-up, 1 µF): the RP2040 can reset the ESP32 |
| GP15 (output) | → | pin 8, IO9 (10 k pull-up): low at reset = download mode |

**921 600 baud, 8N1.** The ESP32-C3's ROM prints its boot log on the
same pins at 115 200 baud, so each side ignores any line that fails its
checksum.

## Framing

Every message is one line of ASCII:

```
<letter> <field> <field> ... *<cs>\n
```

- Fields are separated by single spaces. Numbers are decimal unless the
  table says hex (hex has no `0x`; either case is accepted).
- `<cs>` is two upper-case hex digits: the XOR of every byte before the `*`
  (the letter, the spaces and the fields).
  Example: `Q*51`, since 'Q' is 0x51.
- Lines longer than 200 bytes are dropped. A receiver drops any line whose
  checksum is wrong, and any line with an unknown letter.
- The RP2040's USB console accepts the same commands typed by hand, and
  there the checksum may be left off.

## RP2040 → ESP32

| Line | When | Fields |
|---|---|---|
| `I <ver> <reset> <uid> <columns> <rows>` | at boot, and in reply to `Q` | firmware version (e.g. `rp-0.1`); reset cause: `wdt` (its watchdog: the firmware hung), `run` (the RUN pin: the RESET button), `dbg` (a debugger) or `por` (power on, which includes a brownout); the RP2040's flash unique ID (16 hex digits); the readout board's grid it was built for, X strips and Y strips: `22 21` on the full unit, `8 8` on the Muon Panel Mini (older RP2040 firmware stops after `uid`). The ESP32 stops with fault `GR` if its own build is for the other grid |
| `H <t> <x> <y> <n> <cx> <cy> [<ct>]` | every hit | `t` = the RP2040's µs counter at the hit's first snapshot (decimal, 64-bit); `x` = X channels that fired (hex, bit k = X strip k: 22 bits on the full unit, 8 on the Mini); `y` = Y channels (hex, bit m = Y strip m: 21 bits, 8 on the Mini); `n` = how many ~6 µs snapshots it lasted; `cx`, `cy` = X and Y channels left out of `x` and `y` as crosstalk (hex; see below); `ct` = the chain clock at `t` (decimal µs), only when the panel is in a chain and has the chain's clock. A reader may stop after `n` |
| `S <t>` | each rising edge on GP19 | the RP2040's µs counter at the edge |
| `T <t> <state> <set> <ramp> <hv> <i> <duty> <vth> <v12> <pg> <fault> <sparks> <vin> <iin> <v5>` | 2 per second | `state` = `off`, `ramp`, `on` or `fault`; `set` = the target (V); `ramp` = the ramping set-point (V); `hv` = measured (V); `i` = ladder current (nA); `duty` = the drive level (ppm): the HV board's buck makes 3.0 V × duty; `vth` = comparator threshold (mV); `v12` = the HV board's 12 V rail, made from the 5.2 V rail by the readout board's MT3608 (mV); `pg` = 1 if it is at least 10.5 V; `fault` = fault code or `-`; `sparks` = sparks counted in the last 60 s; `vin`, `iin` = the input on J1 from the INA226, averaged over ~1 s (mV, mA; `-` if it doesn't answer); `v5` = the 5.2 V rail the board runs on, the lowest it fell (averaged over ~4 ms) since the last `T` (mV). A reader should accept a line that ends at `sparks` (older RP2040 firmware) |
| `P <t> <gap_pa> <gap_c> <room_pa> <room_c> <room_rh>` | 1 per second | gap pressure (Pa, from the LPS22HH in the gas) and its chip temperature (0.01 °C); room pressure (Pa) and temperature (0.01 °C) from the readout board's LPS22HH; `room_rh` is always `-`, as that sensor has no humidity (the field stays for older readers). A sensor that does not answer gives `-` in its fields |
| `F <code> <text...>` | when a fault trips, once | see the fault codes below; free text after the code |
| `W <pos> <panels> <in> <out> <clk>` | 1 per second, at once when it changes, and in reply to `Q` | the chain: `pos` = this panel's position (0 = the head, the panel with nothing upstream); `panels` = panels in the whole chain, this one included (1 = not in a chain); `in`, `out` = 1 if a panel answers on J1 (upstream) or J3 (downstream); `clk` = 1 if `H` lines carry `ct` |
| `N <unit> <hex>` | when a packet arrives along the chain | a packet another panel's ESP32 sent with `N`: `unit` = the chain id of the panel it came from (4 hex digits, from its RP2040's flash ID); `hex` = the packet, at most 94 bytes (188 digits) |
| `A <letter> <ok\|err> [text...]` | in reply to every command | |

**Reading `H`: crosstalk.** A big hit on one strip kicks every other
channel through the pad array's X–Y capacitance, for less than one
snapshot, at the hit's start. So the RP2040 reports a channel in `x` or `y`
only if it was on in two snapshots running, or in a snapshot where no more
than 6 channels of its axis were on. The rest go in `cx` and `cy`. An axis
left empty that way keeps every channel it had, and its `cx` or `cy` is 0.
An air shower that fills one axis for a single snapshot, beside a longer hit
on that axis, looks just like crosstalk: add `cx` and `cy` back to see it.

**Reading `T`.** `state` follows the ramping set-point, not the measured
voltage: `on` means the set-point has reached `set`. Compare `hv` with `set`
to see whether the supply got there. One that can't sits at full duty
(`duty` 870000) with `hv` below `set`: below 300 V with the set-point past
4 kV that trips `NR`, and more than 1 kV short for 5 s trips `DS`. In a
fault, `set` keeps the last target and `ramp` is 0.

**Reboots.** `I` is the same at boot and in reply to `Q`. A reboot shows in
`T`: its `t`, the µs counter, starts again from zero.

**Fault codes.** Every fault turns the drive and HV_EN off. It stays off
until the ESP32 sends `V 0`, then a new target.

| Code | Meaning |
|---|---|
| `OV` | measured HV above 14.4 kV for 50 ms. The HV board's comparator stops it at ~14.9 kV anyway, from its own reference; 14.4 kV keeps the firmware's trip below that even with the reading 2.5 % low (the +3V3 rail high, uncalibrated: `G`) |
| `OC` | ladder current more than 8 µA above what the divider draws at the measured voltage, for 0.5 s |
| `NR` | no response: the set-point past 4 kV (the HV board's oscillator starts near 3.3 kV) and the HV still below 300 V for 3 s. The header is unplugged or not making contact, or the HV board is faulty |
| `DS` | drive stalled: the drive at its maximum and the HV more than 1 kV under the set-point for 5 s. The HV board's oscillator, started at full drive into an uncharged ladder, can lock into a fast low-voltage mode; the retry ramps the drive up from zero, which starts it cleanly. Repeated, the HV board is faulty |
| `SP` | more than 5 sparks (the HV dropping by >5 % in 10 ms) in 60 s |
| `PG` | the 12 V rail below 10.5 V: asked for HV without it, or it sagged for 100 ms while on (the boost, or the USB supply, failing) |
| `SN` | no gap pressure sensor: HV refused, the gap can't be monitored |
| `MN` | the monitor lines implausible at a start, so the HV is refused: with the drive off, I_MON below 90 % of full scale, or V_MON above 200 V once the supply has been off for 30 s (or since the RP2040 started). One of their header pins isn't making contact (with the whole HV board missing, `SN` refuses first): V_MON and I_MON then float (only 1 kΩ to 1 nF on the readout board), and `NR` could no longer see a missing HV. The text gives both readings. A restart of the RP2040 with the plane still charged also trips it; the retry 30 s later finds the plane bled down |
| `ST` | a channel stuck on (fired continuously for 10 ms); it is masked for 1 s. Not a trip: HV stays on. The text names the channel |
| `GR` | (the ESP32's own, not the RP2040's) the readout board's grid in the RP2040's `I` line isn't the one the ESP32 firmware was built for: a full unit's build on a Mini or the other way round. HV stays off and no retry clears it; flash the matching build (README.md) |

## ESP32 → RP2040

| Line | Meaning |
|---|---|
| `V <volts>` | HV target, 0–14 100. The RP2040 ramps to it at ≤ 100 V/s up (down at once). `V 0` turns the supply off and clears a fault. Sending the same target again changes nothing. In a fault, a non-zero target is refused (`A V err <code>`) |
| `D <mV>` | comparator threshold, 10–1000 mV (default 100) |
| `M <a\|c\|p\|o>` | LED grid mode: `a` all hits (the RP2040 lights every hit itself, for 50 ms; the default); `c` coincidences (the RP2040 lights nothing itself; the ESP32 sends `L` for hits that matched); `p` pattern (only `L` patterns, e.g. the fill gauge); `o` off. Every `M` clears all `L` patterns |
| `L <x> <y> <hold_ms> [<blink_ms>]` | light the LEDs where columns `x` (hex, one bit a column) cross rows `y` (hex, one bit a row) for `hold_ms` (0 = until `L 0 0 0`, which clears every pattern). With `blink_ms`, the pattern flashes on and off with that half-period. Up to 16 patterns at once; a 17th replaces the oldest. The grid is a plain row/column matrix, so two patterns driven together would show as every chosen column × every chosen row: in mode `p` they take turns, 4 ms each, and each shows as itself; in mode `c` they are OR-ed, like mode `a`'s hits. Each line has its own 1 kΩ, so a pattern of c columns × r rows lights each of its LEDs with ~1.5 mA / (c + r) (one LED 0.75 mA, the whole grid ~35 µA; ~95 µA on the Mini's 8 × 8): keep big patterns sparse. Ignored in mode `a` and `o` |
| `G <factor>` | this unit's V_MON calibration, 0.9–1.1; 1.0 from each start until the ESP32 sends it. The RP2040 multiplies its HV reading by it: its ADC's reference is the bare +3V3 rail (±2.5 %), and V_MON is not ratiometric. The factor is the rail's measured voltage / 3.300, or, with an HV probe on the plane, the present factor × probe / `hv`. The ESP32 keeps it in NVS and sends it before any `V` once the link is up or the RP2040 restarts, and with each keep-alive. `A G err bad` outside the range |
| `C <colour> [blink]` | status LED: `off`, `green`, `blue`, `amber`, `red`; `blink` = 1 to flash at 1 Hz. The RP2040 forces red on any fault it trips itself |
| `Q` | ask for `I`, `T`, `P` and `W` at once |
| `N <hex>` | a packet for every other panel in the chain, at most 94 bytes (188 hex digits). It goes both ways along the chain and reaches each panel's ESP32 once, as `N <unit> <hex>`. Dropped if there is no chain. **No `A` reply** (they come often) |

The ESP32 is the master of the slow logic: fill mode, the plateau scan, the
density correction, health and the status light (design doc §2.11, §4.7).
The RP2040 owns everything time-critical or safety-related: sampling, the
LED grid in mode `a`, the HV loop, its limits and its trips. If the ESP32
stops talking, the RP2040 keeps the HV where it was, but drops it to 0 if no
valid line arrives for 30 s.

## Time

Hits carry the RP2040's own µs counter. Once a second, at a whole second of
the Wi-Fi TSF clock, the ESP32 raises IO4 for ~100 µs and records the TSF
value at the edge. The RP2040 answers with `S <t>`. The ESP32 pairs each `S`
with the TSF it recorded, fits `TSF = a + b·t` over the last ~10 pairs, and
converts each hit's `t` to TSF before it timestamps, logs or shares it.

With no Wi-Fi, the ESP32 still pulses IO4 once a second from its own clock,
so hits keep a timestamp. It marks those hits as unsynchronised, and they are
never matched with another unit's.

In a chain, `H` lines also carry `ct`, the chain's clock, and the ESP32 uses
that instead: see below.

## The chain

Each panel has two USB-C ports: J1, **IN** (5 V in, from a charger, a
computer or the panel before it), and J3, **OUT** (5 V straight through to
the next panel's IN). A cable from one panel's OUT to the next one's IN
carries the power and, on its D+/D- pair, a half-duplex RS-485 link between
the two RP2040s. The links are point to point, one per cable, so a chain of
n panels has n − 1 of them and each RP2040 passes on what isn't its own.

| RP2040 | | |
|---|---|---|
| GP20 (PIO1 TX), GP21 (UART1 RX), GP22 (PIO1 side-set) | ↔ | U7, an SP3485 on J1's D+ (A) / D- (B): DI, RO, DE |
| GP23 (PIO1 TX), GP24 (PIO1 RX), GP25 (PIO1 side-set) | ↔ | U8, an SP3485 on J3's D+ (A) / D- (B): DI, RO, DE |

Both receivers are always on (RE tied low), so each port hears itself while
it sends; the RP2040 drops those bytes. DE is driven by the PIO program
itself, so a driver turns off one bit after its last stop bit. U8's side has
4.7 k bias resistors (A up, B down) so an idle line reads as idle. There is
no termination: a cable of a metre or two is short against a 1 µs bit, so
its reflections die away long before the receiver samples.

On a computer's USB, U7 just listens to the USB traffic, which never passes
for a valid line. A panel whose IN hears a valid `B` (below) knows a panel
is upstream: it takes its RP2040 off USB (`tud_disconnect`) until the `B`
lines stop for a second.

**On the wire.** 1 Mbaud, 8N1. The same lines as on the UART (letter,
fields, `*cs`); a line with a bad checksum is dropped. The panel at the OUT
end of a cable (upstream) runs the link:

| Line | Way | Meaning |
|---|---|---|
| `Y <chain_us>` | down, first in a turn, every 20th turn (100 ms) | the chain clock at the moment this line's first start bit went out |
| `B <pos> <unit>` | down, last in a turn | "the panel at chain position `pos`, unit `unit`": the line is yours |
| `U <pos> <unit> <below>` | up, first in a turn | the answering panel's position, unit, and the panels from it to the end of the chain |
| `N <unit> <hex>` | either way | an ESP32's packet, passed along |
| `E` | up, last in a turn | the line is yours again |

Every 5 ms the upstream panel sends up to 2.5 ms of lines, ending with `B`.
The downstream panel waits 20 µs (the other driver turning off), then has up
to 2 ms for `U`, its own lines and `E`; if it can't start within 300 µs of
the `B` it skips that turn. The upstream panel takes the line back at `E`,
or 2.2 ms after its `B` if none comes. With nothing answering on OUT, a
panel sends a lone `B` every 100 ms to find out if that changes. A port that
hears nothing valid for 1 s is taken as empty: a panel whose IN goes quiet
is the head again.

A queue of 16 lines per port, oldest dropped first. Each link carries about
40 kB/s each way, a few hundred short packets a second.

**Position.** The head (nothing on IN) is position 0. A `B` tells the next
panel its position (the sender's + 1); a `U` tells the panel before it how
many panels follow. Every panel knows both within a few turns, and `W` tells
its ESP32.

**The chain clock** is the head RP2040's µs counter. A panel stamps the
first start bit of each `Y` it receives with its own counter (UART1's
receive interrupt, at the top priority and run from RAM, fires 9.5 bit times
after that edge), and fits chain − local as a straight line in local time
over the last 16 `Y`s (1.6 s). It sends its own `Y`s from that fit, so the
clock passes down the chain a hop at a time. A `Y` more than 50 µs off the
fit is dropped; two in a row (the head changed, or rebooted) restart the
fit. The host tests simulate three panels with clocks 40 ppm apart: the
clock holds to the microsecond two hops down. Hardware adds about a
microsecond of interrupt jitter a hop, which the fit averages.

**The ESP32 in a chain** (esp32c3/README.md):

- Hits whose `H` carries `ct` are stamped with the chain clock and marked
  as such. They go along the chain as `N` packets (the sender's MAC, then
  the same 'M' 'P' packet ESP-NOW carries, up to 5 hits), every 20 ms, and
  not over ESP-NOW.
- Hits on the chain clock match only hits on the chain clock, within
  20 µs; each hit waits 100 ms for the others' (a packet can wait ~5 ms a
  hop for its turn). Units on Wi-Fi outside the chain still match each other
  by the TSF, not the chain.
- Status packets go both ways. A unit heard on the chain is taken from the
  chain only: its ESP-NOW packets are dropped as duplicates.
