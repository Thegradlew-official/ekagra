# ekagra (Python core)

Signal processing and neurofeedback scoring for single-channel EEG.

```bash
cd core
pip install -e ".[dev]"        # add ,serial (USB) or ,wifi for real hardware
ekagra demo --state focused
ekagra demo --state relaxed
ekagra demo --count 30 --csv session.csv   # save scores + band powers per window
ekagra summary session.csv                 # windows, no-signal count, mean/min/max focus and relax, longest run
ekagra demo --mains 60                     # US mains; --mains 0 turns the notch off
ekagra live --port /dev/ttyUSB0   # flash firmware/ekagra_usb first; COM3 on Windows
                                  # exits with a hint if no samples arrive for 5 s (--max-silence)
                                  # prints "no signal" for flat windows (electrode off) instead of 0/0
ekagra live --ws                  # firmware/ekagra_wifi: join its Ekagra-XXXX Wi-Fi first (needs ,wifi)
                                  # same as --ws ws://192.168.4.1:81; warns if Wi-Fi packets were lost
pytest
```

## Modules

| Module | What it does |
|---|---|
| `filters.py` | DC removal, 50/60 Hz notch, 1–40 Hz band-pass |
| `bands.py` | Welch PSD and delta/theta/alpha/beta/gamma band power |
| `metrics.py` | `focus_score()` → focus and relax scores (0–100) |
| `calibration.py` | `calibrate()` → personal midpoints from a relaxed and a focused recording |
| `sources.py` | `SimulatedEEG` for development, `SerialSource` for `firmware/ekagra_usb`, `EkagraWebSocket` for `firmware/ekagra_wifi` |
| `report.py` | `summarize_csv()` → session summary of a `--csv` file |
| `packets.py` | Decodes the Wi-Fi packets and counts lost ones |
| `cli.py` | `ekagra demo` / `ekagra live --port` or `--ws`, optional `--csv FILE` logging, `ekagra calibrate`, `ekagra summary` |

```python
from ekagra import SimulatedEEG, focus_score

eeg = SimulatedEEG(fs=250, state="focused")
score = focus_score(eeg.read(2.0), fs=250)
print(score.focus, score.relax)
```

Reading a headset over Wi-Fi (join its `Ekagra-XXXX` network and close the phone app first,
because the headset streams to one viewer at a time):

```python
from ekagra import EkagraWebSocket, focus_score

headset = EkagraWebSocket()  # ws://192.168.4.1:81
score = focus_score(headset.read(2.0), fs=headset.fs)
print(score.focus, score.relax, "lost packets:", headset.packets_lost)
headset.close()
```

Every source also works in a `with` block, which closes the port or connection even after an
error or Ctrl+C, and `stream(window_s)` yields one window after another:

```python
with EkagraWebSocket() as headset:  # or SerialSource("COM3"), SimulatedEEG()
    for window in headset.stream(2.0):
        print(focus_score(window, fs=headset.fs).focus)
```

Calibrating for one person (about 60 s calm with eyes open, then 60 s of mental arithmetic):

```python
from ekagra import calibrate, focus_score, load_calibration, save_calibration

cal = calibrate(relaxed=headset.read(60), focused=headset.read(60), fs=headset.fs)
score = focus_score(headset.read(2.0), fs=headset.fs, calibration=cal)

save_calibration(cal, "asha.json")
cal = load_calibration("asha.json")  # next session: no need to recalibrate
```

Or record and save it from the command line, then score with it:

```bash
ekagra calibrate --ws --out asha.json        # 60 s relaxed, then 60 s mental arithmetic
ekagra calibrate --simulate --out try.json   # try it without a headset
ekagra live --ws --calibration asha.json
```

> Scores are heuristics for training and research, **not** medical measurements.
