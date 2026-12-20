"""Tests for decoding `firmware/ekagra_wifi` WebSocket packets."""

import struct

import numpy as np
import pytest

from ekagra import Packet, PacketError, decode_packet, lost_packets


def make_packet(seq: int, rssi: int, samples: list[int]) -> bytes:
    """Build bytes exactly as `sendSamples()` in ekagra_wifi.ino lays them out."""
    words = [seq, 0, 0, rssi & 0xFFFF, len(samples), *samples]
    return struct.pack(f"<{len(words)}H", *words)


def test_decodes_header_and_samples():
    p = decode_packet(make_packet(7, -61, [0, 2048, 4095]))
    assert isinstance(p, Packet)
    assert p.seq == 7
    assert p.rssi_dbm == -61
    assert p.samples.dtype == np.float64
    np.testing.assert_array_equal(p.samples, [0, 2048, 4095])


def test_full_64_sample_packet_and_zero_rssi():
    p = decode_packet(make_packet(65535, 0, list(range(64))))
    assert p.seq == 65535
    assert p.rssi_dbm == 0
    assert p.samples.size == 64


def test_empty_packet_is_valid():
    assert decode_packet(make_packet(1, -40, [])).samples.size == 0


def test_accepts_bytearray_and_memoryview():
    raw = make_packet(3, -50, [1, 2])
    assert decode_packet(bytearray(raw)).seq == 3
    assert decode_packet(memoryview(raw)).seq == 3


@pytest.mark.parametrize(
    "raw, match",
    [
        (make_packet(1, 0, [5])[:-1], "even"),
        (b"\x00\x00" * 4, "too short"),
        (make_packet(1, 0, [5, 6])[:-2], "header says 2"),
        (make_packet(1, 0, [5, 6]) + b"\x01\x00", "header says 2"),
        (make_packet(1, 0, [5, 4096]), "12-bit"),
    ],
)
def test_rejects_malformed_packets(raw, match):
    with pytest.raises(PacketError, match=match):
        decode_packet(raw)


def test_packet_error_is_a_value_error():
    assert issubclass(PacketError, ValueError)


@pytest.mark.parametrize(
    "prev, seq, lost",
    [(None, 0, 0), (None, 500, 0), (4, 5, 0), (4, 8, 3), (65535, 0, 0), (65534, 1, 2)],
)
def test_lost_packets_handles_wraparound(prev, seq, lost):
    assert lost_packets(prev, seq) == lost
