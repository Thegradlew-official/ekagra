<div align="center">

# 🧠 NeuroBooster

**Open-source AI + IoT neurofeedback: a low-cost EEG headband, a Python brain-signal engine, and an app that trains focus and calm.**

[![CI](https://github.com/Thegradlew-official/neurobooster/actions/workflows/ci.yml/badge.svg)](https://github.com/Thegradlew-official/neurobooster/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![Good first issues](https://img.shields.io/github/issues/Thegradlew-official/neurobooster/good%20first%20issue?label=good%20first%20issues)](https://github.com/Thegradlew-official/neurobooster/labels/good%20first%20issue)

</div>

---

## Why

Commercial neurofeedback headsets cost a lot and lock your brain data into closed apps.
NeuroBooster aims to give students, makers and researchers an **open stack they can build for
about ₹2,500** and fully understand: from the electrode to the score on the screen.

## What's inside

| Folder | What | Status |
|---|---|---|
| [`core/`](core) | Python engine: filtering, band power, focus/relax scores, CLI | ✅ working |
| [`firmware/`](firmware) | ESP32 firmware that streams EEG over USB serial | ✅ working |
| [`app/`](app) | Flutter app for training sessions and brain games | 🛠 looking for contributors |
| [`docs/`](docs) | Architecture and guides | 📝 growing |

## Try it in 30 seconds (no hardware needed)

```bash
git clone https://github.com/Thegradlew-official/neurobooster
cd neurobooster/core
pip install -e ".[dev]"
neurobooster demo --state focused
neurobooster demo --state relaxed
```

```
focus  87.5 [##########################----]  relax   6.9 [##----------------------------]
```

With a headband connected: `pip install -e ".[serial]"` then `neurobooster live --port COM3`.

## How it works

```
EEG headband (ESP32) ──serial/BLE──▶ core: filter → band power → scores ──▶ app
```

Read more in [docs/architecture.md](docs/architecture.md).

## Contributing

We'd love your help, whether you write Python, Flutter, C++, design PCBs, or just want to improve docs.

1. Read [CONTRIBUTING.md](CONTRIBUTING.md)
2. Pick an issue labelled [`good first issue`](https://github.com/Thegradlew-official/neurobooster/labels/good%20first%20issue)
3. Say hi in [Discussions](https://github.com/Thegradlew-official/neurobooster/discussions)

See the [ROADMAP](ROADMAP.md) for where we're heading.

## Disclaimer

NeuroBooster is a research and education project. It is **not a medical device** and must not be
used to diagnose or treat any condition.

## License

[MIT](LICENSE) © TheGradleW. Maintained by [TheGradleW](https://thegradlew.com).
