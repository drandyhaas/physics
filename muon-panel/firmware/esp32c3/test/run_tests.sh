#!/bin/sh
# Builds and runs the host tests for the ESP32-C3 firmware's pure logic.
# Needs only a C++17 compiler (the Mac's c++ will do). Runs them twice: for the full unit's grid and the Mini's
# (MUON_MINI).
set -e
cd "$(dirname "$0")"
SRC=../muon_esp
mkdir -p build
for V in "" "-DMUON_MINI"; do
${CXX:-c++} -std=c++17 -O2 -Wall -Wextra -Wshadow $V -I"$SRC" \
  "$SRC/proto.cpp" "$SRC/gas.cpp" "$SRC/scan.cpp" "$SRC/tsfit.cpp" "$SRC/coinc.cpp" "$SRC/controller.cpp" \
  test_main.cpp -o build/tests
echo "== ${V:-full unit (22 x 21)}"
./build/tests
done
