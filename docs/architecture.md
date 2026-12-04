# Architecture

```
 ┌─────────────────┐   USB serial / BLE   ┌──────────────────────┐   WebSocket   ┌──────────────┐
 │  EEG headband   │ ───────────────────▶ │  neurobooster core   │ ────────────▶ │  App (Flutter)│
 │  ESP32 + EXG    │   raw samples 256 Hz │  filter → bands →    │  scores JSON  │  sessions,    │
 │  firmware/      │                      │  focus/relax scores  │               │  games, stats │
 └─────────────────┘                      │  core/               │               │  app/         │
                                          └──────────────────────┘               └──────────────┘
```

## Data flow

1. **Firmware** samples the ADC at a fixed rate and prints one centred integer per line.
2. **Core** reads windows (default 2 s), then:
   - removes DC, applies a 50/60 Hz notch and a 1–40 Hz band-pass (`filters.py`)
   - estimates band power with Welch's method (`bands.py`)
   - computes the engagement index `beta / (alpha + theta)` and `alpha / beta`,
     mapped to 0–100 scores (`metrics.py`)
3. **App** (planned) shows the scores and runs training sessions.

## Design rules

- The core must run without hardware (`SimulatedEEG`) so anyone can contribute.
- Keep the core small: NumPy + SciPy only. Extras go behind optional dependencies.
- Scores are heuristics. Never present them as medical results.
