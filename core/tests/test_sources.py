"""Tests for the data sources, using a fake pyserial so no hardware is needed."""

import sys
import types

import numpy as np
import pytest

from ekagra import SerialSource, SimulatedEEG, band_powers


class FakeSerial:
    """Stands in for `serial.Serial`: replays a fixed list of lines from the ESP32."""

    instances: list["FakeSerial"] = []

    def __init__(self, port: str, baud: int, timeout: float = 1):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.lines: list[bytes] = []
        self.closed = False
        self.queued = 0  # how many of `lines` are already waiting in the OS buffer
        FakeSerial.instances.append(self)

    def reset_input_buffer(self) -> None:
        self.lines = self.lines[self.queued :]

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


class FakeClock:
    """Each call advances time by `step` seconds, like one 1 s serial timeout per readline."""

    def __init__(self, step: float = 1.0):
        self.now = 0.0
        self.step = step

    def __call__(self) -> float:
        self.now += self.step
        return self.now


def test_serial_source_times_out_when_device_is_silent(fake_serial):
    src, _ = make_source(fake_serial, [b""] * 50, max_silence_s=3.0)
    src._clock = FakeClock()
    with pytest.raises(TimeoutError, match="/dev/ttyUSB0"):
        src.read(1.0)


def test_serial_source_times_out_on_garbage_only(fake_serial):
    # A wrong baud rate produces a steady stream of unparseable lines.
    src, _ = make_source(fake_serial, [b"\xff\x00?"] * 50, baud=9600, max_silence_s=3.0)
    src._clock = FakeClock()
    with pytest.raises(TimeoutError, match="9600 baud"):
        src.read(1.0)


def test_serial_source_silence_timer_resets_on_each_sample(fake_serial):
    # Gaps of 2 s between samples never exceed the 3 s limit.
    lines = [b"", b"1\n", b"", b"2\n", b"", b"3\n"]
    src, _ = make_source(fake_serial, lines, fs=6.0, max_silence_s=3.0)
    src._clock = FakeClock()
    np.testing.assert_allclose(src.read(0.5), [1, 2, 3])


def test_serial_source_can_wait_forever(fake_serial):
    src, _ = make_source(fake_serial, [b""] * 20 + [b"7\n"], fs=2.0, max_silence_s=None)
    src._clock = FakeClock(step=100.0)
    np.testing.assert_allclose(src.read(0.5), [7])


def test_cli_live_reports_silent_port_and_exits_nonzero(fake_serial, monkeypatch, capsys):
    from ekagra import sources
    from ekagra.cli import main

    def silent_readline(self):
        return b""

    monkeypatch.setattr(FakeSerial, "readline", silent_readline)
    clock = FakeClock()
    monkeypatch.setattr(sources.time, "monotonic", clock)
    assert main(["live", "--port", "/dev/ttyUSB0", "--max-silence", "2"]) == 1
    assert "no EEG samples" in capsys.readouterr().err
    assert fake_serial.instances[-1].closed


def test_serial_source_skips_nan_and_inf_lines(fake_serial):
    lines = [b"2000\r\n", b"nan\r\n", b"inf\r\n", b"-Infinity\r\n", b"2001\r\n", b"2002\r\n"]
    src, _ = make_source(fake_serial, lines, fs=10.0)
    x = src.read(0.3)
    assert x.tolist() == [2000.0, 2001.0, 2002.0]


@pytest.mark.parametrize("fs", [0.0, -250.0, float("nan")])
def test_simulator_rejects_non_positive_sampling_rate(fs):
    with pytest.raises(ValueError, match="sampling rate"):
        SimulatedEEG(fs)


def test_simulator_rejects_negative_duration():
    with pytest.raises(ValueError, match="seconds"):
        SimulatedEEG(250.0, seed=0).read(-1.0)


def test_simulator_zero_duration_returns_empty_window():
    src = SimulatedEEG(250.0, seed=0)
    assert src.read(0.0).shape == (0,)
    assert src._t0 == 0.0


