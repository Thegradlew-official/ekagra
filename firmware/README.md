# Firmware

## `esp32/neurobooster_stream`

Samples one EEG channel at 256 Hz and streams it over USB serial (115200 baud).

### Flash it

1. Install the [Arduino IDE](https://www.arduino.cc/en/software) and the **esp32** board package (Espressif).
2. Open `esp32/neurobooster_stream/neurobooster_stream.ino`.
3. Board: **ESP32 Dev Module**. Pick your port and upload.
4. Run the Python side: `neurobooster live --port <your-port>`.

Or with `arduino-cli`:

```bash
arduino-cli core install esp32:esp32
arduino-cli compile --fqbn esp32:esp32:esp32 firmware/esp32/neurobooster_stream
arduino-cli upload  --fqbn esp32:esp32:esp32 -p /dev/ttyUSB0 firmware/esp32/neurobooster_stream
```

### Reference hardware

| Part | Notes |
|---|---|
| ESP32 DevKit v1 | any ESP32 with ADC1 pins |
| BioAmp EXG Pill | single-channel bio-amplifier, 0–3.3 V out |
| Electrodes | gel or gold-cup, forehead + earlobe reference |

### Safety

Run on battery or a laptop that is **unplugged from mains** while electrodes are worn.
This is a hobby and research project, not a medical device.

### Planned

- BLE streaming (see issues labelled `firmware`)
- Hardware timer sampling instead of `micros()` polling
- On-device band power with ESP-DSP
