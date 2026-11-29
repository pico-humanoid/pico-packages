"""Receive PICO telemetry using the configured TinyFrame wire format."""

from binascii import crc32
from struct import Struct

from .payload import PAYLOAD_SIZE

_SOF = b"\x01"
_TELEMETRY_TYPE = 0x01
_HEADER = Struct(">BHHBI")
_CRC = Struct(">I")
_PAYLOAD_END = _HEADER.size + PAYLOAD_SIZE
_FRAME_SIZE = _PAYLOAD_END + _CRC.size


class TinyFrameFramer:
    """Extract CRC-checked telemetry payloads from arbitrary serial chunks."""

    def __init__(self) -> None:
        self._buffer = bytearray()

    def feed(self, data: bytes, /) -> list[bytes]:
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
                length != PAYLOAD_SIZE
                or kind != _TELEMETRY_TYPE
                or crc32(buffer[start:header_end]) != header_crc
            ):
                start += 1
                continue
            if len(buffer) - start < _FRAME_SIZE:
                break

            payload_end = start + _PAYLOAD_END
            expected_crc, = _CRC.unpack_from(buffer, payload_end)
            payload = bytes(buffer[start + _HEADER.size:payload_end])
            if crc32(payload) == expected_crc:
                payloads.append(payload)
                start += _FRAME_SIZE
            else:
                # A truncated frame can contain the start of the next frame.
                start += 1

        if start == -1:
            buffer.clear()
        else:
            del buffer[:start]
        return payloads

    def reset(self) -> None:
        self._buffer.clear()
