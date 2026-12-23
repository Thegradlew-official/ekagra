import numpy as np
import pytest

from ekagra import Calibration, SimulatedEEG, calibrate, focus_score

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
