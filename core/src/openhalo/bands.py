"""Frequency band power estimation using Welch's method."""

from __future__ import annotations

import numpy as np
from scipy import signal

# Classic EEG bands in Hz (low inclusive, high exclusive).
BANDS: dict[str, tuple[float, float]] = {
    "delta": (1.0, 4.0),
    "theta": (4.0, 8.0),
    "alpha": (8.0, 13.0),
    "beta": (13.0, 30.0),
    "gamma": (30.0, 40.0),
}


def band_powers(
    x: np.ndarray, fs: float, bands: dict[str, tuple[float, float]] | None = None
) -> dict[str, float]:
    """Absolute power (uV^2) in each band for a 1-D signal window."""
    bands = bands or BANDS
    x = np.asarray(x, dtype=float)
    nperseg = int(min(len(x), 2 * fs))
    freqs, psd = signal.welch(x, fs=fs, nperseg=nperseg)
    df = freqs[1] - freqs[0]
    out: dict[str, float] = {}
    for name, (lo, hi) in bands.items():
        mask = (freqs >= lo) & (freqs < hi)
        out[name] = float(np.sum(psd[mask]) * df)
    return out


def relative_band_powers(
    x: np.ndarray, fs: float, bands: dict[str, tuple[float, float]] | None = None
) -> dict[str, float]:
    """Band powers normalised so they sum to 1."""
    p = band_powers(x, fs, bands)
    total = sum(p.values())
    if total <= 0:
        return {k: 0.0 for k in p}
    return {k: v / total for k, v in p.items()}
