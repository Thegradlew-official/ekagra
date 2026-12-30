"""Tests for `EkagraWebSocket` against a small stand-in for the ekagra_wifi server."""

import base64
import hashlib
import socket
import struct
import sys
import threading
import time

import numpy as np
import pytest

from ekagra import EkagraWebSocket


def packet(seq: int, samples: list[int]) -> bytes:
    return struct.pack(f"<{5 + len(samples)}H", seq, 0, 0, 0, len(samples), *samples)


def frame(payload: bytes, opcode: int = 2) -> bytes:
    """Unmasked server frame, laid out like `wsSendBinary()` in ekagra_wifi.ino."""
    n = len(payload)
    head = bytes([0x80 | opcode, n]) if n < 126 else bytes([0x80 | opcode, 126]) + n.to_bytes(2, "big")
    return head + payload


@pytest.fixture
def headset():
    """Factory: serve the given bytes to one client, then hang up or stay silent."""
    server = socket.create_server(("127.0.0.1", 0))
    server.settimeout(5)
    threads = []

    def start(data: bytes, hang_up: bool = False, later: bytes = b"", delay: float = 0.3) -> str:
        def serve():
            conn, _ = server.accept()
            with conn, conn.makefile("rb") as lines:
                key = b""
                while line := lines.readline().strip():
                    if line.startswith(b"Sec-WebSocket-Key:"):  # case-sensitive, as in the firmware
                        key = line[18:].strip()
                sha = hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest()
                conn.sendall(
                    b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                    b"Sec-WebSocket-Accept: " + base64.b64encode(sha) + b"\r\n\r\n" + data
                )
                if later:  # sent after a pause, like samples streamed after the client caught up
                    time.sleep(delay)
                    conn.sendall(later)
                if not hang_up:
                    lines.read(1)  # like the firmware, hang up once the client sends a close frame

        threads.append(threading.Thread(target=serve, daemon=True))
        threads[-1].start()
        return f"ws://127.0.0.1:{server.getsockname()[1]}"

    yield start
    for t in threads:
        t.join(5)
    server.close()


def test_reads_across_packets_and_keeps_the_remainder(headset):
    values = list(range(1000, 1128))
    url = headset(frame(packet(0, values[:64])) + frame(packet(1, values[64:])))  # 64 = firmware maximum
    src = EkagraWebSocket(url, fs=100.0, adc_to_uv=0.5)
    np.testing.assert_allclose(src.read(1.0), np.array(values[:100]) * 0.5)
    np.testing.assert_allclose(src.read(0.25), np.array(values[100:125]) * 0.5)
    assert src.packets_lost == 0
    src.close()


def test_counts_lost_packets_across_the_seq_wrap(headset):
    url = headset(frame(packet(65534, [1])) + frame(packet(1, [2])) + frame(packet(2, [3])))
    src = EkagraWebSocket(url, fs=3.0)
    np.testing.assert_allclose(src.read(1.0), [1, 2, 3])
    assert src.packets_lost == 2
    src.close()


def test_skips_text_and_malformed_messages(headset):
    bad = packet(1, [5, 6])[:-2]
    url = headset(frame(packet(0, [1])) + frame(b"hello", opcode=1) + frame(bad) + frame(packet(2, [3])))
    src = EkagraWebSocket(url, fs=2.0)
    np.testing.assert_allclose(src.read(1.0), [1, 3])
    assert src.packets_lost == 1  # the malformed one
    src.close()


def test_silent_headset_times_out_and_keeps_buffered_samples(headset):
    src = EkagraWebSocket(headset(frame(packet(0, [7, 8]))), fs=4.0, max_silence_s=0.1)
    src._ws.settimeout(0.05)
    with pytest.raises(TimeoutError, match="no EEG samples"):
        src.read(1.0)
    np.testing.assert_allclose(src.read(0.5), [7, 8])
    src.close()


@pytest.mark.parametrize("last", [b"", frame(b"", opcode=8)], ids=["dropped", "close frame"])
def test_disconnect_raises_connection_error(headset, last):
    src = EkagraWebSocket(headset(frame(packet(0, [1])) + last, hang_up=True), fs=2.0)
    with pytest.raises(ConnectionError, match="connection"):
        src.read(1.0)
    src.close()


def test_unreachable_headset_gives_a_wifi_hint():
    with socket.create_server(("127.0.0.1", 0)) as s:
        port = s.getsockname()[1]
    with pytest.raises(ConnectionError, match="Ekagra-XXXX Wi-Fi"):
        EkagraWebSocket(f"ws://127.0.0.1:{port}")


def test_ignores_http_proxy_settings(headset, monkeypatch):
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:1")
    src = EkagraWebSocket(headset(frame(packet(0, [9]))), fs=1.0)
    np.testing.assert_allclose(src.read(1.0), [9])
    src.close()


@pytest.mark.parametrize("url", ["192.168.4.1:81", "http://192.168.4.1", "wss://192.168.4.1", "ws://"])
def test_rejects_urls_that_are_not_plain_websockets(url):
    with pytest.raises(ValueError, match="ws://192.168.4.1:81"):
        EkagraWebSocket(url)


