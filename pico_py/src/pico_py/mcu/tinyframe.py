"""Encode and receive PICO messages over TinyFrame."""

from binascii import crc32
from struct import Struct

from .payload import is_masked_payload_size, masked_payload_size
from .protocol import MASKED_TELEMETRY_TYPE, MIT_COMMAND_TYPE, TelemetryFrame

_SOF = b"\x01"
_HEADER_FIELDS = Struct(">BHHB")
_HEADER = Struct(">BHHBI")
_CRC = Struct(">I")
_MOTOR_MASK = Struct(">I")


def encode_mit_frame(payload: bytes, *, frame_id: int) -> bytes:
    """Wrap a MIT command payload in a TinyFrame using a Jetson-originated ID."""
    if type(frame_id) is not int or not 0 <= frame_id < 0x8000:
        raise ValueError("frame_id must be in 0..0x7FFF")
    header = _HEADER_FIELDS.pack(_SOF[0], frame_id, len(payload), MIT_COMMAND_TYPE)
    return header + _CRC.pack(crc32(header)) + payload + _CRC.pack(crc32(payload))


class TinyFrameFramer:
    """Extract CRC-checked telemetry payloads from arbitrary serial chunks."""

    def __init__(self) -> None:
        self._buffer = bytearray()

    def feed(self, data: bytes, /) -> list[bytes]:
        """Return the validated TYPE 0x01 payloads in the chunk."""
        buffer = self._buffer
        buffer.extend(data)
        payloads: list[bytes] = []
        start = 0

        while (start := buffer.find(_SOF, start)) != -1:
            if len(buffer) - start < _HEADER.size:
                break

            _, _, length, kind, header_crc = _HEADER.unpack_from(buffer, start)
            header_end = start + _HEADER.size - _CRC.size
            if (
                kind != MASKED_TELEMETRY_TYPE
                or not is_masked_payload_size(length)
                or crc32(buffer[start:header_end]) != header_crc
            ):
                start += 1
                continue
            payload_end = start + _HEADER.size + length
            frame_end = payload_end + _CRC.size
            if len(buffer) < frame_end:
                break
            expected_crc, = _CRC.unpack_from(buffer, payload_end)
            payload = bytes(buffer[start + _HEADER.size:payload_end])
            if crc32(payload) != expected_crc:
                # A truncated frame can contain the start of the next frame.
                start += 1
                continue

            start = frame_end
            mask, = _MOTOR_MASK.unpack_from(payload)
            if length == masked_payload_size(mask):
                payloads.append(payload)

        if start == -1:
            buffer.clear()
        else:
            del buffer[:start]
        return payloads

    def feed_frames(self, data: bytes, /) -> list[TelemetryFrame]:
        """Return validated telemetry payloads with their wire message type."""
        return [TelemetryFrame(MASKED_TELEMETRY_TYPE, payload) for payload in self.feed(data)]

    def reset(self) -> None:
        self._buffer.clear()
