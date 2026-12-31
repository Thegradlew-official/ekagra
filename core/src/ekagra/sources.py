"""Data sources: a simulator for development, plus serial and Wi-Fi readers for real hardware."""

from __future__ import annotations

import math
import select
import socket
import time
from collections.abc import Iterator
from urllib.parse import urlsplit

import numpy as np

from ekagra.packets import PacketError, decode_packet, lost_packets


def n_samples(seconds: float, fs: float) -> int:
    """Number of whole samples in `seconds` at `fs` Hz, as every source's `read` returns.

    Plain `int(seconds * fs)` drops a sample whenever floating point lands just
    below a whole number: `2.3 * 100` is `229.99999999999997`, so a 2.3 s window
    at 100 Hz would hold 229 samples instead of 230, and `stream()` would fall
    one sample further behind the clock on every window. A tiny tolerance fixes
    that while still never returning a sample that does not fully fit.
    """
    return math.floor(seconds * fs + 1e-6)


class _Source:
    """Shared helpers: `stream()` and `with` support for every source.

    Subclasses provide `read(seconds)` and may override `close()`.
    """

    def stream(self, window_s: float = 2.0) -> Iterator[np.ndarray]:
        """Yield consecutive `window_s`-second windows until the caller stops.

        Raises:
            ValueError: if `window_s` is not positive (a zero-length window would loop forever).
        """
        if not window_s > 0:
            raise ValueError(f"window_s must be positive, got {window_s}")
        while True:
            yield self.read(window_s)

    def discard_pending(self) -> None:
        """Drop samples that arrived but were not read yet, so the next `read` starts now.

        A headset keeps streaming while nothing reads it, and the operating system
        queues those samples. Call this after a pause (waiting for someone to press
        Enter, say) so the next window is not seconds old. The simulator has no
        queue, so for it this does nothing.
        """

    def close(self) -> None:
        """Release the port or connection. Safe to call more than once."""

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()


class SimulatedEEG(_Source):
    """Generates synthetic single-channel EEG with a controllable mental state.

    state="focused" boosts beta, state="relaxed" boosts alpha. Useful for demos,
    tests and for contributors who don't own an EEG board yet.

    Components at or above Nyquist (`fs / 2`), such as the 50 Hz mains hum at
    `fs=60`, are left out, as a real ADC's anti-aliasing filter would remove
    them. Otherwise they would alias into the EEG bands (50 Hz shows up as
    10 Hz alpha at 60 Hz sampling) and skew the scores.
    """

    MAINS_HZ = 50.0

    def __init__(self, fs: float = 250.0, state: str = "neutral", seed: int | None = None):
        if state not in {"neutral", "focused", "relaxed"}:
            raise ValueError("state must be 'neutral', 'focused' or 'relaxed'")
        if not fs > 0:
            raise ValueError(f"sampling rate must be positive, got {fs} Hz")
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
        """Return the next `seconds` of signal in microvolts, continuing in time.

        Raises:
            ValueError: if `seconds` is negative.
        """
        if seconds < 0:
            raise ValueError(f"seconds must be 0 or positive, got {seconds}")
        n = n_samples(seconds, self.fs)
        t = self._t0 + np.arange(n) / self.fs
        self._t0 = t[-1] + 1 / self.fs if n else self._t0
        x = self._rng.normal(0, 3.0, n)
        nyquist = self.fs / 2
        for f, a in self._amplitudes().items():
            if f < nyquist:
                x += a * np.sin(2 * np.pi * f * t + self._rng.uniform(0, 2 * np.pi))
        if self.MAINS_HZ < nyquist:
            x += 4.0 * np.sin(2 * np.pi * self.MAINS_HZ * t)  # mains noise
        return x


