# Muon Panel firmware

Two programs, one for each processor on the readout board (design document
§4.7), and the contract between them:

| | Runs on | Does |
|---|---|---|
| [`rp2040/`](rp2040/) | RP2040 (C, Pico SDK) | everything time-critical or safety-related: samples the 43 channels (16 on the Mini) through the 74LV165As (PIO), drives the LED grid, runs the HV loop with its limits and trips, reads both pressure sensors, sets the comparator threshold, timestamps hits; and the wired chain to the panels before and after it (RS-485 on the USB-C cables' D+/D-, its clock and its relaying) |
| [`esp32c3/`](esp32c3/) | ESP32-C3-WROOM-02 (C++, Arduino core 3.x or 4.0) | the slow logic: fill mode and the LED pressure gauge, the plateau scan, the density correction, health and the status light, Wi-Fi, the shared clock, coincidences over ESP-NOW or the chain, the dashboard and the data stream |
| [`PROTOCOL.md`](PROTOCOL.md) | | the UART link between them (text lines with a checksum, 921 600 baud), and the chain between panels |

**Neither has run on hardware yet.** Both build with the real toolchains
with no warnings (the RP2040's with `-Wall -Wextra`, the ESP32's with
arduino-cli's `--warnings all`), and both have host tests for their logic
(below). Expect a first round of fixes when the boards arrive.

## Tools

What these builds were checked with, on a Mac (Apple silicon); any recent
versions of the same should do:

| Tool | Version | Get it |
|---|---|---|
| CMake, Ninja | 3.x, 1.13 | `brew install cmake ninja` |
| Arm GNU Toolchain (`arm-none-eabi-gcc`) | 15.3.Rel2 | the tarball from [developer.arm.com](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads), unpacked anywhere (the Homebrew cask `gcc-arm-embedded` is the same, as a `.pkg` that needs an admin password) |
| Pico SDK | 2.3.1 | `git clone -b 2.3.1 https://github.com/raspberrypi/pico-sdk` then `git submodule update --init lib/tinyusb` inside it |
| picotool | 2.3.1 (match the SDK) | `brew install picotool`; without it the SDK fetches and builds one |
| arduino-cli | 1.6 | `brew install arduino-cli` |
| ESP32 Arduino core | 3.3.13 or 4.0.0 | `arduino-cli core install esp32:esp32` with Espressif's board index (esp32c3/README.md) |

The host tests need only the system's C and C++ compilers.

## RP2040

```sh
cd firmware/rp2040
export PICO_SDK_PATH=/path/to/pico-sdk
export PICO_TOOLCHAIN_PATH=/path/to/arm-gnu-toolchain-15.3.rel2-darwin-arm64-arm-none-eabi   # if arm-none-eabi-gcc is not on PATH
cmake -B build -G Ninja -DPICO_BOARD=pico
cmake --build build
```

That writes `build/muon_rp2040.uf2`. To load it, hold the readout board's
BOOTSEL button while plugging in USB-C (or while pressing RESET): the
RP2040 shows up as a USB drive; copy the `.uf2` onto it. The board's 12 MHz
crystal and its W25Q128 flash work with the `pico` board settings.

Once running, its USB port is a console that takes the same commands as the
link (`V 0`, `Q`, `D 120`, ...) without checksums, and `help`, `stat`,
`chain` (the panel's place in a chain, its input's voltage and current,
the 5.2 V rail, its clock fit and the link's counters), `mon` (echo the link traffic), `espreset` and `espflash`. Only
the head of a chain is on USB: a panel with another panel on its IN port
takes itself off USB, since the cable's D+/D- then carries the chain.

The board runs from USB's 5 V, boosted to a steady 5.2 V, so a computer's
USB port powers all of it, the 12 V boost for the HV board included. The
ESP32-C3 keeps the HV off until the gap has been filled (fill mode). The
console's `V` command sets it directly, so keep that for the bench test in
the design document (§11).

**Chains.** A cable from one panel's OUT port (J3) to the next one's IN
(J1) passes power on and joins the two RP2040s (PROTOCOL.md "The chain").
Each panel boosts whatever reaches it to 5.2 V for itself and its OUT port,
so each hop starts afresh: one 3 A charger runs four panels (design doc
§2.12). Each RP2040 reads its input's current and voltage from the INA226
(the `vin` and `iin` fields of `T`) and the 5.2 V rail on GP29 (`v5`); every
panel's dashboard lists the chain's inputs and warns below 4.0 V, above
2.7 A, or when the 5.2 V rail sags. More panels than that make several
chains, each with its own charger; chains find each other over Wi-Fi, as
single units do.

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
make -C firmware/rp2040/test           # channel map, protocol, LPS22HH and INA226 maths, HV loop and trips, LED patterns, the chain link
sh firmware/esp32c3/test/run_tests.sh  # protocol, gas, scan, clock fit, coincidences, the state machine
```

Each runs its tests twice, built for the full unit's grid and for the Mini's.

## The Muon Panel Mini

The Mini (`../muon-panel-mini.md`) runs the same two programs. Its readout board is the full one with
an 8 × 8 strip grid instead of 22 × 21, so each program is built with `MUON_MINI` defined; every number
that depends on the grid (channels, shift-register and LED-chain lengths, masks, the fill gauge's scale
and the alarm pattern, the dashboard's maps) follows from the grid in `rp2040/src/board.h` and
`esp32c3/muon_esp/config.h`:

- RP2040: `cmake -B build -G Ninja -DPICO_BOARD=pico -DMUON_MINI=ON`, which writes `build/muon_rp2040_mini.uf2`.
- ESP32-C3: uncomment `#define MUON_MINI` at the top of `config.h` (Arduino IDE), or add
  `--build-property "compiler.cpp.extra_flags=-DMUON_MINI"` to the `arduino-cli compile` line.

The RP2040 says its grid in its `I` line; an ESP32 built for the other grid stops with fault `GR`
rather than show wrong maps.

## Before trusting it on a real unit

- Bring the HV up the first time on the bench, before potting, at no more
  than 4 kV (design document §11; the HV board's oscillator starts near
  3.3 kV, so nothing much happens below that), and check each trip. With V_MON or
  I_MON lifted from the header, `V` must be refused with fault `MN`.
- Calibrate the HV reading: measure the +3V3 rail and set the dashboard's HV
  calibration to its voltage / 3.300 (the ADC's reference is that rail).
- Check the status light's colours (blue blinking at start-up). If they are
  wrong, swap `PIN_STAT_R`/`G`/`B` in `rp2040/src/board.h`.
- Check the channel map: touching one strip's pads (HV off, before
  assembly) should fire that channel and light its column or row.
- After the first scan, let it run a few minutes: the dashboard's X and Y
  histograms should be about level, and the health list should say all
  43 strips fire (16 on the Mini).
- Watch `T` on the console during the first scan: `hv` should follow `set`.
- Confirm the sync pulse: `S` lines once a second, one per pulse.
- Chain two panels: the head's `chain` shows 2 panels, the other's dashboard
  shows "chain: panel 2 of 2" and its clock synced within ~2 s. Compare each
  panel's input reading with a meter on J1 and an ammeter in its cable, and
  check the 5.2 V rail holds with four chained and the HV on at all of them. Stack the
  two and check the dashboard's time-difference histogram: muons through
  both should sit within one snapshot (~6 µs) of zero.
