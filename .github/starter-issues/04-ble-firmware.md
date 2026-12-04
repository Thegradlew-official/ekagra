---
title: ESP32: stream samples over BLE
labels: help wanted,firmware
---
USB cables limit movement. Add a BLE mode to the firmware.

**Task**
- New sketch `firmware/esp32/neurobooster_ble` using NimBLE
- Notify characteristic with batches of int16 samples (for example 16 samples per packet)
- Document the service and characteristic UUIDs in `firmware/README.md`