class SerialSource(_Source):
    """Reads samples from `firmware/ekagra_usb` (one raw 12-bit ADC value per line, 250 Hz).

    The DC offset of the raw values is removed later by `filters.clean`.

    If no valid sample arrives for `max_silence_s` seconds (wrong port, wrong
    baud rate, headset unplugged or firmware not running), `read` raises
    `TimeoutError` instead of waiting forever. Pass `max_silence_s=None` to
    wait indefinitely.

    If the port fails mid-run (USB cable pulled, headset reset, adapter lost
    power), `read` and `discard_pending` raise `ConnectionError`, as
    `EkagraWebSocket` does when the headset disconnects, instead of letting
    pyserial's `SerialException` through.

    Requires `pip install ekagra[serial]`.
    """

    def __init__(
        self,
        port: str,
        baud: int = 115200,
        fs: float = 250.0,
        adc_to_uv: float = 1.0,
        max_silence_s: float | None = 5.0,
    ):
        try:
            import serial  # type: ignore
        except ImportError as e:  # pragma: no cover
            raise ImportError("SerialSource needs pyserial: pip install 'ekagra[serial]'") from e
        self.fs = fs
        self.adc_to_uv = adc_to_uv
        self.port = port
        self.baud = baud
        self.max_silence_s = max_silence_s
        self._clock = time.monotonic
        self._ser = serial.Serial(port, baud, timeout=1)

    def read(self, seconds: float) -> np.ndarray:
        """Return the next `seconds` of signal, waiting for it to arrive.

        Raises:
            ValueError: if `seconds` is negative.
            TimeoutError: if the port stays silent for `max_silence_s` seconds.
            ConnectionError: if the port fails mid-read (for example the cable is pulled).
        """
        if seconds < 0:
            raise ValueError(f"seconds must be 0 or positive, got {seconds}")
        n = n_samples(seconds, self.fs)
        out = np.empty(n)
        i = 0
        last_sample = self._clock()
        while i < n:
            line = self._readline().strip()
            try:
                if not line or line.startswith(b"#"):
                    continue
                value = float(line)
                if not np.isfinite(value):
                    continue  # "nan"/"inf" parse as floats but are never real ADC readings
                out[i] = value * self.adc_to_uv
                i += 1
                last_sample = self._clock()
            except ValueError:
                continue
            finally:
                self._check_silence(last_sample)
        return out

    def discard_pending(self) -> None:
        """Drop the lines queued in the serial buffer (see `_Source.discard_pending`).

        Clearing the buffer can cut a line in half ("2048" leaving "48"), which
        would read as a wrong but valid sample, so the next line is dropped too.
        """
        try:
            self._ser.reset_input_buffer()
        except OSError as e:
            raise self._lost(e) from e
        self._readline()

    def _readline(self) -> bytes:
        try:
            return self._ser.readline()
        except OSError as e:  # serial.SerialException is an OSError
            raise self._lost(e) from e

    def _lost(self, e: OSError) -> ConnectionError:
        return ConnectionError(
            f"lost the serial port {self.port}: {e}; check that the USB cable is still plugged in"
        )

    def _check_silence(self, last_sample: float) -> None:
        if self.max_silence_s is None:
            return
        silent_for = self._clock() - last_sample
        if silent_for > self.max_silence_s:
            raise TimeoutError(
                f"no EEG samples from {self.port} for {silent_for:.1f} s at {self.baud} baud; "
                "check the port, the baud rate and that firmware/ekagra_usb is flashed and running"
            )

    def close(self) -> None:
        self._ser.close()  # pyserial ignores a second close


DEFAULT_WS_URL = "ws://192.168.4.1:81"
"""Address of `firmware/ekagra_wifi` on its own Ekagra-XXXX Wi-Fi network."""


