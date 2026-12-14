# Muon Panel: ESP32-C3 firmware

The readout board's ESP32-C3-WROOM-02 (4 MB flash) runs the slow logic. The
RP2040 does the fast work (strips, the HV loop and its trips, the sensors,
the LED grid in mode `a`) and talks to it over UART0 at 921 600 baud, as
described in [../PROTOCOL.md](../PROTOCOL.md). This side:

- **Link:** checks every line from the RP2040 (checksum, letter, fields)
  and drops bad ones. It frames each command with its checksum. If nothing
  valid arrives for 3 s it calls the link down and sends `Q` every 2 s.
  Every 10 s it resends `D` (and `G`, the HV calibration) as a keep-alive,
  so the RP2040's 30 s watchdog never fires.
- **Fill mode:** HV is off and the LED grid is a pressure gauge (mode
  `p`).
  - Rows light from the service edge, 10 mbar per row, in every third
    column (3–18).
  - Columns 0 and 21 mark the 90–138 mbar band. The RP2040 shows the bar
    and the markers in turn, so each shows as itself.
  - A lattice of 6 × 5 dots over the whole grid flashes above 207 mbar
    (3 psi), or if the gap sensor is off scale or missing. Each line has
    its own 1 kΩ, so few lines at a time keep the LEDs bright: ~140 µA each,
    against ~35 µA with the whole grid lit.
  - The status light is green in the band, amber outside it, and flashes
    red when too high.
  - Fill mode ends after the lead has sat in the band for a minute without
    moving more than 10 mbar; a scan follows.
- **Plateau scan:** 100 V steps, 3 s settle, 20 s dwell.
  - The scan starts 1.5 kV below the last knee (scaled to today's gas
    density), or at 8 kV the first time.
  - It climbs until the curve has been flat for 800 V past the knee, then
    sweeps down if it started on the plateau.
  - The knee is where a Poisson-weighted logistic fit reaches 95 % of the
    plateau; the fallback is the smoothed crossing. The working point is
    the knee + 500 V.
- **Running:** HV = working point × (gap P/T) / (gap P/T at the scan).
  - Only the gap's own density is used, never the room's.
  - Corrections smaller than 20 V are not sent.
