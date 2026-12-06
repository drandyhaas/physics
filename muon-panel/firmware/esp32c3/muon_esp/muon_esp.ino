// Muon Panel readout board, ESP32-C3 (ESP32-C3-WROOM-02, 4 MB).
//
// The RP2040 does the fast work (strips, HV, sensors) and talks to this
// chip over UART0 at 921600 (firmware/PROTOCOL.md). This side runs fill
// mode, the plateau scan, density-scaled HV, health and the status light,
// Wi-Fi and the sync pulse on IO4, ESP-NOW coincidences between units,
// and the dashboard.
//
// Build: Arduino ESP32 core 3.x, board "ESP32C3 Dev Module", USB CDC On
// Boot "Disabled", Core Debug Level "None". See ../README.md.
//
// Layout: the logic is plain C++ with host tests (proto, gas, scan, tsfit,
// coinc, controller; see ../test). The Arduino/IDF glue is app.cpp (main
// loop), net.cpp (Wi-Fi, ESP-NOW, sync pulse), web.cpp (HTTP and the TCP
// stream), store.cpp (NVS) and page.h (the dashboard).

#include "app.h"

void setup() { app::begin(); }

void loop() { app::loop(); }