class EkagraWebSocket(_Source):
    """Reads samples from `firmware/ekagra_wifi` over its WebSocket (250 Hz raw ADC values).

    Join the headset's `Ekagra-XXXX` Wi-Fi first. The headset streams to one
    viewer at a time and the newest one wins, so close the phone app while
    recording or the two will keep disconnecting each other.

    `packets_lost` counts gaps in the packet numbers since connecting. Samples
    on either side of a gap are joined together, so check it after each `read`
    if exact timing matters. Unreadable packets are skipped and count as lost.

    `read` raises `TimeoutError` if no valid sample arrives for `max_silence_s`
    seconds (`None` waits forever) and `ConnectionError` if the headset
    disconnects. Samples received before the error stay buffered.

    Requires `pip install ekagra[wifi]`.
    """

    def __init__(
        self,
        url: str = DEFAULT_WS_URL,
        fs: float = 250.0,
        adc_to_uv: float = 1.0,
        max_silence_s: float | None = 5.0,
    ):
        try:
            import websocket  # type: ignore
        except ImportError as e:
            raise ImportError("EkagraWebSocket needs websocket-client: pip install 'ekagra[wifi]'") from e
        address = urlsplit(url)
        if address.scheme != "ws" or not address.hostname:
            raise ValueError(f"url must look like ws://192.168.4.1:81, got {url!r}")
        self.url = url
        self.fs = fs
        self.adc_to_uv = adc_to_uv
        self.max_silence_s = max_silence_s
        self.packets_lost = 0
        self._last_seq: int | None = None
        self._buf = np.empty(0)
        self._clock = time.monotonic
        self._websocket = websocket
        try:
            # The headset is on the local network, so connect directly: websocket-client
            # would otherwise send this through any http_proxy set on the computer.
            sock = socket.create_connection((address.hostname, address.port or 80), timeout=5)
            self._ws = websocket.create_connection(url, timeout=5, socket=sock)
        except (OSError, websocket.WebSocketException) as e:
            raise ConnectionError(
                f"cannot connect to {url}: {e}; check that this computer is on the headset's "
                "Ekagra-XXXX Wi-Fi and that firmware/ekagra_wifi is running"
            ) from e
        self._ws.settimeout(1)  # wake up regularly so `read` can check for silence

    def read(self, seconds: float) -> np.ndarray:
        """Return the next `seconds` of signal, waiting for it to arrive."""
        if seconds < 0:
            raise ValueError(f"seconds must be 0 or positive, got {seconds}")
        n = n_samples(seconds, self.fs)
        last_sample = self._clock()
        while self._buf.size < n:
            samples = self._receive()
            if samples.size:
                self._buf = np.concatenate([self._buf, samples])
                last_sample = self._clock()
            elif self.max_silence_s is not None:
                silent_for = self._clock() - last_sample
                if silent_for > self.max_silence_s:
                    raise TimeoutError(f"no EEG samples from {self.url} for {silent_for:.1f} s")
        out, self._buf = self._buf[:n], self._buf[n:]
        return out * self.adc_to_uv

    def discard_pending(self, max_s: float = 2.0) -> None:
        """Drop buffered samples and packets already waiting on the socket.

        Packet numbers are still tracked, so the dropped packets do not count as
        lost. Stops after `max_s` seconds in case packets keep arriving faster
        than they can be read.
        """
        self._buf = np.empty(0)
        deadline = self._clock() + max_s
        while self._clock() < deadline and select.select([self._ws.sock], [], [], 0)[0]:
            self._receive()

    def _receive(self) -> np.ndarray:
        """Samples of the next message; empty on a 1 s timeout or an unusable message."""
        try:
            opcode, data = self._ws.recv_data()
        except (TimeoutError, self._websocket.WebSocketTimeoutException):
            return np.empty(0)
        except (OSError, self._websocket.WebSocketException) as e:
            raise ConnectionError(f"lost the connection to {self.url}: {e}") from e
        if opcode == self._websocket.ABNF.OPCODE_CLOSE:
            raise ConnectionError(f"{self.url} closed the connection")
        if opcode != self._websocket.ABNF.OPCODE_BINARY:
            return np.empty(0)
        try:
            packet = decode_packet(data)
        except PacketError:
            return np.empty(0)
        self.packets_lost += lost_packets(self._last_seq, packet.seq)
        self._last_seq = packet.seq
        return packet.samples

    def close(self) -> None:
        self._ws.close()
        self._ws.shutdown()  # close() skips the socket if the headset hung up first
