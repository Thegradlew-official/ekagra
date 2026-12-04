"""Neurofeedback metrics derived from band powers.

These are simple, well-known heuristics, not medical measurements:

* focus  ~ beta / (alpha + theta)   (engagement index, Pope et al. 1995)
* relax  ~ alpha / beta
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ekagra.artifacts import detect_blinks
from ekagra.bands import band_powers
from ekagra.filters import clean

_EPS = 1e-12


@dataclass(frozen=True)
class FocusScore:
    focus: float  # 0..100
    relax: float  # 0..100
    engagement_index: float
    bands: dict[str, float]


def _squash(ratio: float, midpoint: float = 1.0) -> float:
    """Map a positive ratio to 0..100 with a logistic curve centred on `midpoint`."""
    z = np.log((ratio + _EPS) / midpoint)
    return float(100.0 / (1.0 + np.exp(-1.0 * z)))


def focus_score(
    x: np.ndarray,
    fs: float,
    mains_hz: float = 50.0,
    preprocess: bool = True,
    reject_blinks: bool = False,
    blink_threshold_uv: float = 100.0,
) -> FocusScore | None:
    """Compute focus and relax scores for one window of single-channel EEG.

    When ``reject_blinks`` is true, return ``None`` before preprocessing if the
    raw window contains a candidate at or above ``blink_threshold_uv``.
    """
    if reject_blinks and detect_blinks(x, fs, threshold_uv=blink_threshold_uv).size:
        return None
    if preprocess:
        x = clean(x, fs, mains_hz)
    p = band_powers(x, fs)
    engagement = p["beta"] / (p["alpha"] + p["theta"] + _EPS)
    relax_ratio = p["alpha"] / (p["beta"] + _EPS)
    return FocusScore(
        focus=round(_squash(engagement, midpoint=0.5), 1),
        relax=round(_squash(relax_ratio, midpoint=1.0), 1),
        engagement_index=float(engagement),
        bands=p,
    )
