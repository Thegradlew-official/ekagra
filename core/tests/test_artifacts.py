import numpy as np
import pytest

from ekagra.artifacts import detect_blinks
from ekagra.metrics import focus_score

FS = 250.0


def test_detect_blinks_returns_the_peak_of_each_artifact_group():
    x = np.zeros(1000)
    x[50] = 180.0
    x[200:203] = [110.0, 220.0, 120.0]
    x[400] = -160.0
    x[600] = 99.0

    assert detect_blinks(x, FS).tolist() == [50, 201, 400]
    assert detect_blinks(x, FS, threshold_uv=250.0).size == 0


def test_detect_blinks_accepts_an_empty_window():
    assert detect_blinks(np.array([]), FS).size == 0


def test_detect_blinks_rejects_invalid_signal_shapes_and_sample_rates():
    with pytest.raises(ValueError):
        detect_blinks(np.zeros((2, 10)), FS)
    with pytest.raises(ValueError):
        detect_blinks(np.zeros(10), 0)


def test_focus_score_can_reject_a_window_containing_a_blink():
    t = np.arange(int(4 * FS)) / FS
    x = 10.0 * np.sin(2 * np.pi * 20.0 * t)
    x[120] = 200.0

    assert focus_score(x, FS, reject_blinks=True) is None
    assert focus_score(x, FS, reject_blinks=True, blink_threshold_uv=250.0) is not None
    assert focus_score(x, FS, reject_blinks=False) is not None
