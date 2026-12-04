# neurobooster (Python core)

Signal processing and neurofeedback scoring for single-channel EEG.

```bash
cd core
pip install -e ".[dev]"        # add ,serial for real hardware
neurobooster demo --state focused
neurobooster demo --state relaxed
neurobooster live --port /dev/ttyUSB0   # flash firmware/halo_usb first; COM3 on Windows
pytest
```

## Modules

| Module | What it does |
|---|---|
| `filters.py` | DC removal, 50/60 Hz notch, 1–40 Hz band-pass |
| `bands.py` | Welch PSD and delta/theta/alpha/beta/gamma band power |
| `metrics.py` | `focus_score()` → focus and relax scores (0–100) |
| `sources.py` | `SimulatedEEG` for development, `SerialSource` for `firmware/halo_usb` |
| `cli.py` | `neurobooster demo` / `neurobooster live` |

```python
from neurobooster import SimulatedEEG, focus_score

eeg = SimulatedEEG(fs=250, state="focused")
score = focus_score(eeg.read(2.0), fs=250)
print(score.focus, score.relax)
```

> Scores are heuristics for training and research, **not** medical measurements.
