# Muon Panel firmware

Two programs, one for each processor on the readout board (design document
§4.7), and the contract between them:

| | Runs on | Does |
|---|---|---|
| [`rp2040/`](rp2040/) | RP2040 (C, Pico SDK) | everything time-critical or safety-related: samples the 43 channels through the 74HC165s (PIO), drives the LED grid, runs the HV loop with its limits and trips, reads both pressure sensors, sets the comparator threshold, timestamps hits |
| [`esp32c3/`](esp32c3/) | ESP32-C3-WROOM-02 (C++, Arduino core 3.x) | the slow logic: fill mode and the LED pressure gauge, the plateau scan, the density correction, health and the status light, Wi-Fi, the shared clock, ESP-NOW coincidences, the dashboard and the data stream |
| [`PROTOCOL.md`](PROTOCOL.md) | | the UART link between them: text lines with a checksum, 921 600 baud |

**Neither has run on hardware yet.** Both have host tests for their logic
(below). The RP2040 code has been syntax-checked against the Pico SDK's
headers but not built; the ESP32 code has been checked against stand-in
headers for the Arduino core, not the real core. Expect a first round of
fixes when the boards arrive.

## RP2040

Needs the [Pico SDK](https://github.com/raspberrypi/pico-sdk) (2.x, with
`PICO_SDK_PATH` set), CMake and the Arm GCC toolchain.

```sh
cd firmware/rp2040
cmake -B build -DPICO_BOARD=pico
cmake --build build -j
```

That writes `build/muon_rp2040.uf2`. To load it, hold the readout board's
BOOTSEL button while plugging in USB-C (or while pressing RESET): the
RP2040 shows up as a USB drive; copy the `.uf2` onto it. The board's 12 MHz
crystal and its W25Q128 flash work with the `pico` board settings.

Once running, its USB port is a console that takes the same commands as the
link (`V 0`, `Q`, `D 120`, ...) without checksums, and `help`, `stat`, `mon`
(echo the link traffic), `espreset` and `espflash`.

A computer's USB port gives 5 V, not 12 V: the logic runs from it, and the
firmware refuses HV (`PG`). That is the safe way to load and test firmware.

## ESP32-C3

Build with the Arduino IDE or `arduino-cli`, board "ESP32C3 Dev Module",
USB CDC On Boot **Disabled**, Core Debug Level **None**: the ESP32-C3's
UART0 belongs to the RP2040. Details in [`esp32c3/README.md`](esp32c3/README.md).

To flash it with no extra hardware, type `espflash` in the RP2040's console:
the RP2040 turns the HV off, starts the ESP32-C3 in its ROM download mode
and becomes a USB-to-UART bridge at 115 200 baud. Then run esptool on the
same port with `--before no_reset --after no_reset`, and press RESET when it
is done. The ESP32-C3's own USB pads (TP5, TP6) are the fallback.

First start: the unit opens a Wi-Fi network `MuonPanel-XXXX` (password
`muonpanel`) unless it finds another unit's, or one set from its dashboard
at http://192.168.4.1. A laptop can read the hits live with `nc <unit> 2323`.

## Host tests

Each side's pure logic builds and runs on a Mac or Linux with the system
compiler, no SDK needed:

```sh
make -C firmware/rp2040/test           # channel map, protocol, BME280 maths, HV loop and trips
sh firmware/esp32c3/test/run_tests.sh  # protocol, gas, scan, clock fit, coincidences, the state machine
```

## Before trusting it on a real unit

- Bring the HV up the first time on the bench, before potting, at no more
  than 2 kV (design document §11), and check each trip.
- Check the channel map: touching one strip's pads (HV off, before
  assembly) should fire that channel and light its column or row.
- Watch `T` on the console during the first scan: `hv` should follow `set`.
- Confirm the sync pulse: `S` lines once a second, one per pulse.
