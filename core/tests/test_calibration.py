import csv
import json

import numpy as np
import pytest

from ekagra import (
    Calibration,
    SimulatedEEG,
    calibrate,
    focus_score,
    load_calibration,
    save_calibration,
)
from ekagra.cli import main

FS = 250.0


def record(state: str, seconds: float = 20.0, seed: int = 0) -> np.ndarray:
    return SimulatedEEG(fs=FS, state=state, seed=seed).read(seconds)


def test_default_calibration_matches_uncalibrated_score():
    x = record("neutral", 4.0)
    assert focus_score(x, FS) == focus_score(x, FS, calibration=Calibration())


def test_calibration_splits_the_two_states_around_50():
    cal = calibrate(record("relaxed", seed=1), record("focused", seed=2), FS)
    rest = focus_score(record("relaxed", 2.0, seed=3), FS, calibration=cal)
    task = focus_score(record("focused", 2.0, seed=4), FS, calibration=cal)
    assert rest.focus < 50 < task.focus
    assert task.relax < 50 < rest.relax


def test_midpoints_lie_between_the_two_states():
    relaxed, focused = record("relaxed", seed=1), record("focused", seed=2)
    cal = calibrate(relaxed, focused, FS)
    rest = focus_score(relaxed[:500], FS).engagement_index
    task = focus_score(focused[:500], FS).engagement_index
    assert rest < cal.engagement_midpoint < task


def test_calibration_shifts_scores_for_a_low_beta_person():
    # Someone whose EEG is alpha-heavy even when concentrating scores low on the
    # population curve; after calibrating, their focused state reads above 50.
    focused_for_them = record("neutral", seed=5)
    cal = calibrate(record("relaxed", seed=6), focused_for_them, FS)
    window = record("neutral", 2.0, seed=7)
    assert focus_score(window, FS).focus < 50 < focus_score(window, FS, calibration=cal).focus


def test_swapped_recordings_are_rejected():
    with pytest.raises(ValueError, match="swapped"):
        calibrate(record("focused"), record("relaxed"), FS)


def test_recording_shorter_than_a_window_is_rejected():
    with pytest.raises(ValueError, match="at least one 2 s window"):
        calibrate(record("relaxed", 1.0), record("focused"), FS)


@pytest.mark.parametrize("bad", [0.0, -1.0, float("nan"), float("inf")])
def test_calibration_rejects_bad_midpoints(bad):
    with pytest.raises(ValueError, match="positive finite"):
        Calibration(engagement_midpoint=bad)
    with pytest.raises(ValueError, match="positive finite"):
        Calibration(relax_midpoint=bad)


def test_calibration_round_trips_through_a_file(tmp_path):
    cal = calibrate(record("relaxed", seed=1), record("focused", seed=2), FS)
    path = tmp_path / "cal.json"
    save_calibration(cal, path)
    assert load_calibration(path) == cal
    assert json.loads(path.read_text())["format"] == "ekagra-calibration"


@pytest.mark.parametrize(
    "content, match",
    [
        ("not json", "not valid JSON"),
        ("[1, 2]", "not an Ekagra calibration"),
        ('{"engagement_midpoint": 1, "relax_midpoint": 1}', "not an Ekagra calibration"),
        ('{"format": "ekagra-calibration", "version": 99}', "version 99"),
        ('{"format": "ekagra-calibration", "version": 1, "relax_midpoint": 1}', "engagement_midpoint"),
        (
            '{"format": "ekagra-calibration", "version": 1, '
            '"engagement_midpoint": "0.5", "relax_midpoint": 1}',
            "engagement_midpoint",
        ),
        (
            '{"format": "ekagra-calibration", "version": 1, '
            '"engagement_midpoint": 0.5, "relax_midpoint": -1}',
            "positive finite",
        ),
    ],
)
def test_load_calibration_rejects_bad_files(tmp_path, content, match):
    path = tmp_path / "cal.json"
    path.write_text(content)
    with pytest.raises(ValueError, match=match):
        load_calibration(path)


