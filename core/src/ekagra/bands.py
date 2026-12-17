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


def as_single_channel(x: np.ndarray) -> np.ndarray:
    """Return `x` as a 1-D float array of samples from one EEG channel.

    A single row or column, such as `(n, 1)` from `np.loadtxt` or a pandas
    column, is flattened to `(n,)`. Anything with more than one channel is
    rejected, because the band and filter maths here work on one channel only.

    Raises:
        ValueError: if `x` holds more than one channel or more than two dimensions.
    """
    x = np.asarray(x, dtype=float)
    if x.ndim == 1:
        return x
    if x.ndim == 2 and min(x.shape) == 1:
        return x.ravel()
    raise ValueError(
        f"expected one EEG channel (shape (n,), (n, 1) or (1, n)), got shape {x.shape}; "
        "score each channel separately"
    )


def band_powers(
    x: np.ndarray, fs: float, bands: dict[str, tuple[float, float]] | None = None
) -> dict[str, float]:
    """Absolute power (uV^2) in each band for a 1-D signal window.

    Welch's frequency resolution is `fs / min(len(x), 2 * fs)`, so every band
    must be at least that wide and lie below Nyquist (`fs / 2`) to get any
    frequency bins. A band with no bins would otherwise read as 0 power, which
    looks like a real (empty) measurement rather than a window that was too
    short or a sampling rate that was too low.

    Raises:
        ValueError: if `fs` is not positive, `x` holds more than one channel
            (see `as_single_channel`) or fewer than 2 samples, `x` contains NaN or
            infinite samples (which would turn every band into NaN), or a band
            contains no frequency bins (window too short or band above Nyquist).
    """
    bands = bands or BANDS
    if not fs > 0:
        raise ValueError(f"sampling rate must be positive, got {fs} Hz")
    x = as_single_channel(x)
    if len(x) < 2:
        raise ValueError(f"need at least 2 samples to estimate band power, got {len(x)}")
    bad = int(np.count_nonzero(~np.isfinite(x)))
    if bad:
        raise ValueError(
            f"signal has {bad} non-finite sample(s) (NaN or inf); drop or interpolate them first"
        )
    nperseg = int(min(len(x), 2 * fs))
    freqs, psd = signal.welch(x, fs=fs, nperseg=nperseg)
    df = freqs[1] - freqs[0]
    out: dict[str, float] = {}
    for name, (lo, hi) in bands.items():
        mask = (freqs >= lo) & (freqs < hi)
        if not mask.any():
            raise ValueError(
                f"band {name!r} ({lo:g}-{hi:g} Hz) has no frequency bins: the resolution is "
                f"{df:.3g} Hz ({len(x)} samples at {fs:g} Hz) and Nyquist is {fs / 2:g} Hz; "
                "use a longer window or a higher sampling rate"
            )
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
