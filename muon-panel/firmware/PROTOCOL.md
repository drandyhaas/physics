# RP2040 ↔ ESP32-C3 link

The readout board's two processors talk over one UART:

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
| `I <ver> <reset> <uid>` | at boot, and in reply to `Q` | firmware version (e.g. `rp-0.1`); reset cause `por`, `wdt` or `sw`; the RP2040's flash unique ID (16 hex digits) |
| `H <t> <x> <y> <n> <cx> <cy>` | every hit | `t` = the RP2040's µs counter at the hit's first snapshot (decimal, 64-bit); `x` = X channels that fired (hex, bit k = X strip k, 22 bits); `y` = Y channels (hex, bit m = Y strip m, 21 bits); `n` = how many ~5 µs snapshots it lasted; `cx`, `cy` = X and Y channels left out of `x` and `y` as crosstalk (hex; see below). A reader may stop after `n` |
| `S <t>` | each rising edge on GP19 | the RP2040's µs counter at the edge |
| `T <t> <state> <set> <ramp> <hv> <i> <duty> <vth> <vbus> <pg> <fault> <sparks>` | 2 per second | `state` = `off`, `ramp`, `on` or `fault`; `set` = the target (V); `ramp` = the ramping set-point (V); `hv` = measured (V); `i` = ladder current (nA); `duty` = gate duty (ppm); `vth` = comparator threshold (mV); `vbus` = USB VBUS (mV); `pg` = 1 if the USB-PD controller reports 12 V; `fault` = fault code or `-`; `sparks` = sparks counted in the last 60 s |
| `P <t> <gap_pa> <gap_c> <room_pa> <room_c> <room_rh>` | 1 per second | gap pressure (Pa, from the LPS22HH in the gas) and its chip temperature (0.01 °C); room pressure (Pa), temperature (0.01 °C) and humidity (0.01 %RH) from the BME280. A sensor that does not answer gives `-` in its fields |
| `F <code> <text...>` | when a fault trips, once | see the fault codes below; free text after the code |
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
(`duty` 450000) with `hv` below `set`; below 300 V that trips `NR`. In a
fault, `set` keeps the last target and `ramp` is 0.

**Reboots.** `I` is the same at boot and in reply to `Q`. A reboot shows in
`T`: its `t`, the µs counter, starts again from zero.

**Fault codes.** Every fault turns the gate drive and HV_EN off. It stays off
until the ESP32 sends `V 0`, then a new target. There is no interlock field:
the reed switch sits in the HV_EN line, which the RP2040 drives but can't
read back, so an open interlock shows as `NR` once HV is asked for.

| Code | Meaning |
|---|---|
| `OV` | measured HV above 12.8 kV for 50 ms (the HV board's comparator cuts it at ~13.2 kV anyway) |
| `OC` | ladder current more than 8 µA above what the divider draws at the measured voltage, for 0.5 s |
| `NR` | no response: gate driven for 3 s and the HV still below 300 V. The interlock is open (rail 4 off), the header is unplugged, or the HV board is faulty |
| `SP` | more than 5 sparks (the HV dropping by >5 % in 10 ms) in 60 s |
| `PG` | asked for HV without 12 V from the charger (PD power-good off, or VBUS below 10.5 V) |
| `SN` | no gap pressure sensor: HV refused, the gap can't be monitored |
| `ST` | a channel stuck on (fired continuously for 10 ms); it is masked for 1 s. Not a trip: HV stays on. The text names the channel |

## ESP32 → RP2040

| Line | Meaning |
|---|---|
| `V <volts>` | HV target, 0–12 500. The RP2040 ramps to it at ≤ 100 V/s up (down at once). `V 0` turns the supply off and clears a fault. Sending the same target again changes nothing. In a fault, a non-zero target is refused (`A V err <code>`) |
| `D <mV>` | comparator threshold, 10–1000 mV (default 100) |
| `M <a\|c\|p\|o>` | LED grid mode: `a` all hits (the RP2040 lights every hit itself, for 50 ms; the default); `c` coincidences (the RP2040 lights nothing itself; the ESP32 sends `L` for hits that matched); `p` pattern (only `L` patterns, e.g. the fill gauge); `o` off. Every `M` clears all `L` patterns |
| `L <x> <y> <hold_ms> [<blink_ms>]` | light the LEDs where columns `x` (hex, 22 bits) cross rows `y` (hex, 21 bits) for `hold_ms` (0 = until `L 0 0 0`, which clears every pattern). With `blink_ms`, the pattern flashes on and off with that half-period. Up to 16 patterns are shown at once (OR-ed); a 17th replaces the oldest. Ignored in mode `a` and `o` |
| `C <colour> [blink]` | status LED: `off`, `green`, `blue`, `amber`, `red`; `blink` = 1 to flash at 1 Hz. The RP2040 forces red on any fault it trips itself |
| `Q` | ask for `I`, `T` and `P` at once |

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