def test_simulator_does_not_alias_mains_into_alpha_at_low_fs():
    # At 60 Hz sampling, a 50 Hz hum would alias to 10 Hz and inflate alpha.
    # The low-rate simulator should match the 250 Hz one in the alpha band.
    alpha = {}
    for fs in (250.0, 60.0):
        x = SimulatedEEG(fs, "focused", seed=1).read(8.0)
        alpha[fs] = band_powers(x - x.mean(), fs)["alpha"]
    assert alpha[60.0] == pytest.approx(alpha[250.0], rel=0.3)


class BusySerial(FakeSerial):
    """A port that fails to open, like pyserial's SerialException (an OSError)."""

    def __init__(self, port: str, baud: int, timeout: float = 1):
        raise OSError(2, f"could not open port {port}: No such file or directory")


def test_cli_live_reports_unopenable_port_without_traceback(fake_serial, monkeypatch, tmp_path, capsys):
    from ekagra.cli import main

    monkeypatch.setattr(sys.modules["serial"], "Serial", BusySerial)
    out = tmp_path / "session.csv"
    assert main(["live", "--port", "COM9", "--csv", str(out)]) == 1
    err = capsys.readouterr().err
    assert "cannot open serial port 'COM9'" in err
    assert "No such file or directory" in err
    assert not out.exists()  # no empty CSV left behind


def test_cli_live_reports_missing_pyserial(monkeypatch, capsys):
    from ekagra.cli import main

    monkeypatch.setitem(sys.modules, "serial", None)  # makes `import serial` raise ImportError
    assert main(["live", "--port", "COM3"]) == 1
    assert "pip install 'ekagra[serial]'" in capsys.readouterr().err


def test_cli_demo_reports_unwritable_csv_without_traceback(tmp_path, capsys):
    from ekagra.cli import main

    out = tmp_path / "missing-folder" / "session.csv"
    assert main(["demo", "--count", "1", "--csv", str(out)]) == 1
    err = capsys.readouterr().err
    assert "cannot write CSV file" in err
    assert "missing-folder" in err
    assert not out.exists()


def test_cli_live_closes_port_when_csv_cannot_be_written(fake_serial, tmp_path, capsys):
    from ekagra.cli import main

    # A directory cannot be opened as a file, on every OS.
    assert main(["live", "--port", "COM3", "--csv", str(tmp_path)]) == 1
    assert "cannot write CSV file" in capsys.readouterr().err
    assert fake_serial.instances[-1].closed  # port released for the next run


def test_simulated_stream_yields_consecutive_windows():
    windows = SimulatedEEG(fs=100.0, seed=0).stream(0.5)
    first, second = next(windows), next(windows)
    assert first.shape == second.shape == (50,)
    assert not np.array_equal(first, second)


@pytest.mark.parametrize("window_s", [0.0, -1.0, float("nan")])
def test_stream_rejects_windows_that_are_not_positive(window_s):
    with pytest.raises(ValueError, match="window_s"):
        next(SimulatedEEG().stream(window_s))


def test_serial_source_streams_windows(fake_serial):
    lines = [f"{v}\n".encode() for v in range(10)]
    src, _ = make_source(fake_serial, lines, fs=10.0)
    windows = src.stream(0.5)
    np.testing.assert_array_equal(next(windows), np.arange(5.0))
    np.testing.assert_array_equal(next(windows), np.arange(5.0, 10.0))


def test_serial_source_rejects_negative_duration(fake_serial):
    src, _ = make_source(fake_serial, [])
    with pytest.raises(ValueError, match="seconds"):
        src.read(-1.0)


def test_serial_source_closes_the_port_after_a_with_block(fake_serial):
    with SerialSource("/dev/ttyUSB0") as src:
        assert isinstance(src, SerialSource)
        port = fake_serial.instances[-1]
        assert not port.closed
    assert port.closed


def test_serial_source_closes_the_port_when_the_with_block_fails(fake_serial):
    with pytest.raises(RuntimeError), SerialSource("/dev/ttyUSB0"):
        raise RuntimeError("boom")
    assert fake_serial.instances[-1].closed


