"""Per-person calibration of the focus and relax scores.

Everyone's EEG is different, so the fixed midpoints in `metrics` score some people
as always focused and others as never. `calibrate` takes two short recordings from
one person, one relaxed (eyes open, calm) and one focused (mental arithmetic), and
places each midpoint halfway between them on a log scale (their geometric mean).
Their relaxed state then scores below 50 focus and their focused state above it.

`save_calibration` and `load_calibration` keep the result in a small JSON file, so
a person calibrates once and reuses it (`ekagra live --calibration FILE`).
"""

from __future__ import annotations

import json
import math
import os

import numpy as np

from ekagra.bands import as_single_channel
from ekagra.metrics import Calibration, focus_score

_EPS = 1e-12


def _median_ratios(x: np.ndarray, fs: float, window_s: float, mains_hz: float) -> tuple[float, float]:
    """Median engagement index and alpha/beta ratio over the whole windows in `x`."""
    x = as_single_channel(x)
    step = int(round(window_s * fs))
    if step <= 0 or len(x) < step:
        raise ValueError(
            f"recording has {len(x)} samples ({len(x) / fs:.2f} s at {fs:g} Hz); "
            f"calibration needs at least one {window_s:g} s window"
        )
    engagement, relax = [], []
    for start in range(0, len(x) - step + 1, step):
        s = focus_score(x[start : start + step], fs, mains_hz=mains_hz)
        engagement.append(s.engagement_index)
        relax.append(s.bands["alpha"] / (s.bands["beta"] + _EPS))
    return float(np.median(engagement)), float(np.median(relax))


def calibrate(
    relaxed: np.ndarray,
    focused: np.ndarray,
    fs: float,
    window_s: float = 2.0,
    mains_hz: float = 50.0,
) -> Calibration:
    """Derive a personal `Calibration` from a relaxed and a focused recording.

    Each recording is cut into `window_s` windows (a trailing partial window is
    dropped) and scored like `focus_score`; the median ratios of the two states
    set the midpoints. About 60 s of each state is a good amount.

    Raises:
        ValueError: if either recording is shorter than one window, any window
            fails `focus_score`'s checks (flat, NaN, too low `fs`), or the focused
            recording is not more engaged than the relaxed one, which usually means
            the two were swapped or the person did not change state.
    """
    rest_eng, rest_relax = _median_ratios(relaxed, fs, window_s, mains_hz)
    task_eng, task_relax = _median_ratios(focused, fs, window_s, mains_hz)
    if task_eng <= rest_eng:
        raise ValueError(
            f"focused recording is not more engaged than the relaxed one (engagement index "
            f"{task_eng:.3g} vs {rest_eng:.3g}); check the recordings are not swapped and redo them"
        )
    return Calibration(
        engagement_midpoint=float(np.sqrt(rest_eng * task_eng)),
        relax_midpoint=float(np.sqrt(rest_relax * task_relax)),
    )


_FORMAT = "ekagra-calibration"
_VERSION = 1


def save_calibration(cal: Calibration, path: str | os.PathLike[str]) -> None:
    """Write `cal` to `path` as JSON (overwriting it)."""
    data = {
        "format": _FORMAT,
        "version": _VERSION,
        "engagement_midpoint": cal.engagement_midpoint,
        "relax_midpoint": cal.relax_midpoint,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def load_calibration(path: str | os.PathLike[str]) -> Calibration:
    """Read a `Calibration` written by `save_calibration`.

    Raises:
        OSError: if the file cannot be read.
        ValueError: if it is not valid JSON, is not an Ekagra calibration file, comes
            from a newer format version, or holds midpoints that are missing or not
            positive finite numbers.
    """
    with open(path, encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"{os.fspath(path)!r} is not valid JSON: {e}") from None
    if not isinstance(data, dict) or data.get("format") != _FORMAT:
        raise ValueError(f"{os.fspath(path)!r} is not an Ekagra calibration file")
    version = data.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or not 1 <= version <= _VERSION:
        raise ValueError(
            f"{os.fspath(path)!r} has calibration format version {version!r}; "
            f"this ekagra reads up to version {_VERSION} (upgrade ekagra or recalibrate)"
        )
    values = {}
    for name in ("engagement_midpoint", "relax_midpoint"):
        value = data.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{os.fspath(path)!r}: {name} must be a positive finite number, got {value!r}")
        values[name] = float(value)
    return Calibration(**values)
