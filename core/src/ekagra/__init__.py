"""Ekagra core: EEG signal processing and neurofeedback scoring."""

from ekagra.bands import BANDS, band_powers, relative_band_powers
from ekagra.calibration import calibrate, load_calibration, save_calibration
from ekagra.metrics import (
    FLAT_PTP_UV,
    MIN_FS_HZ,
    MIN_WINDOW_S,
    Calibration,
    FlatSignalError,
    FocusScore,
    focus_score,
)
from ekagra.packets import Packet, PacketError, decode_packet, lost_packets
from ekagra.report import SessionSummary, summarize_csv
from ekagra.sources import EkagraWebSocket, SerialSource, SimulatedEEG

__all__ = [
    "BANDS",
    "FLAT_PTP_UV",
    "MIN_FS_HZ",
    "MIN_WINDOW_S",
    "Calibration",
    "EkagraWebSocket",
    "FlatSignalError",
    "FocusScore",
    "Packet",
    "PacketError",
    "SerialSource",
    "SessionSummary",
    "SimulatedEEG",
    "band_powers",
    "calibrate",
    "decode_packet",
    "focus_score",
    "load_calibration",
    "lost_packets",
    "relative_band_powers",
    "save_calibration",
    "summarize_csv",
]

__version__ = "0.1.0"
