"""Neurofeedback metrics derived from band powers.

These are simple, well-known heuristics, not medical measurements:

* focus  ~ beta / (alpha + theta)   (engagement index, Pope et al. 1995)
* relax  ~ alpha / beta
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ekagra.bands import BANDS, as_single_channel, band_powers
from ekagra.filters import clean

_EPS = 1e-12

# Shortest window focus_score accepts. Welch's frequency resolution is 1 / window,
# so anything shorter cannot resolve the 1-4 Hz delta band (and very short windows
# make the zero-phase filters in `clean` fail outright).
MIN_WINDOW_S = 1.0

# Lowest sampling rate focus_score accepts. The focus score is driven by beta
# power (13-30 Hz), so Nyquist (fs / 2) must reach the top of the beta band.
# Below this, beta is cut off or missing entirely and a focused signal scores as
# relaxed (focus 11 / relax 86 at 40 Hz, 0 / 100 at 26 Hz) instead of failing.
MIN_FS_HZ = 2 * BANDS["beta"][1]

# A window whose peak-to-peak swing is below this (in microvolts) carries no EEG:
# real scalp EEG moves by several uV even at rest, so a flatter trace means a
# detached electrode, an unpowered front end or an ADC stuck at a rail.
FLAT_PTP_UV = 1e-3


class FlatSignalError(ValueError):
    """Raised when a window is flat, so there is no signal to score."""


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


def focus_score(x: np.ndarray, fs: float, mains_hz: float = 50.0, preprocess: bool = True) -> FocusScore:
    """Compute focus and relax scores for one window of single-channel EEG.

    `x` may be shape `(n,)`, `(n, 1)` or `(1, n)`; see `as_single_channel`.

    Raises:
        ValueError: if `fs` is below `MIN_FS_HZ` (too low to see the beta band
            the focus score depends on), `x` holds more than one channel,
            the window is shorter than `MIN_WINDOW_S`,
            or it contains NaN or infinite samples (which would otherwise turn every
            score into NaN).
        FlatSignalError: (a `ValueError`) if the window is flat (peak-to-peak below
            `FLAT_PTP_UV`), which would otherwise score as focus 0 / relax 0 as if
            it were a real reading.
    """
    if fs <= 0:
        raise ValueError(f"sampling rate must be positive, got {fs} Hz")
    if fs < MIN_FS_HZ:
        raise ValueError(
            f"sampling rate {fs:g} Hz is too low to score focus: the beta band reaches "
            f"{BANDS['beta'][1]:g} Hz, so fs must be at least {MIN_FS_HZ:g} Hz (Ekagra samples at 250 Hz)"
        )
    x = as_single_channel(x)
    n = len(x)
    if n < MIN_WINDOW_S * fs:
        raise ValueError(
            f"window has {n} samples ({n / fs:.2f} s at {fs:g} Hz); focus_score needs at least "
            f"{MIN_WINDOW_S:g} s ({int(MIN_WINDOW_S * fs)} samples) to resolve the EEG bands"
        )
    bad = int(np.count_nonzero(~np.isfinite(x)))
    if bad:
        raise ValueError(
            f"window has {bad} non-finite sample(s) (NaN or inf); drop or interpolate them "
            "before calling focus_score"
        )
    if np.ptp(x) < FLAT_PTP_UV:
        raise FlatSignalError(
            f"window is flat (peak-to-peak {np.ptp(x):.3g} uV); no EEG to score, check that the "
            "electrodes touch the skin and the amplifier is powered"
        )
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
