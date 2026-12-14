# Muon Panel readout board: RP2040 firmware (Pico SDK 2.x).
#   export PICO_SDK_PATH=/path/to/pico-sdk          (and PICO_TOOLCHAIN_PATH, if arm-none-eabi-gcc isn't on PATH)
#   cmake -B build -DPICO_BOARD=pico && cmake --build build -j
# then hold BOOTSEL (SW1) while plugging in USB and copy build/muon_rp2040.uf2 to the RPI-RP2 drive.
cmake_minimum_required(VERSION 3.13)

include($ENV{PICO_SDK_PATH}/external/pico_sdk_import.cmake)

project(muon_rp2040 C CXX ASM)
set(CMAKE_C_STANDARD 11)
pico_sdk_init()

add_executable(muon_rp2040
    src/main.c
    src/sampler.c
    src/evbuild.c
    src/leds.c
    src/ledpat.c
    src/sensors.c
    src/chanmap.c
    src/proto.c
    src/hvctl.c
    src/link.c
    src/linkport.c
)
target_compile_options(muon_rp2040 PRIVATE -Wall -Wextra)
# The Muon Panel Mini's readout board (8 x 8 strips): cmake -DMUON_MINI=ON, which writes muon_rp2040_mini.uf2.
option(MUON_MINI "Build for the Muon Panel Mini's readout board (8 x 8 strips)" OFF)
if(MUON_MINI)
    target_compile_definitions(muon_rp2040 PRIVATE MUON_MINI=1)
    set_target_properties(muon_rp2040 PROPERTIES OUTPUT_NAME muon_rp2040_mini)
endif()
# The crystal is not the Pico's ABM8-272-T3: give it longer to start (SDK note for 3rd-party crystals).
target_compile_definitions(muon_rp2040 PRIVATE PICO_XOSC_STARTUP_DELAY_MULTIPLIER=64)

pico_generate_pio_header(muon_rp2040 ${CMAKE_CURRENT_LIST_DIR}/src/sr165.pio)
pico_generate_pio_header(muon_rp2040 ${CMAKE_CURRENT_LIST_DIR}/src/link.pio)

target_link_libraries(muon_rp2040
    pico_stdlib
    pico_multicore
    pico_unique_id
    pico_util
    hardware_pio
    hardware_dma
    hardware_pwm
    hardware_adc
    hardware_i2c
    hardware_uart
    hardware_watchdog
    hardware_sync
)

# USB is the console; UART0 belongs to the ESP32-C3 link, so stdio must stay off it.
pico_enable_stdio_usb(muon_rp2040 1)
pico_enable_stdio_uart(muon_rp2040 0)

pico_add_extra_outputs(muon_rp2040)
