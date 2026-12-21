"""Decode the binary WebSocket packets sent by `firmware/ekagra_wifi`.

Each packet is a run of little-endian uint16 values (see docs/architecture.md):

    [seq, 0, 0, rssi, n, sample_1 ... sample_n]

`seq` counts packets and wraps from 65535 to 0, `rssi` is the phone's Wi-Fi
signal in dBm stored as an int16, and the samples are raw 12-bit ADC values.

This module only parses bytes, so it needs no network library and can be used
on recordings, in tests and by `ekagra.sources.EkagraWebSocket` alike.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

HEADER_WORDS = 5
MAX_ADC = 4095


class PacketError(ValueError):
    """Raised when bytes are not a valid `ekagra_wifi` sample packet."""


@dataclass(frozen=True)
class Packet:
    seq: int
    rssi_dbm: int
    samples: np.ndarray  # raw ADC values as float64, DC offset not removed


def decode_packet(data: bytes | bytearray | memoryview) -> Packet:
    """Parse one binary WebSocket message from the headset.

    Raises:
        PacketError: if the message is truncated, has an odd length, declares a
            sample count that does not match its size, or holds values above
            the 12-bit ADC range (a sign of a corrupted or foreign message).
    """
    raw = bytes(data)
    if len(raw) % 2:
        raise PacketError(f"packet length must be even (uint16 words), got {len(raw)} bytes")
    words = np.frombuffer(raw, dtype="<u2")
    if words.size < HEADER_WORDS:
        raise PacketError(f"packet too short: {words.size} words, header needs {HEADER_WORDS}")
    seq, _, _, rssi, n = (int(w) for w in words[:HEADER_WORDS])
    if words.size - HEADER_WORDS != n:
        raise PacketError(f"header says {n} samples but packet holds {words.size - HEADER_WORDS}")
    samples = words[HEADER_WORDS:]
    if n and samples.max() > MAX_ADC:
        raise PacketError(f"sample {int(samples.max())} is outside the 12-bit ADC range 0-{MAX_ADC}")
    rssi_dbm = rssi - 0x10000 if rssi >= 0x8000 else rssi
    return Packet(seq=seq, rssi_dbm=rssi_dbm, samples=samples.astype(np.float64))


def lost_packets(prev_seq: int | None, seq: int) -> int:
    """Number of packets missing between `prev_seq` and `seq`, allowing for the uint16 wrap.

    Returns 0 for the first packet (`prev_seq is None`) and for consecutive ones.
    """
    if prev_seq is None:
        return 0
    return (seq - prev_seq - 1) % 0x10000
