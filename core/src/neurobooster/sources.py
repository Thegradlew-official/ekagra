"""Data sources: a simulator for development and a serial reader for real hardware."""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np


class SimulatedEEG:
    """Generates synthetic single-channel EEG with a controllable mental state.

    state="focused" boosts beta, state="relaxed" boosts alpha. Useful for demos,
    tests and for contributors who don't own an EEG board yet.
    """

    def __init__(self, fs: float = 250.0, state: str = "neutral", seed: int | None = None):
        if state not in {"neutral", "focused", "relaxed"}:
            raise ValueError("state must be 'neutral', 'focused' or 'relaxed'")
        self.fs = fs
        self.state = state
        self._rng = np.random.default_rng(seed)
        self._t0 = 0.0

    def _amplitudes(self) -> dict[float, float]:
        amps = {2.0: 8.0, 6.0: 6.0, 10.0: 10.0, 20.0: 5.0, 35.0: 1.5}
        if self.state == "focused":
            amps[10.0], amps[20.0] = 4.0, 14.0
        elif self.state == "relaxed":
            amps[10.0], amps[20.0] = 22.0, 3.0
        return amps

    def read(self, seconds: float) -> np.ndarray:
        n = int(seconds * self.fs)
        t = self._t0 + np.arange(n) / self.fs
        self._t0 = t[-1] + 1 / self.fs if n else self._t0
        x = self._rng.normal(0, 3.0, n)
        for f, a in self._amplitudes().items():
            x += a * np.sin(2 * np.pi * f * t + self._rng.uniform(0, 2 * np.pi))
        x += 4.0 * np.sin(2 * np.pi * 50.0 * t)  # mains noise
        return x

    def stream(self, window_s: float = 2.0) -> Iterator[np.ndarray]:
        while True:
            yield self.read(window_s)


class SerialSource:
    """Reads samples from `firmware/halo_usb` (one raw 12-bit ADC value per line, 250 Hz).

    The DC offset of the raw values is removed later by `filters.clean`.

    Requires `pip install neurobooster[serial]`.
    """

    def __init__(self, port: str, baud: int = 115200, fs: float = 250.0, adc_to_uv: float = 1.0):
        try:
            import serial  # type: ignore
        except ImportError as e:  # pragma: no cover
            raise ImportError("SerialSource needs pyserial: pip install 'neurobooster[serial]'") from e
        self.fs = fs
        self.adc_to_uv = adc_to_uv
        self._ser = serial.Serial(port, baud, timeout=1)

    def read(self, seconds: float) -> np.ndarray:
        n = int(seconds * self.fs)
        out = np.empty(n)
        i = 0
        while i < n:
            line = self._ser.readline().strip()
            if not line or line.startswith(b"#"):
                continue
            try:
                out[i] = float(line) * self.adc_to_uv
                i += 1
            except ValueError:
                continue
        return out

    def close(self) -> None:
        self._ser.close()
