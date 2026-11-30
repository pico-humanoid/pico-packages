"""Decode Jetson MIT command frames for the virtual MCU."""

from binascii import crc32
from struct import Struct

from encoder import MASK_SIZE, MOTOR_COUNT

_SOF = b"\x01"
_MIT_TYPE = 0x02
_HEADER = Struct(">BHHBI")
_CRC = Struct(">I")
_RECORD = Struct(">5H")
_MAX_CODE = (1 << 16) - 1
_RANGES = (
    ("k_p", 0, 500),
    ("k_d", 0, 5),
    ("q_r", -12.57, 12.57),
    ("dq_r", -13, 13),
    ("tau_ff", -14, 14),
)


def _decode_commands(mask, payload):
    commands = []
    records = iter(_RECORD.iter_unpack(payload[MASK_SIZE:]))
    for motor_id in range(MOTOR_COUNT):
        if mask & (1 << motor_id):
            codes = next(records)
            command = {"motor_id": motor_id}
            for code, (key, lower, upper) in zip(codes, _RANGES):
                command[key] = lower + code / _MAX_CODE * (upper - lower)
            commands.append(command)
    return commands


class MitReceiver:
    def __init__(self):
        self._buffer = bytearray()
        self.rejected = 0

    def feed(self, chunk):
        """Return complete MIT frames, retaining a partial frame for the next read."""
        buffer = self._buffer
        buffer.extend(chunk)
        frames = []
        start = 0
        while (start := buffer.find(_SOF, start)) != -1:
            if len(buffer) - start < _HEADER.size:
                break
            _, frame_id, size, kind, header_crc = _HEADER.unpack_from(buffer, start)
            record_bytes = size - MASK_SIZE
            if (
                kind != _MIT_TYPE
                or not 0 <= record_bytes <= MOTOR_COUNT * _RECORD.size
                or record_bytes % _RECORD.size
            ):
                start += 1
                continue

            payload_start = start + _HEADER.size
            payload_end = payload_start + size
            frame_end = payload_end + _CRC.size
            if crc32(buffer[start:payload_start - _CRC.size]) != header_crc:
                self.rejected += 1
                start += 1
                continue
            if len(buffer) < frame_end:
                break

            expected_crc, = _CRC.unpack_from(buffer, payload_end)
            payload = buffer[payload_start:payload_end]
            if crc32(payload) != expected_crc:
                self.rejected += 1
                start += 1
                continue

            mask = int.from_bytes(payload[:MASK_SIZE], "big")
            if record_bytes == mask.bit_count() * _RECORD.size:
                frames.append(dict(
                    frame_id=frame_id, mask=mask, commands=_decode_commands(mask, payload),
                    frame_hex=buffer[start:frame_end].hex(" "),
                ))
            else:
                self.rejected += 1
            start = frame_end

        if start == -1:
            buffer.clear()
        else:
            del buffer[:start]
        return frames
