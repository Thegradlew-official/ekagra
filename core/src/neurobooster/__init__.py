"""NeuroBooster core: EEG signal processing and neurofeedback scoring."""

from neurobooster.bands import BANDS, band_powers, relative_band_powers
from neurobooster.metrics import FocusScore, focus_score
from neurobooster.sources import SerialSource, SimulatedEEG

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