def test_simulated_eeg_works_in_a_with_block():
    with SimulatedEEG(fs=100.0) as eeg:
        assert eeg.read(1.0).shape == (100,)


@pytest.mark.parametrize("seconds, fs, expected", [(2.3, 100.0, 230), (0.7, 128.0, 89), (4.1, 100.0, 410)])
def test_simulator_does_not_drop_a_sample_to_float_rounding(seconds, fs, expected):
    # e.g. 2.3 * 100 == 229.99999999999997, which int() would truncate to 229
    assert SimulatedEEG(fs=fs).read(seconds).shape == (expected,)


def test_n_samples_never_rounds_up_a_partial_sample():
    from ekagra.sources import n_samples

    assert n_samples(2.3, 100.0) == 230
    assert n_samples(0.019, 100.0) == 1  # 1.9 samples: only one fits
    assert n_samples(0.0, 250.0) == 0


def test_serial_source_does_not_drop_a_sample_to_float_rounding(fake_serial):
    lines = [f"{v}\n".encode() for v in range(230)]
    src, port = make_source(fake_serial, lines, fs=100.0)
    assert src.read(2.3).shape == (230,)
    assert port.lines == []


def test_simulated_stream_keeps_time_with_the_clock():
    windows = SimulatedEEG(fs=100.0, seed=0).stream(2.3)
    assert sum(next(windows).size for _ in range(10)) == 2300


def test_serial_source_discards_queued_lines_and_the_cut_one(fake_serial):
    src, port = make_source(fake_serial, [b"1", b"2", b"3", b"48", b"2049", b"2050"], fs=2.0)
    port.queued = 3
    src.discard_pending()  # b"48" is what was left of a line cut by the reset
    np.testing.assert_allclose(src.read(1.0), [2049, 2050])


def test_simulator_discard_pending_is_harmless():
    src = SimulatedEEG(100.0, seed=1)
    src.discard_pending()
    assert src.read(1.0).shape == (100,)


class UnpluggedSerial(FakeSerial):
    """A port whose cable is pulled after `good` lines, like pyserial's SerialException."""

    good = 3

    def readline(self) -> bytes:
        if self.good <= 0:
            raise OSError("device reports readiness to read but returned no data (device disconnected?)")
        self.good -= 1
        return b"2048\n"

    def reset_input_buffer(self) -> None:
        if self.good <= 0:
            raise OSError("device disconnected")


def test_serial_source_turns_pulled_cable_into_connection_error(fake_serial, monkeypatch):
    monkeypatch.setattr(sys.modules["serial"], "Serial", UnpluggedSerial)
    src = SerialSource("/dev/ttyUSB0", fs=10.0)
    with pytest.raises(ConnectionError, match="lost the serial port /dev/ttyUSB0") as info:
        src.read(1.0)
    assert isinstance(info.value.__cause__, OSError)
    with pytest.raises(ConnectionError, match="USB cable"):
        src.discard_pending()


def test_cli_live_reports_pulled_cable_without_traceback(fake_serial, monkeypatch, tmp_path, capsys):
    from ekagra.cli import main

    monkeypatch.setattr(sys.modules["serial"], "Serial", UnpluggedSerial)
    out = tmp_path / "session.csv"
    assert main(["live", "--port", "/dev/ttyUSB0", "--csv", str(out)]) == 1
    assert "lost the serial port /dev/ttyUSB0" in capsys.readouterr().err
    assert fake_serial.instances[-1].closed  # port released for the next run
    assert out.read_text().startswith("window,")  # CSV header kept, file closed cleanly


def test_cli_calibrate_reports_pulled_cable_and_saves_nothing(fake_serial, monkeypatch, tmp_path, capsys):
    from ekagra.cli import main

    monkeypatch.setattr(sys.modules["serial"], "Serial", UnpluggedSerial)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    out = tmp_path / "asha.json"
    assert main(["calibrate", "--port", "/dev/ttyUSB0", "--seconds", "2", "--out", str(out)]) == 1
    assert "lost the serial port" in capsys.readouterr().err
    assert not out.exists()
