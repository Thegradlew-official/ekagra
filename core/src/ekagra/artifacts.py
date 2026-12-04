"""Detection of signal artifacts that should not enter a focus window."""

from __future__ import annotations

import numpy as np


def detect_blinks(x: np.ndarray, fs: float, threshold_uv: float = 100.0) -> np.ndarray:
    """Return the peak sample index of each suprathreshold blink candidate.

    Contiguous samples at or above the absolute amplitude threshold are treated
    as one artifact, and the sample with the largest absolute amplitude is
    returned for that group. ``fs`` must be positive; it is accepted so callers
    can use the same window parameters as the other signal-processing helpers.
    """
    signal = np.asarray(x, dtype=float)
    if signal.ndim != 1:
        raise ValueError("x must be a one-dimensional signal")
    if not np.isfinite(fs) or fs <= 0:
        raise ValueError("fs must be a positive finite sample rate")

    crossings = np.flatnonzero(np.abs(signal) >= threshold_uv)
    if crossings.size == 0:
        return np.empty(0, dtype=int)

    groups = np.split(crossings, np.flatnonzero(np.diff(crossings) > 1) + 1)
    peaks = [group[int(np.argmax(np.abs(signal[group])))] for group in groups]
    return np.asarray(peaks, dtype=int)
