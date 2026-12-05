"""Tests for the data sources, using a fake pyserial so no hardware is needed."""

import sys
import types

import numpy as np
import pytest

from ekagra import SerialSource, SimulatedEEG


class FakeSerial:
    """Stands in for `serial.Serial`: replays a fixed list of lines from the ESP32."""

    instances: list["FakeSerial"] = []

    def __init__(self, port: str, baud: int, timeout: float = 1):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.lines: list[bytes] = []
        self.closed = False
        FakeSerial.instances.append(self)

    def readline(self) -> bytes:
        if not self.lines:
            raise AssertionError("SerialSource read more lines than the device sent")
        return self.lines.pop(0)

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def fake_serial(monkeypatch):
    FakeSerial.instances = []
    module = types.ModuleType("serial")
    module.Serial = FakeSerial
    monkeypatch.setitem(sys.modules, "serial", module)
    return FakeSerial


def make_source(fake_serial, lines: list[bytes], **kwargs) -> tuple[SerialSource, FakeSerial]:
    src = SerialSource("/dev/ttyUSB0", **kwargs)
    port = fake_serial.instances[-1]
    port.lines = list(lines)
    return src, port


def test_serial_source_opens_port_with_given_baud(fake_serial):
    _, port = make_source(fake_serial, [], baud=921600)
    assert port.port == "/dev/ttyUSB0"
    assert port.baud == 921600


def test_serial_source_reads_requested_number_of_samples(fake_serial):
    lines = [f"{v}\r\n".encode() for v in range(2000, 2010)]
    src, _ = make_source(fake_serial, lines, fs=10.0)
    x = src.read(0.5)
    assert x.shape == (5,)
    np.testing.assert_allclose(x, [2000, 2001, 2002, 2003, 2004])


def test_serial_source_skips_comments_blank_and_garbage_lines(fake_serial):
    lines = [b"# ekagra_usb ready\n", b"\n", b"2048\n", b"oops\n", b"\r\n", b"2050\n", b"# off\n", b"2049"]
    src, port = make_source(fake_serial, lines, fs=6.0)
    x = src.read(0.5)
    np.testing.assert_allclose(x, [2048, 2050, 2049])
    assert port.lines == []


def test_serial_source_applies_adc_scale(fake_serial):
    src, _ = make_source(fake_serial, [b"100\n", b"-20\n"], fs=4.0, adc_to_uv=0.5)
    np.testing.assert_allclose(src.read(0.5), [50.0, -10.0])


def test_serial_source_close_closes_port(fake_serial):
    src, port = make_source(fake_serial, [])
    src.close()
    assert port.closed


def test_simulator_is_continuous_across_reads():
    a = SimulatedEEG(250.0, seed=3)
    assert len(a.read(1.0)) == 250
    assert a._t0 == pytest.approx(1.0)
    a.read(0.5)
    assert a._t0 == pytest.approx(1.5)


def test_simulator_is_reproducible_with_seed():
    x = SimulatedEEG(250.0, "relaxed", seed=7).read(1.0)
    y = SimulatedEEG(250.0, "relaxed", seed=7).read(1.0)
    np.testing.assert_array_equal(x, y)


def test_simulator_stream_yields_windows():
    stream = SimulatedEEG(100.0, seed=0).stream(window_s=0.2)
    assert [len(next(stream)) for _ in range(3)] == [20, 20, 20]
