# Architecture

```
 3 gel pads ─▶ BioAmp EXG Pill ─▶ ESP32-S3 (GPIO4, 250 Hz)
                                     │
                                     │  Wi-Fi AP "Ekagra-XXXX"
                                     │  HTTP :80  → student app page
                                     │  WebSocket :81 → raw samples every 40 ms
                                     ▼
                              phone / laptop browser
                     filters → FFT → bands → focus & calm scores
                         games, focus test, report card
```

## Stages

| Stage | What happens | Where |
|---|---|---|
| Sense | forehead (IN+), right mastoid (IN−), left mastoid (REF); the Pill amplifies the EEG | head → Pill |
| Digitise | 250 samples/s on GPIO4, 12-bit ADC, 4× averaged | `firmware/ekagra_wifi` |
| Stream | own Wi-Fi network, app at http://192.168.4.1, samples over WebSocket | `firmware/ekagra_wifi` |
| Analyse | filtering, FFT band powers, blink/jaw detection, focus and calm scores | `app/ekagra_app.html` |
| Play & report | Blink Glider, Focus Flight, 1- or 2-minute test, report card | `app/ekagra_app.html` |

## WebSocket packet

Binary, little-endian uint16 values:

```
[ seq, 0, 0, rssi, n, sample_1 ... sample_n ]
```

`seq` counts packets (to detect loss), `rssi` is the phone's signal in dBm (as int16),
samples are raw 12-bit ADC values (0–4095).

## Python core

[`core/`](../core) is an optional companion for offline work: recording, analysis and research
with NumPy/SciPy. It reads `firmware/ekagra_usb` over serial (`SerialSource`) and
`firmware/ekagra_wifi` over the WebSocket above (`EkagraWebSocket`, which counts gaps in `seq` as
`packets_lost`). The headset serves one viewer at a time: a new connection replaces the old one.

## Design rules

- Everything must also work without hardware (app demo mode, `SimulatedEEG` in Python).
- No cloud and no accounts: data stays on the student's device.
- Scores are relative and for motivation. Never present them as medical results.
