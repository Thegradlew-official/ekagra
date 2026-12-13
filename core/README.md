# ekagra (Python core)

Signal processing and neurofeedback scoring for single-channel EEG.

```bash
cd core
pip install -e ".[dev]"        # add ,serial for real hardware
ekagra demo --state focused
ekagra demo --state relaxed
ekagra demo --count 30 --csv session.csv   # save scores + band powers per window
ekagra demo --mains 60                     # US mains; --mains 0 turns the notch off
ekagra live --port /dev/ttyUSB0   # flash firmware/ekagra_usb first; COM3 on Windows
                                  # exits with a hint if no samples arrive for 5 s (--max-silence)
                                  # prints "no signal" for flat windows (electrode off) instead of 0/0
pytest
```

## Modules

| Module | What it does |
|---|---|
| `filters.py` | DC removal, 50/60 Hz notch, 1–40 Hz band-pass |
| `bands.py` | Welch PSD and delta/theta/alpha/beta/gamma band power |
| `metrics.py` | `focus_score()` → focus and relax scores (0–100) |
| `sources.py` | `SimulatedEEG` for development, `SerialSource` for `firmware/ekagra_usb` |
| `cli.py` | `ekagra demo` / `ekagra live`, optional `--csv FILE` logging |

```python
from ekagra import SimulatedEEG, focus_score

eeg = SimulatedEEG(fs=250, state="focused")
score = focus_score(eeg.read(2.0), fs=250)
print(score.focus, score.relax)
```

> Scores are heuristics for training and research, **not** medical measurements.
