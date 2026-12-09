"""Basic EEG pre-processing filters."""

from __future__ import annotations

import numpy as np
from scipy import signal


def bandpass(x: np.ndarray, fs: float, low: float = 1.0, high: float = 40.0, order: int = 4) -> np.ndarray:
    """Zero-phase Butterworth band-pass filter.

    Args:
        x: 1-D signal in microvolts.
        fs: Sampling rate in Hz.
        low: Lower cut-off in Hz.
        high: Upper cut-off in Hz. Must be below fs / 2.
        order: Filter order.
    """
    if high >= fs / 2:
        raise ValueError(f"high cut-off {high} Hz must be below Nyquist ({fs / 2} Hz)")
    sos = signal.butter(order, [low, high], btype="bandpass", fs=fs, output="sos")
    return signal.sosfiltfilt(sos, x)


def notch(x: np.ndarray, fs: float, freq: float = 50.0, quality: float = 30.0) -> np.ndarray:
    """Remove mains interference (50 Hz in India/EU, 60 Hz in the US)."""
    b, a = signal.iirnotch(freq, quality, fs=fs)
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