def test_with_block_streams_windows_and_closes(headset):
    url = headset(frame(packet(0, list(range(20)))))
    with EkagraWebSocket(url, fs=10.0) as src:
        windows = src.stream(1.0)
        np.testing.assert_array_equal(next(windows), np.arange(10.0))
        np.testing.assert_array_equal(next(windows), np.arange(10.0, 20.0))
    src.close()  # a second close is harmless


def test_rejects_negative_duration(headset):
    src = EkagraWebSocket(headset(b""))
    with pytest.raises(ValueError, match="seconds"):
        src.read(-1.0)
    src.close()


def test_missing_dependency_names_the_extra(monkeypatch):
    monkeypatch.setitem(sys.modules, "websocket", None)
    with pytest.raises(ImportError, match=r"ekagra\[wifi\]"):
        EkagraWebSocket()


def eeg_packets(n_samples: int, first_seq: int = 0, skip: int | None = None) -> bytes:
    """A 10 Hz wave around mid-scale, as uint16 ADC values in 64-sample packets."""
    t = np.arange(n_samples) / 250.0
    values = (2048 + 400 * np.sin(2 * np.pi * 10 * t)).astype(int).tolist()
    out = b""
    for k, start in enumerate(range(0, n_samples, 64)):
        if k != skip:
            out += frame(packet(first_seq + k, values[start : start + 64]))
    return out


def test_cli_live_ws_scores_a_window(headset, tmp_path, capsys):
    from ekagra.cli import main

    out = tmp_path / "wifi.csv"
    rc = main(["live", "--ws", headset(eeg_packets(512)), "--count", "1", "--csv", str(out)])
    assert rc == 0
    captured = capsys.readouterr()
    assert "relax" in captured.out
    assert "lost" not in captured.err
    assert len(out.read_text().splitlines()) == 2  # header + one window


def test_cli_live_ws_warns_about_lost_packets(headset, capsys):
    from ekagra.cli import main

    rc = main(["live", "--ws", headset(eeg_packets(640, skip=2)), "--count", "1"])
    assert rc == 0
    assert "1 Wi-Fi packet(s) lost" in capsys.readouterr().err


def test_cli_live_ws_exits_cleanly_when_the_headset_hangs_up(headset, capsys):
    from ekagra.cli import main

    rc = main(["live", "--ws", headset(eeg_packets(128), hang_up=True), "--count", "1"])
    assert rc == 1
    err = capsys.readouterr().err
    assert "connection" in err
    assert "Traceback" not in err


def test_cli_live_ws_unreachable_headset_gives_a_wifi_hint(tmp_path, capsys):
    from ekagra.cli import main

    with socket.create_server(("127.0.0.1", 0)) as s:
        port = s.getsockname()[1]
    out = tmp_path / "never.csv"
    rc = main(["live", "--ws", f"ws://127.0.0.1:{port}", "--csv", str(out)])
    assert rc == 1
    assert "Ekagra-XXXX Wi-Fi" in capsys.readouterr().err
    assert not out.exists()  # no empty CSV left behind


def test_cli_live_ws_bad_url_is_a_usage_error(capsys):
    from ekagra.cli import main

    with pytest.raises(SystemExit) as exc:
        main(["live", "--ws", "http://192.168.4.1"])
    assert exc.value.code == 2
    assert "--ws" in capsys.readouterr().err


def test_cli_live_needs_exactly_one_of_port_or_ws(capsys):
    from ekagra.cli import main

    for argv in (["live"], ["live", "--port", "COM3", "--ws"]):
        with pytest.raises(SystemExit) as exc:
            main(argv)
        assert exc.value.code == 2


def test_cli_live_ws_defaults_to_the_headset_address(monkeypatch):
    from ekagra import cli

    seen = {}

    class Stub:
        def __init__(self, url, fs, max_silence_s):
            seen.update(url=url, max_silence_s=max_silence_s)
            raise ConnectionError("stub")

    monkeypatch.setattr(cli, "EkagraWebSocket", Stub)
    assert cli.main(["live", "--ws", "--max-silence", "0"]) == 1
    assert seen == {"url": "ws://192.168.4.1:81", "max_silence_s": None}


def test_does_not_drop_a_sample_to_float_rounding(headset):
    values = list(range(1000, 1064)) * 4  # 256 samples in four firmware-sized packets
    url = headset(b"".join(frame(packet(i, values[64 * i : 64 * (i + 1)])) for i in range(4)))
    with EkagraWebSocket(url, fs=100.0) as src:
        np.testing.assert_allclose(src.read(2.3), values[:230])  # 2.3 * 100 == 229.99999999999997


def test_discard_pending_skips_stale_samples_without_counting_them_lost(headset):
    stale = frame(packet(0, [1, 2])) + frame(packet(1, [3, 4]))
    src = EkagraWebSocket(headset(stale, later=frame(packet(2, [5, 6]))), fs=2.0)
    np.testing.assert_allclose(src.read(0.5), [1])  # leaves [2] buffered
    time.sleep(0.1)  # packet 1 is waiting on the socket
    src.discard_pending()
    np.testing.assert_allclose(src.read(1.0), [5, 6])
    assert src.packets_lost == 0
    src.close()
