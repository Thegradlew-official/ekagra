"""Ekagra core: EEG signal processing and neurofeedback scoring."""

from ekagra.artifacts import detect_blinks
from ekagra.bands import BANDS, band_powers, relative_band_powers
from ekagra.metrics import FocusScore, focus_score
from ekagra.sources import SerialSource, SimulatedEEG

__all__ = [
    "BANDS",
    "FocusScore",
    "SerialSource",
    "SimulatedEEG",
    "band_powers",
    "detect_blinks",
    "focus_score",
    "relative_band_powers",
]

__version__ = "0.1.0"
