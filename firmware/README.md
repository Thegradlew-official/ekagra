# Firmware (ESP32-S3)

| Sketch | Use |
|---|---|
| [`ekagra_wifi/`](ekagra_wifi) | **Main firmware.** Wi-Fi access point + the whole student app + WebSocket stream. Upload this one. |
| [`ekagra_usb/`](ekagra_usb) | Bench testing over a USB cable. Prints one sample per line; pair it with [`app/usb_dashboard.html`](../app/usb_dashboard.html) or `ekagra live`. |
| [`ekagra_test/`](ekagra_test) | First bench and pad-placement test: link stats, 4 signal lights, blink / jaw / eyes-closed tests. |
| [`legacy/ekagra_wifi_previous/`](legacy/ekagra_wifi_previous) | Older Wi-Fi dashboard, kept for reference. |

None of them need extra libraries.

## Wiring

```
BioAmp EXG Pill            ESP32-S3-DevKitC-1
  VCC  ------------------  3V3      (not 5V: the output must stay inside the ADC range)
  GND  ------------------  GND
  OUT  ------------------  GPIO4    (ADC1, still works while Wi-Fi is on)

Pill input                 Pad on the head                         Snap cap
  IN+  ------------------  forehead, centre, ~2 cm above brows     red
  IN-  ------------------  right mastoid (bone behind R ear)       yellow
  REF  ------------------  left mastoid  (bone behind L ear)       white
```

`ekagra_test` also uses a START button (GPIO6 to GND, internal pull-up) and an optional battery
divider on GPIO5 (18650+ → 100k → GPIO5 → 100k → GND).

## Arduino IDE setup

1. Boards Manager: install **esp32 by Espressif Systems** version **3.3.x** (tested with 3.3.7).
   Core 4.x drops the `mbedtls/sha1.h` header that `ekagra_wifi` and `ekagra_test` use, so they will not build there yet.
2. Open the sketch, e.g. `ekagra_wifi/ekagra_wifi.ino`.
3. Tools:
   - Board: **ESP32S3 Dev Module**
   - USB CDC On Boot: **Disabled** on the COM/UART port, **Enabled** on the USB/OTG port
   - Flash size: match your module (N8 = 8 MB, N16 = 16 MB). PSRAM is not needed.
4. Upload. If it will not start, hold **BOOT**, tap **RST**, release BOOT. Close the Serial Monitor first.
5. Serial Monitor at 115200 baud, press RST. It prints the Wi-Fi name and address.

Command line:

```bash
arduino-cli core install esp32:esp32@3.3.7
arduino-cli compile --fqbn esp32:esp32:esp32s3 firmware/ekagra_wifi
arduino-cli upload  --fqbn esp32:esp32:esp32s3 -p COM7 firmware/ekagra_wifi
```

## Using `ekagra_wifi`

1. Power the headset from the power bank.
2. On the phone, join **Ekagra-XXXX** (password `ekagra123`).
   `XXXX` is the last 4 hex digits of the board's MAC address and is printed on the Serial Monitor.
   Write it on a sticker on each headset so students pick the right one.
   Set `UNIQUE_SSID = false` to get the plain name `Ekagra`.
3. Open **http://192.168.4.1**.

The LED blinks blue while waiting and turns green when a phone is connected. One phone per headset:
a second phone takes over the connection.

### What the firmware does

| Part | Detail |
|---|---|
| `samplerTask` (core 1) | every 4 ms (250 Hz): 4 ADC reads averaged into a 1024-sample ring buffer |
| HTTP, port 80 | `GET /` returns the app page (`PAGE` string) with `Cache-Control: no-store` |
| WebSocket, port 81 | tiny built-in server (SHA-1 + Base64 handshake from mbedtls) |
| `sendSamples()` | every 40 ms: binary packet of uint16 `[seq, 0, 0, rssi, n, n samples...]` |

### Editing the app

The page inside `ekagra_wifi.ino` is generated from [`app/ekagra_app.html`](../app/ekagra_app.html).
Edit the HTML, then run:

```bash
python tools/embed_app.py
```

CI fails if the two are out of sync.

## Mains frequency

The app filters 50 Hz and 100 Hz (India). For 60 Hz countries change the notch filters in
`app/ekagra_app.html` to 60/120 Hz and re-embed.

## Safety

While pads are on a person, run **only from the power bank**. Never connect a worn headset to a
mains-powered or charging computer. Take the pads off before plugging in to upload.
This is a learning game and prototype, not a medical device.
