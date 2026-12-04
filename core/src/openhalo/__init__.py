"""OpenHalo core: EEG signal processing and neurofeedback scoring."""

from openhalo.bands import BANDS, band_powers, relative_band_powers
from openhalo.metrics import FocusScore, focus_score
from openhalo.sources import SerialSource, SimulatedEEG

__all__ = [
    "BANDS",
    "FocusScore",
    "SerialSource",
    "SimulatedEEG",
    "band_powers",
    "focus_score",
    "relative_band_powers",
]

__version__ = "0.1.0"
