"""Ekagra core: EEG signal processing and neurofeedback scoring."""

from ekagra.bands import BANDS, band_powers, relative_band_powers
from ekagra.metrics import MIN_WINDOW_S, FocusScore, focus_score
from ekagra.sources import SerialSource, SimulatedEEG

__all__ = [
    "BANDS",
    "MIN_WINDOW_S",
    "FocusScore",
    "SerialSource",
    "SimulatedEEG",
    "band_powers",
    "focus_score",
    "relative_band_powers",
]

__version__ = "0.1.0"