- **Health:**
  - A re-scan runs weekly, and after each fill.
  - Amber if:
    - the knee has risen more than 300 V since the first scan after the
      fill (scaled to the fill's density),
    - the 6-hour rate has fallen more than 10 % below its usual level,
    - the gap has been below room pressure for a day,
    - or the last scan found no plateau.
  - Red on faults:
    - `OV`, `OC`, `SP` and `DS` retry after 5 min, at most 3 times an hour,
      then stay red until cleared.
    - `NR`, `PG` and `MN` retry after 30 s.
    - `SN` waits for the sensor.
    - `ST` is only logged.
    - `GR` (the RP2040's board has the other grid: a full unit's build on a
      Mini or the other way round) never retries: flash the matching build.
- **Saved in NVS** (Preferences namespace `muon`): the fill and scan state,
  the curve, the settings (the HV calibration too), the Wi-Fi credentials,
  and how many times the ESP32 has restarted after a brownout or a crash.
- **Reboot handling:** if the RP2040 reboots (an `I` line it wasn't asked
  for, or `T`'s clock going backwards), the ESP32 re-sends everything. A
  scan in progress starts again. The dashboard keeps the cause (`I`'s
  reset field: `wdt`, `run`, `dbg` or `por`) and how long ago.
- **Restarts of its own:** at boot the ESP32 reads `esp_reset_reason()`:
  power on, brownout (or a power glitch), crash (a panic or any watchdog),
  restart (its own: the dashboard's Restart, new Wi-Fi settings), or reset
  by the RP2040 (`espreset`, `espflash`). It counts brownouts and crashes in
  NVS.
- **Dead and noisy strips:** in run mode the ESP32 counts the hits on each
  strip over windows of 3000 hits (~1.5 min, ~140 a strip), whether the
  other layer fired or not. After each window, a strip under a quarter of
  the median strip is "not firing", and one over four times the median is
  "noisy". The median is the busier layer's, so a whole dead layer shows
  too. A window with fewer than 32 hits on the median strip judges nothing.
  Each window's verdict stands until the next, and a change goes in the
  event log.
- **Wi-Fi, in order:**
  1. The configured network.
  2. Otherwise, the strongest existing `MuonPanel-XXXX`.
  3. Otherwise, after one more look (with a 1–4.75 s pause that depends on
     the unit ID), it starts its own `MuonPanel-XXXX`: WPA2 password
     `muonpanel`, channel 6, 192.168.4.1. `XXXX` is the last two bytes of
     the MAC.

  A unit running its own network with nobody on it looks every 5 min for a
  lower-named one, or for the configured network, and moves there. That
  way, units switched on together end up on one network.
- **Clock:**
  - At each whole second of the Wi-Fi TSF, IO4 goes high for 100 µs and
    the ESP32 records the TSF at the edge.
  - Each `S` line is paired with that record, and `TSF = a + b·t` is
    fitted over the last 10 pairs.
  - Two outliers in a row (more than 500 µs off), or a step backwards,
    restart the fit.
  - With no Wi-Fi the unit uses its own µs clock. Those hits are marked
    and never matched with another unit's.
- **ESP-NOW:** hits are broadcast in batches every 10 ms, plus a status
  packet every second.
  - Each unit keeps about a second of the others' hits.
  - A local hit counts as a coincidence if another unit has a hit within
    ±100 µs. Optionally, the X-Y cells must also match within ±1 channel,
    for stacked units.
  - In LED mode `c` each local hit is held 20 ms for the others' hits to
    arrive. If it matched, `L <x> <y> 50` lights it.
- **A wired chain** (PROTOCOL.md "The chain"), when the RP2040's `W` lines
  say a panel is on either USB-C port:
  - Hits whose `H` line carries `ct` take the chain clock as their `tsf`,
    flagged `kHitChain`. They go to the RP2040 as `N <hex>` lines (this
    unit's MAC, then the usual hits packet, up to 5 hits) every 20 ms, which
    carries them to every other panel of the chain; they don't go over
    ESP-NOW. Status packets go both ways; they carry the unit's input
    voltage and current, so the dashboard's units table shows the whole
    chain's.
  - `N <unit> <hex>` lines from the RP2040 are the other panels' packets:
    they feed the same coincidence engine as ESP-NOW's, keyed by the MAC
    inside. An ESP-NOW packet from a unit heard on the chain in the last 3 s
    is dropped as a duplicate.
  - Hits on the chain clock match only hits on the chain clock, within
    ±20 µs, each held 100 ms (packets wait up to ~5 ms a hop for a turn on
    the wire). Wi-Fi hits still match Wi-Fi hits by the TSF.
- **Dashboard** on port 80 and a **live stream** on TCP port 2323 (see
  below).

## Files

| File | What |
|---|---|
| `muon_esp/muon_esp.ino` | sketch entry: `setup()` → `app::begin()`, `loop()` → `app::loop()` |
| `muon_esp/config.h` | **every tunable constant** (see below) |
| `muon_esp/proto.*` | line framing, checksums, parsing, command builders |
| `muon_esp/gas.*` | gap density, HV scaling, the LED gauge, jump and lead detectors, the 7-day history and leak fit |
| `muon_esp/scan.*` | the plateau scanner and the knee finder |
| `muon_esp/tsfit.*` | the TSF clock fit |
| `muon_esp/coinc.*` | ESP-NOW packet format, coincidence engine, hit log, hit map, rate meter |
| `muon_esp/controller.*` | the state machine (boot, fill, scan, run, fault), health, the status light |
| `muon_esp/app.*` | glue: UART, the main loop, ESP-NOW batching, saving |
| `muon_esp/net.*` | glue: Wi-Fi join procedure, ESP-NOW driver, the sync pulse |
| `muon_esp/web.*` | glue: HTTP API and the TCP stream |
| `muon_esp/store.*` | glue: NVS |
| `muon_esp/page.h` | the dashboard, one self-contained page (~21 KB, no CDN) |
| `test/` | host tests for everything that isn't glue |

The plain C++ files (proto, gas, scan, tsfit, coinc, controller, config)
have no Arduino includes and are what the host tests build. The glue is
kept thin.

## Build

Arduino ESP32 core **3.x** (ESP-IDF 5.x) or **4.0**. Both build with no
warnings under arduino-cli's `--warnings all`: 3.3.13 at 1.16 MB (88 % of
the default app partition), 4.0.0 at 1.21 MB (92 %).

### Arduino IDE

1. Boards Manager: install "esp32" by Espressif, version 3.x or 4.0.
2. Open `muon_esp/muon_esp.ino`.
3. Choose these settings:
   - Board: **ESP32C3 Dev Module**
   - USB CDC On Boot: **Disabled** (UART0 belongs to the RP2040)
   - Core Debug Level: **None** (anything else prints logs on UART0)
   - Flash Size: 4MB. Partition Scheme: Default 4MB with spiffs. If the
     sketch is too big, use "Huge APP (3MB No OTA)".
   - CPU 160 MHz.
4. Sketch → Export Compiled Binary.

### arduino-cli

```sh
arduino-cli config add board_manager.additional_urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core update-index
arduino-cli core install esp32:esp32          # the latest (4.0.0); esp32:esp32@3.3.13 for 3.x
arduino-cli compile \
  --fqbn esp32:esp32:esp32c3:CDCOnBoot=default,DebugLevel=none,PartitionScheme=default \
  --output-dir build muon_esp
```

For the Muon Panel Mini's readout board (8 × 8 strips), add
`--build-property "compiler.cpp.extra_flags=-DMUON_MINI"`, or in the Arduino IDE uncomment
`#define MUON_MINI` at the top of `config.h`; a build for the wrong grid stops with fault `GR`.

`CDCOnBoot=default` means Disabled. If the build is too big, use
`PartitionScheme=huge_app`. arduino-cli keeps one version of a core at a
time; to keep both, give the second its own data folder with
`--config-file` (a YAML file setting `directories.data`).

The build writes these to `build/`:

- `muon_esp.ino.bootloader.bin`
- `muon_esp.ino.partitions.bin`
- `muon_esp.ino.bin`
- `muon_esp.ino.merged.bin` (all of them in one image, at offset 0)

## Flashing

### Through the RP2040's USB bridge (no extra hardware)

1. Plug the readout board's USB-C into the computer and open the RP2040's
   USB console (any terminal, any baud).
2. Type `espflash`. The RP2040 does three things:
   - it turns the HV off,
   - it holds IO9 low and pulses EN, so the ESP32-C3 starts in its ROM
     download mode,
   - it bridges its USB port to the ESP32's UART0 at **115 200** baud.
3. Close the terminal, then run:

   ```sh
   esptool.py --chip esp32c3 --port /dev/cu.usbmodemXXXX --baud 115200 \
     --before no_reset --after no_reset \
     write_flash 0x0 build/muon_esp.ino.merged.bin
   ```

   - Use `--before no_reset --after no_reset`: the RP2040 does the reset,
     and the bridge can't toggle DTR/RTS.
   - Keep the baud at 115200: the bridge doesn't follow esptool's baud
     changes.
   - esptool 5 calls these `esptool`, `--before no-reset`,
     `--after no-reset` and `write-flash`.
   - To flash the separate images instead of the merged one:
     `write_flash 0x0 build/muon_esp.ino.bootloader.bin 0x8000 build/muon_esp.ino.partitions.bin 0xe000 <core>/tools/partitions/boot_app0.bin 0x10000 build/muon_esp.ino.bin`.
   - Once the bootloader and partitions are in place, an update needs only
     `write_flash 0x10000 build/muon_esp.ino.bin`. That takes about a
     minute at 115 200 baud.
4. **Reset the board** (or unplug it) to leave the bridge. The ESP32 then
   boots the new firmware.

The RP2040 console's `espreset` restarts the ESP32 without download mode.

### Through the ESP32's own USB pads (TP5/TP6)

1. Power the board.
2. Wire a USB cable's D+, D− and GND to the ESP32-C3's native USB pads
   (TP5/TP6: `ESP_USB_DP`, `ESP_USB_DM`; GND anywhere).
3. The chip's USB-Serial/JTAG appears as a serial port and esptool can
   reset it itself:

```sh
esptool.py --chip esp32c3 --port /dev/cu.usbmodemYYYY write_flash 0x0 build/muon_esp.ino.merged.bin
```

These pads work even if the firmware on the ESP32 is broken. "USB CDC On
Boot" stays Disabled either way: the pads are for flashing, not for a
console.

## Using it

- **Dashboard:** `http://muonpanel-xxxx.local/` (mDNS; `xxxx` is the unit
  ID in lower case), or the IP shown by your router. On a unit's own
  network it is `http://192.168.4.1/`.
  - Hit map (22 × 21, row 0 at the bottom, by the service edge): live,
    since reset, or coincident hits only, with a histogram of hits on each
    X strip under its columns and on each Y strip beside its rows (these
    count a hit whether the other layer fired or not). Strips the strip
    check flags are amber and named.
  - Rates, HV, current, threshold, the 12 V rail, the input's voltage and
    current, and the 5.2 V rail. The health list turns amber (the status
    light doesn't change) when the input falls below 4.0 V (the cable to
    this unit loses too much), its current passes 2.7 A (near a 3 A
    charger's limit), or the 5.2 V rail falls under 5.0 V (the boost at its
    limit).
  - Gap and room pressure, the lead and the leak rate.
  - Health, the scan curve with its knee and working point, and 7 days of
    history (CSV download). The health list also turns amber for a day
    after the ESP32 restarts from a brownout or a crash, or the RP2040
    restarts on its own (not from its RESET button), and while any strip
    is flagged.
  - A table and hit maps for every unit on the network (each with its
    input's voltage and current), merged and one per unit, plus the coincidence time-difference histogram.
  - Settings and actions.
- **Settings:**
  - LED grid: all hits, coincidences only, or off.
  - X-Y matching on or off.
  - Threshold.
  - HV calibration, 0.90–1.10 (default 1): the RP2040 multiplies its HV
    reading by it, since its ADC's reference is the bare +3V3 rail
    (±2.5 %). Set it to the rail's measured voltage / 3.300, or, with an HV
    probe on the plane, to the present value × the probe's reading / the
    dashboard's. Re-scan afterwards: the same target is now a different
    real voltage.
  - Wi-Fi network: saved, then the unit restarts. An empty name means use
    the MuonPanel networks.
- **Actions:**
  - Re-scan.
  - Fill mode.
  - Leave fill mode (skipping the gauge).
  - Clear a latched fault.
  - Reset the hit map.
  - Restart.
  - Forget everything: wipes NVS. The next boot treats the gas as never
    filled.
- **No login.** Anyone on the network can change these settings. None of
  them can take the HV past the RP2040's own limits.

### Live stream

`nc muonpanel-xxxx.local 2323` (or the IP) prints one JSON object per line:

```
{"type":"hello","unit":"3F2A","fw":"esp-0.1","columns":22,"rows":21,"note":"..."}
{"type":"hit","unit":"3F2A","tsf":1733412345123456,"t":98765432,"x":4096,"y":256,"n":3,"synced":true,"chain":false,"ownClock":false,"coinc":false}
{"type":"env","up":1234.5,"gapPa":112600,"gapC":22.41,"roomPa":101280,"roomC":22.10,"rh":41.2,"leadPa":11320,"mode":"run"}
{"type":"hv","up":1234.6,"state":"on","set":10760,"hv":10755,"i_nA":1830,"vin_mV":4930,"iin_mA":410,"v5_mV":5208,"target":10760,"fault":"","sparks":0,"mode":"run"}
{"type":"log","up":1200,"text":"scan done: knee 10250 V ..."}
{"type":"lost","hits":120}
```

- **Hits:** every unit's hits appear, each with its `unit` ID.
  - `x` is the X bit mask (bit k = column k, left to right).
  - `y` is the Y bit mask (bit k = row k, row 0 at the service edge).
  - `tsf` is µs on a shared clock when `synced` is true: the Wi-Fi TSF,
    or with `chain`, the wired chain's (the head panel's RP2040 counter).
  - `t` (this unit only) is the RP2040's raw counter.
  - A local hit shows up about 20 ms late (100 ms in a chain), once its
    coincidence is decided.
- **`env` and `hv`** follow the `P` and `T` lines (1 and 2 per second).
- **`lost`** means the reader fell more than 512 hits behind.
- **Limits:** up to 3 clients at once.

In Python:

```python
import json, socket
for line in socket.create_connection(("muonpanel-3f2a.local", 2323)).makefile():
    r = json.loads(line)
    if r["type"] == "hit":
        cols = [k for k in range(22) if r["x"] >> k & 1]
        rows = [k for k in range(21) if r["y"] >> k & 1]
```

### HTTP API

The same data as JSON; see `web.h` for the list.

| Request | Returns |
|---|---|
| `GET /api/status` | the state, readings, health, units, the chain, events and settings |
| `GET /api/live?since=N` | hits after sequence number N |
| `GET /api/map` | the hit map, and the hits on each X and Y strip, since the last reset |
| `GET /api/scan` | the scan curve |
| `GET /api/history` | CSV of 10-minute records |
| `POST /api/set`, `POST /api/do` | settings and actions |

## Tunable constants

All of them are in `muon_esp/config.h`, grouped and commented. The ones a
builder is most likely to touch:

| Constant | Default | What |
|---|---|---|
| `kFillTargetPa`, `kFillBandLowPa`, `kFillBandHighPa` | 10300, 9000, 13800 Pa | fill target and the green band (lead over the room) |
| `kOverPressurePa` | 20700 Pa | the alarm flashes (3 psi) |
| `kGaugePaPerRow` | 1000 Pa | gauge scale: 10 mbar per LED row |
| `kGaugeBarColumns`, `kGaugeBandColumns`, `kAlarmColumns`, `kAlarmRows` | columns 3, 6 … 18; 0 and 21; 0, 4, 8, 13, 17, 21 × rows 0, 5, 10, 15, 20 | the gauge's bar and band markers, and the alarm's dots |
| `kFillHoldMs`, `kFillStablePa` | 60 s, 1000 Pa | time in the band (and allowed drift) that ends fill mode |
| `kJumpPa`, `kJumpWindowMs` | 1500 Pa in 10 s | a pressure jump while running = someone is filling: fill mode |
| `kBootDensityChange` | 5 % | gap density changed this much while off: fill mode at boot |
| `kScanStartV`, `kScanBelowKneeV`, `kScanStepV` | 8000, 1500, 100 V | where scans start and the step |
| `kScanSettleMs`, `kScanDwellMs` | 3 s, 20 s | per point (a full scan is ~10–15 min) |
| `kKneeFraction`, `kWorkAboveKneeV` | 0.95, 500 V | knee definition and working point |
| `kPlateauPoints`, `kPlateauFlatTol`, `kPlateauMinHz` | 6, 8 %, 5 Hz | what counts as a plateau |
| `kScanConfirmAboveKneeV`, `kScanMaxV`, `kScanMaxHz` | 800 V, 14100 V, 1000 Hz | when the up-sweep stops |
| `kHvDeadbandV`, `kWorkMinV`, `kWorkMaxV` | 20 V, 3000 V, 13900 V | density correction deadband and clamp |
| `kHvMaxV`, `kHvCalMin`, `kHvCalMax` | 14100 V, 0.90, 1.10 | the RP2040's top target; the HV calibration's range |
| `kDefaultWorkV` | 11000 V | used only if the very first scan finds no plateau |
| `kRescanIntervalS` | 7 days | weekly re-scan (powered time) |
| `kKneeDriftAmberV`, `kRateDropAmber`, `kRateWindowMin` | 300 V, 10 %, 6 h | amber thresholds |
| `kLeadLostPa`, `kLeadRegainPa`, `kLeadLostAmberS` | 200, 500 Pa, 24 h | "gap below the room" detection |
| `kRetryShortMs`, `kRetryLongMs`, `kMaxLongRetriesPerHour` | 30 s, 5 min, 3 | fault retries |
| `kThresholdMvDefault` | 100 mV | comparator threshold until changed on the dashboard |
| `kApPassword`, `kApChannel` | `muonpanel`, 6 | the units' own network |
| `kSyncPulseUs`, `kFitPairs`, `kFitOutlierUs` | 100 µs, 10, 500 µs | clock sync |
| `kCoincWindowUs`, `kCoincHoldMs`, `kXYTolChannels`, `kCoincLedHoldMs` | 100 µs, 20 ms, 1, 50 ms | coincidences |
| `kNowBatchMs` | 10 ms | ESP-NOW batching |
| `kChainBatchMs`, `kChainHitsPerPkt` | 20 ms, 5 | hits along a wired chain |
| `kCoincWindowChainUs`, `kCoincHoldChainMs`, `kChainStaleMs` | 20 µs, 100 ms, 3 s | coincidences in a chain; a chain not heard of for 3 s is gone |
| `kVinLowMv`, `kIinHighMa`, `kV5LowMv` | 4000 mV, 2700 mA, 5000 mV | the dashboard warns when the input falls below, or its current rises above, these, or the 5.2 V rail falls below |
| `kStripWindowHits`, `kStripMinMedian`, `kStripQuietDiv`, `kStripNoisyMul` | 3000, 32, 4, 4 | the dead and noisy strip check |
| `kRestartAmberS` | 24 h | how long the dashboard shows a brownout, crash or watchdog restart as amber |
| `kStreamPort`, `kMaxStreamClients` | 2323, 3 | live stream |

## Host tests

```sh
test/run_tests.sh
```

This needs only a C++17 compiler: it builds the plain C++ files with
`test/test_main.cpp` and runs them. A fake RP2040 drives the controller
through the real line protocol (framed and checksummed both ways). The fake
ramps the HV at 100 V/s, makes hits from a sigmoid plateau curve, sends `T`
2/s and `P` 1/s, answers `Q`, and can trip faults or go silent.

The tests cover:

- **Protocol:** framing and checksums, parsing every line type, rejecting
  bad lines (including ESP32 boot-log noise and lines over 200 bytes), and
  the command builders.
- **Gas:** density and HV scaling, the gauge patterns in every zone, the
  jump and lead detectors, the history and its leak fit.
- **Knee finder:** clean curves, 12 seeded noisy scans (knee within
  ±150 V), low rates, noise above the plateau, a noise floor that is not a
  plateau, the down-sweep, and the no-plateau and unreachable-voltage
  cases.
- **TSF fit:** slope and offset, outliers, jumps.
- **Coincidences:** ESP-NOW packet round trip, X-Y cell matching, and the
  engine, including two simulated units end to end; the chain clock flag,
  and chain hits never matching Wi-Fi hits.
- **Chain lines:** `H` with `ct`, `W`, `N` both ways, and the size limits.
- **Controller:**
  - first fill → scan → run;
  - over-pressure and a bad sensor in fill mode;
  - boot straight to run, then density scaling;
  - a pressure jump → fill;
  - density changed while off;
  - no gap sensor;
  - fault retries and latching;
  - a fault during a scan;
  - the link watchdog and an RP2040 reboot;
  - the coincidence LED mode and the settings;
  - the HV calibration (sent before any `V`, again after an RP2040
    reboot, saved; out of range refused);
  - the weekly re-scan;
  - amber health, and a failed scan;
  - error acks;
  - the strip check (dead strips, a noisy one, a dead layer, too few hits)
    and the per-strip totals;
  - the brownout and crash counts.

The Arduino glue (`app`, `net`, `web`, `store`, the `.ino`) is not covered
by these tests; it compiles against the real cores (above) but has not run
on hardware.

## Notes on the protocol as used here

- `V` is sent when the wanted voltage changes. It is re-sent if two `T`
  lines in a row report a different `set`, at most every 5 s. After a fault
  the ESP32 sends `V 0` and later the new target, as PROTOCOL.md requires.
- `G` (the HV calibration) is sent before any `V` once the link is up or
  the RP2040 has restarted, and with every keep-alive.
- `M` is sent when the mode changes. In fill mode the gauge's `L` patterns
  are refreshed on every `P` line with a 2.5 s hold, after an `L 0 0 0`,
  so they expire on their own if the ESP32 stops.
- `I` lines that arrive more than 1.5 s after a `Q`, other than the first
  one, are taken as an RP2040 reboot. So is `T`'s `t` going backwards.
- Hex fields in `L` are sent in lower case; checksums in upper case.
