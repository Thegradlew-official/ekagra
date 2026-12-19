"""Basic EEG pre-processing filters.

`bandpass` and `notch` check their arguments up front and raise a `ValueError`
that names the problem (cut-offs in the wrong order, a frequency at or above
Nyquist, a signal too short for the zero-phase filter's edge padding) instead
of passing scipy's internal messages ("Wn[0] must be less than Wn[1]",
"must be greater than padlen") through, or quietly filtering at Nyquist.
"""

from __future__ import annotations

import numpy as np
from scipy import signal


def _check_fs(fs: float) -> None:
    if not fs > 0:
        raise ValueError(f"sampling rate must be positive, got {fs} Hz")


def _check_length(x: np.ndarray, edge: int, fs: float, what: str) -> None:
    """Zero-phase filtering pads `edge` samples on each side and needs more than that."""
    if len(x) <= edge:
        raise ValueError(
            f"{what} needs more than {edge} samples ({edge / fs:.3g} s at {fs:g} Hz) for its "
            f"zero-phase edge padding, got {len(x)}; pass a longer signal"
        )


def bandpass(x: np.ndarray, fs: float, low: float = 1.0, high: float = 40.0, order: int = 4) -> np.ndarray:
    """Zero-phase Butterworth band-pass filter.

    Args:
        x: 1-D signal in microvolts.
        fs: Sampling rate in Hz.
        low: Lower cut-off in Hz. Must be positive and below `high`.
        high: Upper cut-off in Hz. Must be below fs / 2.
        order: Filter order.

    Raises:
        ValueError: if `fs` is not positive, the cut-offs are not
            `0 < low < high < fs / 2`, or `x` is too short for the filter.
    """
    _check_fs(fs)
    if not 0 < low < high:
        raise ValueError(f"cut-offs must satisfy 0 < low < high, got low={low} Hz, high={high} Hz")
    if high >= fs / 2:
        raise ValueError(f"high cut-off {high} Hz must be below Nyquist ({fs / 2} Hz)")
    x = np.asarray(x, dtype=float)
    sos = signal.butter(order, [low, high], btype="bandpass", fs=fs, output="sos")
    # Same edge length scipy.signal.sosfiltfilt uses by default.
    ntaps = 2 * len(sos) + 1 - min(int((sos[:, 2] == 0).sum()), int((sos[:, 5] == 0).sum()))
    _check_length(x, 3 * ntaps, fs, f"{low:g}-{high:g} Hz band-pass")
    return signal.sosfiltfilt(sos, x)


def notch(x: np.ndarray, fs: float, freq: float = 50.0, quality: float = 30.0) -> np.ndarray:
    """Remove mains interference (50 Hz in India/EU, 60 Hz in the US).

    Raises:
        ValueError: if `fs` is not positive, `freq` is not between 0 and
            Nyquist (`fs / 2`, both exclusive), or `x` is too short for the filter.
    """
    _check_fs(fs)
    if not 0 < freq < fs / 2:
        raise ValueError(
            f"notch frequency must be between 0 and Nyquist ({fs / 2:g} Hz), got {freq} Hz; "
            "use clean(..., mains_hz=0) to skip the notch"
        )
    x = np.asarray(x, dtype=float)
    b, a = signal.iirnotch(freq, quality, fs=fs)
    _check_length(x, 3 * max(len(a), len(b)), fs, f"{freq:g} Hz notch")
    return signal.filtfilt(b, a, x)


def clean(x: np.ndarray, fs: float, mains_hz: float = 50.0) -> np.ndarray:
    """Default cleaning chain: remove DC, notch mains, band-pass 1-40 Hz.

    Args:
        x: 1-D signal in microvolts.
        fs: Sampling rate in Hz.
        mains_hz: Mains frequency to notch out (50 or 60). Pass 0 to skip the
            notch, e.g. for a battery-only recording with no hum. The notch is
            also skipped when `mains_hz` is at or above Nyquist.

    Raises:
        ValueError: if `mains_hz` is negative.
    """
    if mains_hz < 0:
        raise ValueError(f"mains frequency must be 0 (no notch) or positive, got {mains_hz} Hz")
    x = np.asarray(x, dtype=float)
    x = x - np.mean(x)
    if 0 < mains_hz < fs / 2:
        x = notch(x, fs, mains_hz)
    return bandpass(x, fs, 1.0, min(40.0, fs / 2 - 1))
