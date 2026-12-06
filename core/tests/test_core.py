import numpy as np
import pytest

from ekagra import SimulatedEEG, band_powers, focus_score, relative_band_powers
from ekagra.cli import main
from ekagra.filters import bandpass, clean

FS = 250.0


def sine(freq: float, seconds: float = 4.0, amp: float = 10.0) -> np.ndarray:
    t = np.arange(int(seconds * FS)) / FS
    return amp * np.sin(2 * np.pi * freq * t)


def test_alpha_sine_lands_in_alpha_band():
    p = relative_band_powers(sine(10.0), FS)
    assert max(p, key=p.get) == "alpha"
    assert p["alpha"] > 0.9


def test_beta_sine_lands_in_beta_band():
    p = band_powers(sine(20.0), FS)
    assert max(p, key=p.get) == "beta"


def test_bandpass_removes_dc_and_high_freq():
    x = sine(10.0) + 100.0 + sine(100.0)
    y = bandpass(x, FS, 1, 40)
    assert abs(np.mean(y)) < 1.0
    p = band_powers(y, FS, {"alpha": (8, 13), "high": (90, 110)})
    assert p["high"] < 0.01 * p["alpha"]


def test_bandpass_rejects_cutoff_above_nyquist():
    with pytest.raises(ValueError):
        bandpass(sine(10.0), FS, 1, 200)


def test_clean_removes_mains():
    y = clean(sine(10.0) + sine(50.0, amp=20.0), FS, mains_hz=50.0)
    p = band_powers(y, FS, {"alpha": (8, 13), "mains": (48, 52)})
    assert p["mains"] < 0.05 * p["alpha"]


def test_focused_scores_higher_than_relaxed():
    focused = focus_score(SimulatedEEG(FS, "focused", seed=1).read(4), FS)
    relaxed = focus_score(SimulatedEEG(FS, "relaxed", seed=1).read(4), FS)
    assert focused.focus > relaxed.focus
    assert relaxed.relax > focused.relax
    assert 0 <= focused.focus <= 100 and 0 <= relaxed.relax <= 100


def test_simulator_rejects_unknown_state():
    with pytest.raises(ValueError):
        SimulatedEEG(state="sleepy")


def test_cli_demo_runs(capsys):
    assert main(["demo", "--count", "2"]) == 0
    out = capsys.readouterr().out
    assert out.count("focus") == 2


def test_cli_demo_writes_csv(tmp_path):
    import csv

    from ekagra.cli import CSV_FIELDS

    out = tmp_path / "session.csv"
    assert main(["demo", "--count", "3", "--window", "2", "--csv", str(out)]) == 0
    with out.open(newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == CSV_FIELDS
        rows = list(reader)
    assert [int(r["window"]) for r in rows] == [0, 1, 2]
    assert [float(r["t_start_s"]) for r in rows] == [0.0, 2.0, 4.0]
    for r in rows:
        assert 0 <= float(r["focus"]) <= 100
        assert 0 <= float(r["relax"]) <= 100
        assert float(r["beta"]) > 0
