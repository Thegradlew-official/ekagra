<div align="center">

# 🧠 Ekagra

[हिन्दी में पढ़ें](docs/hi/README.md)

**An open-source, 3D-printed EEG headset and focus-training game for school students.**

ESP32-S3 + BioAmp EXG Pill · streams over its own Wi-Fi · the app runs in any phone browser · no install, no internet, no cloud

**[🌐 Website](https://thegradlew-official.github.io/ekagra/) · [▶ Try the app (demo)](https://thegradlew-official.github.io/ekagra/app/) · [🧊 3D model](https://thegradlew-official.github.io/ekagra/viewer/)**

[![CI](https://github.com/Thegradlew-official/ekagra/actions/workflows/ci.yml/badge.svg)](https://github.com/Thegradlew-official/ekagra/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![Good first issues](https://img.shields.io/github/issues/Thegradlew-official/ekagra/good%20first%20issue?label=good%20first%20issues)](https://github.com/Thegradlew-official/ekagra/labels/good%20first%20issue)

<img src="docs/images/v3-02-front.png" width="48%"> <img src="docs/images/app-report-test.png" width="30%">

</div>

---

## What is it?

**Ekagra** helps students understand and train their attention with short brain games.

1. Three stick-on gel pads read one channel of EEG (forehead + behind each ear).
2. A BioAmp EXG Pill amplifies it and an ESP32-S3 samples it 250 times a second.
3. The ESP32 creates a Wi-Fi network and serves the app to a phone.
4. The phone filters the signal, measures brain-wave bands and turns them into a **focus score**
   compared with the student's own relaxed baseline.
5. The student plays **Blink Glider** or **Focus Flight** for 1–2 minutes and gets a **report card**.

## Repo layout

| Folder | What's inside |
|---|---|
| [`firmware/`](firmware) | ESP32-S3 sketches: main Wi-Fi firmware, USB bench version, placement tests |
| [`app/`](app) | The student app (single HTML file) and a USB bench dashboard |
| [`hardware/`](hardware) | 11 printable STL parts, parametric Blender CAD, 3D viewer, bill of materials |
| [`docs/`](docs) | 16-page handbook (PDF), architecture, images |
| [`core/`](core) | Optional Python toolkit for recording and offline analysis |
| [`tools/`](tools) | Helper scripts (e.g. embed the app into the firmware) |

## Quick start

**Try the app without hardware:** open [`app/ekagra_app.html`](app/ekagra_app.html) in a browser and tap **Demo mode**.

**Build a headset:**

1. Print the parts in [`hardware/stl/`](hardware/stl) (PETG, no supports, ~150 g).
2. Wire the Pill to the ESP32-S3: VCC → 3V3, GND → GND, OUT → GPIO4.
3. Upload [`firmware/ekagra_wifi/ekagra_wifi.ino`](firmware/ekagra_wifi) from Arduino IDE (board: **ESP32S3 Dev Module**).
4. Power it from the power bank, join Wi-Fi **Ekagra-XXXX** (password `ekagra123`) and open **http://192.168.4.1**.

Full instructions: [the handbook](docs/handbook/Ekagra_Handbook.pdf).

**Python toolkit:**

```bash
cd core && pip install -e ".[dev]"
ekagra demo --state focused
```

## How the focus score works

Filter (1–45 Hz, 50/100 Hz notch) → 256-point FFT every 250 ms → band powers →
focus index log(β / (θ + α)) → compared with the student's own baseline → 0–100, where 50 is
their normal. Blinks, jaw clenches and noisy windows are left out.
Details in [app/README.md](app/README.md).

## Contributing

Firmware, web, Python, 3D design, testing with real students, translations: all welcome.

1. Read [CONTRIBUTING.md](CONTRIBUTING.md)
2. Pick a [`good first issue`](https://github.com/Thegradlew-official/ekagra/labels/good%20first%20issue)
3. Say hi in [Discussions](https://github.com/Thegradlew-official/ekagra/discussions)

See the [ROADMAP](ROADMAP.md).

## Safety

- Run the headset **only from the power bank** while pads are on someone. Never connect a worn headset to a mains-powered or charging computer.
- Use fresh gel pads for each person; stop if the skin gets irritated.
- This is a learning game and prototype, **not a medical device**. Scores are relative and for motivation only.

## License

[MIT](LICENSE) © TheGradleW · [thegradlew.com](https://thegradlew.com)