def test_cli_uses_the_calibration_file(tmp_path, capsys):
    # A very high engagement midpoint pulls every focus score down to near 0.
    path = tmp_path / "cal.json"
    save_calibration(Calibration(engagement_midpoint=1e6), path)
    out = tmp_path / "s.csv"
    assert main(["demo", "--count", "2", "--calibration", str(path), "--csv", str(out)]) == 0
    with out.open(newline="") as f:
        assert all(float(r["focus"]) < 1 for r in csv.DictReader(f))


def test_cli_exits_cleanly_on_a_missing_or_bad_calibration_file(tmp_path, capsys):
    assert main(["demo", "--calibration", str(tmp_path / "nope.json")]) == 1
    assert "cannot read calibration file" in capsys.readouterr().err
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    assert main(["demo", "--calibration", str(bad)]) == 1
    assert "not an Ekagra calibration" in capsys.readouterr().err


def test_cli_calibrate_simulate_saves_a_usable_file(tmp_path, capsys):
    path = tmp_path / "me.json"
    assert main(["calibrate", "--simulate", "--seconds", "10", "--out", str(path)]) == 0
    out = capsys.readouterr().out
    assert "1/2 relax" in out and "2/2 focus" in out and "--calibration" in out
    cal = load_calibration(path)
    relaxed = focus_score(SimulatedEEG(250, "relaxed", seed=7).read(2.0), 250, calibration=cal)
    focused = focus_score(SimulatedEEG(250, "focused", seed=7).read(2.0), 250, calibration=cal)
    assert relaxed.focus < 50 < focused.focus


class _ScriptedSource:
    """Returns relaxed EEG first, then focused EEG, like a person following the prompts."""

    def __init__(self, seconds_per_state: float, fs: float = 250.0):
        self.fs = fs
        self._left = seconds_per_state
        self._relaxed = SimulatedEEG(fs, "relaxed", seed=3)
        self._focused = SimulatedEEG(fs, "focused", seed=4)
        self.closed = False
        self.discarded = 0

    def discard_pending(self):
        self.discarded += 1

    def read(self, seconds):
        src = self._relaxed if self._left > 1e-9 else self._focused
        self._left -= seconds
        return src.read(seconds)

    def close(self):
        self.closed = True


def test_cli_calibrate_reads_both_phases_from_one_headset(tmp_path, monkeypatch, capsys):
    import ekagra.cli as cli

    fake = _ScriptedSource(seconds_per_state=10)
    monkeypatch.setattr(cli, "EkagraWebSocket", lambda *a, **k: fake)
    path = tmp_path / "me.json"
    assert main(["calibrate", "--ws", "--seconds", "10", "--out", str(path)]) == 0
    assert fake.closed
    assert fake.discarded == 2  # stale samples dropped before each phase
    assert load_calibration(path).engagement_midpoint > 0


def test_cli_calibrate_reports_swapped_states_and_saves_nothing(tmp_path, monkeypatch, capsys):
    import ekagra.cli as cli

    fake = _ScriptedSource(seconds_per_state=10)
    fake._relaxed, fake._focused = fake._focused, fake._relaxed  # person did it backwards
    monkeypatch.setattr(cli, "EkagraWebSocket", lambda *a, **k: fake)
    path = tmp_path / "me.json"
    assert main(["calibrate", "--ws", "--seconds", "10", "--out", str(path)]) == 1
    assert "calibration failed" in capsys.readouterr().err
    assert not path.exists() and fake.closed


def test_cli_calibrate_checks_options_before_recording(tmp_path, capsys):
    assert main(["calibrate", "--simulate", "--out", str(tmp_path / "no" / "such" / "me.json")]) == 1
    assert "no folder" in capsys.readouterr().err
    with pytest.raises(SystemExit) as e:
        main(["calibrate", "--simulate", "--seconds", "1", "--out", str(tmp_path / "me.json")])
    assert e.value.code == 2
    assert "--seconds must be at least one --window" in capsys.readouterr().err


def test_cli_calibrate_simulate_ctrl_c_cancels_without_saving(tmp_path, monkeypatch, capsys):
    import ekagra.cli as cli

    def interrupt(*a, **k):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli.SimulatedEEG, "read", interrupt)
    path = tmp_path / "me.json"
    assert main(["calibrate", "--simulate", "--seconds", "10", "--out", str(path)]) == 1
    assert "cancelled, nothing saved" in capsys.readouterr().err
    assert not path.exists()
