"""Ekagra core: EEG signal processing and neurofeedback scoring."""

from ekagra.bands import BANDS, band_powers, relative_band_powers
from ekagra.metrics import FLAT_PTP_UV, MIN_FS_HZ, MIN_WINDOW_S, FlatSignalError, FocusScore, focus_score
from ekagra.sources import SerialSource, SimulatedEEG

__all__ = [
    "BANDS",
    "FLAT_PTP_UV",
    "MIN_FS_HZ",
    "MIN_WINDOW_S",
    "FlatSignalError",
    "FocusScore",
    "SerialSource",
    "SimulatedEEG",
    "band_powers",
    "focus_score",
    "relative_band_powers",
]

__version__ = "0.1.0"
