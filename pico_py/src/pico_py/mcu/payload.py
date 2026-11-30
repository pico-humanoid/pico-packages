"""Data types and codecs for PICO MCU payloads."""

from collections.abc import Mapping
from dataclasses import dataclass, fields
from enum import Enum
from math import floor, isfinite
from numbers import Real
from struct import Struct
from typing import TypeVar

from .protocol import MASKED_TELEMETRY_TYPE

MOTOR_COUNT = 32

_MOTOR = Struct(">HHHBB")
_VALIDITY = Struct(">I")
_BOARD = Struct(">BBHBH")
_BATTERY = Struct(">BHBBH")
_REMOTE = Struct(">4b")
_MIT_RECORD = Struct(">5H")
_MIT_MAX_CODE = (1 << 16) - 1
_DEVICE_BLOCK_SIZE = _BOARD.size + _BATTERY.size + _REMOTE.size + 1
MASKED_MIN_PAYLOAD_SIZE = _VALIDITY.size + _DEVICE_BLOCK_SIZE
MASKED_MAX_PAYLOAD_SIZE = MASKED_MIN_PAYLOAD_SIZE + MOTOR_COUNT * _MOTOR.size


def is_masked_payload_size(length: int) -> bool:
    """Check whether a masked payload length can hold whole motor records."""
    return (
        MASKED_MIN_PAYLOAD_SIZE <= length <= MASKED_MAX_PAYLOAD_SIZE
        and (length - MASKED_MIN_PAYLOAD_SIZE) % _MOTOR.size == 0
    )


def masked_payload_size(mask: int) -> int:
    return MASKED_MIN_PAYLOAD_SIZE + _MOTOR.size * mask.bit_count()


class OutOfRange(Enum):
    """A measurement encoded with a reserved range marker."""

    BELOW = "below"
    ABOVE = "above"


Measurement = float | OutOfRange
_RangesT = TypeVar("_RangesT", bound="McuRanges")


@dataclass(frozen=True, slots=True)
class McuRanges:
    """Quantization limits for PICO telemetry and MIT commands."""

    MIN_POSITION: float = -12.57
    MAX_POSITION: float = 12.57
    MIN_SPEED: float = -35
    MAX_SPEED: float = 35
    MIN_TORQUE: float = -50
    MAX_TORQUE: float = 50
    MIN_MOTOR_TEMP: float = -30
    MAX_MOTOR_TEMP: float = 225
    MIN_VBUS: float = 20
    MAX_VBUS: float = 65
    MIN_VMBUS: float = 0
    MAX_VMBUS: float = 75
    MIN_BOARD_CURRENT: float = 0
    MAX_BOARD_CURRENT: float = 50
    MIN_BOARD_TEMP: float = -30
    MAX_BOARD_TEMP: float = 225
    MIN_VB: float = 0
    MAX_VB: float = 75
    MIN_BAT_CURRENT: float = -50
    MAX_BAT_CURRENT: float = 50
    MIN_BAT_TEMP: float = -30
    MAX_BAT_TEMP: float = 225

    # Shared MIT command defaults from the RS10P/RS00 overlap.
    MIN_KP: float = 0
    MAX_KP: float = 500
    MIN_KD: float = 0
    MAX_KD: float = 5
    MIN_QR: float = -12.57
    MAX_QR: float = 12.57
    MIN_DQR: float = -13
    MAX_DQR: float = 13
    MIN_TAU_FF: float = -14
    MAX_TAU_FF: float = 14

    def __post_init__(self) -> None:
        for field in fields(self):
            value = getattr(self, field.name)
            try:
                valid = type(value) in (int, float) and isfinite(value)
            except OverflowError:
                valid = False
            if not valid:
                raise ValueError(f"{field.name} must be a finite number")
        for field in fields(self):
            if field.name.startswith("MIN_"):
                upper_name = "MAX_" + field.name[4:]
                lower = getattr(self, field.name)
                upper = getattr(self, upper_name)
                if lower >= upper or not isfinite(float(upper) - float(lower)):
                    raise ValueError(f"{field.name} and {upper_name} must define a positive finite span")

    @classmethod
    def from_mapping(cls: type[_RangesT], values: Mapping[str, float]) -> _RangesT:
        """Override the defaults with values provided by the application."""
        if not isinstance(values, Mapping):
            raise ValueError("mcu_ranges must be a mapping")
        known = {field.name for field in fields(cls)}
        for key in values:
            if key not in known:
                raise ValueError(f"unknown MCU range parameter: {key!r}")
        return cls(**values)


_DEFAULT_RANGES = McuRanges()


@dataclass(frozen=True, slots=True)
class MotorData:
    """Feedback for one motor number, with None fields if its record is absent."""

    position: Measurement | None
    speed: Measurement | None
    torque: Measurement | None
    temperature: Measurement | None
    error: int | None
    state: int | None
    valid: bool


_MISSING_MOTOR = MotorData(None, None, None, None, None, None, False)


@dataclass(frozen=True, slots=True)
class BoardData:
    input_voltage: Measurement
    motor_voltage: Measurement
    current: Measurement
    temperature: Measurement
    error: int
    state: int
    valid: bool


@dataclass(frozen=True, slots=True)
class BatteryData:
    voltage: Measurement
    current: Measurement
    soc: int
    temperature: Measurement
    protection: int
    valid: bool


@dataclass(frozen=True, slots=True)
class RemoteData:
    ch1: int
    ch2: int
    ch3: int
    ch4: int
    valid: bool


@dataclass(frozen=True, slots=True)
class McuData:
    motor: tuple[MotorData, ...]
    board: BoardData
    battery: BatteryData
    remote: RemoteData


@dataclass(frozen=True, slots=True)
class MitCommand:
    """MIT setpoints in physical units for one motor."""

    k_p: float = 0.0
    k_d: float = 0.0
    q_r: float = 0.0
    dq_r: float = 0.0
    tau_ff: float = 0.0
    valid: bool = False


def encode_mit_payload(
    controller: Mapping[int, MitCommand],
    *,
    ranges: McuRanges | None = None,
) -> bytes:
    """Quantize valid commands with shared limits and pack them in motor number order."""
    if not isinstance(controller, Mapping):
        raise TypeError("controller must be a mapping keyed by motor number")
    for number, command in controller.items():
        if type(number) is not int or not 0 <= number < MOTOR_COUNT:
            raise ValueError(f"motor number must be in 0..{MOTOR_COUNT - 1}: {number!r}")
        if not isinstance(command, MitCommand) or type(command.valid) is not bool:
            raise ValueError(f"motor {number}: expected MitCommand with a boolean valid flag")

    limits = _DEFAULT_RANGES if ranges is None else ranges
    fields_and_limits = (
        ("k_p", limits.MIN_KP, limits.MAX_KP),
        ("k_d", limits.MIN_KD, limits.MAX_KD),
        ("q_r", limits.MIN_QR, limits.MAX_QR),
        ("dq_r", limits.MIN_DQR, limits.MAX_DQR),
        ("tau_ff", limits.MIN_TAU_FF, limits.MAX_TAU_FF),
    )

    mask = 0
    records = bytearray()
    for number, command in sorted(controller.items()):
        if not command.valid:
            continue
        codes = []
        for field, lower, upper in fields_and_limits:
            value = getattr(command, field)
            if isinstance(value, bool) or not isinstance(value, Real) or not lower <= value <= upper:
                raise ValueError(f"motor {number}: {field} must be in {lower}..{upper}")
            fraction = (value - lower) / (upper - lower)
            codes.append(floor(fraction * _MIT_MAX_CODE + 0.5))
        mask |= 1 << number
        records.extend(_MIT_RECORD.pack(*codes))

    return _VALIDITY.pack(mask) + records


def _measurement(raw: int, lower: float, upper: float, max_code: int) -> Measurement:
    if raw == 0:
        return OutOfRange.BELOW
    if raw == max_code:
        return OutOfRange.ABOVE
    if raw == max_code - 1:
        return float(upper)
    fraction = (raw - 1) / (max_code - 2)
    return lower + fraction * (upper - lower)


def decode_payload(
    payload: bytes,
    *,
    ranges: McuRanges | None = None,
    frame_type: int = MASKED_TELEMETRY_TYPE,
) -> McuData:
    """Decode the masked telemetry payload carried by a TYPE 0x01 frame."""
    if frame_type != MASKED_TELEMETRY_TYPE:
        raise ValueError(f"unsupported telemetry frame type: {frame_type:#04x}")
    if not is_masked_payload_size(len(payload)):
        raise ValueError(f"invalid masked telemetry payload length: {len(payload)} bytes")
    motor_valid, = _VALIDITY.unpack_from(payload)
    expected_size = masked_payload_size(motor_valid)
    if len(payload) != expected_size:
        raise ValueError(f"motor mask requires {expected_size} payload bytes, got {len(payload)}")

    board_offset = _VALIDITY.size
    motor_offset = MASKED_MIN_PAYLOAD_SIZE

    limits = _DEFAULT_RANGES if ranges is None else ranges
    motors = []
    for index in range(MOTOR_COUNT):
        if not (motor_valid & (1 << index)):
            motors.append(_MISSING_MOTOR)
            continue
        position, speed, torque, temperature, status = _MOTOR.unpack_from(payload, motor_offset)
        motor_offset += _MOTOR.size
        motors.append(MotorData(
            position=_measurement(position, limits.MIN_POSITION, limits.MAX_POSITION, 0xFFFF),
            speed=_measurement(speed, limits.MIN_SPEED, limits.MAX_SPEED, 0xFFFF),
            torque=_measurement(torque, limits.MIN_TORQUE, limits.MAX_TORQUE, 0xFFFF),
            temperature=_measurement(temperature, limits.MIN_MOTOR_TEMP, limits.MAX_MOTOR_TEMP, 0xFF),
            error=status >> 2,
            state=status & 0x03,
            valid=True,
        ))

    battery_offset = board_offset + _BOARD.size
    remote_offset = battery_offset + _BATTERY.size
    status = payload[remote_offset + _REMOTE.size]
    input_voltage, motor_voltage, current, temperature, error = _BOARD.unpack_from(payload, board_offset)
    board = BoardData(
        input_voltage=_measurement(input_voltage, limits.MIN_VBUS, limits.MAX_VBUS, 0xFF),
        motor_voltage=_measurement(motor_voltage, limits.MIN_VMBUS, limits.MAX_VMBUS, 0xFF),
        current=_measurement(current, limits.MIN_BOARD_CURRENT, limits.MAX_BOARD_CURRENT, 0xFFFF),
        temperature=_measurement(temperature, limits.MIN_BOARD_TEMP, limits.MAX_BOARD_TEMP, 0xFF),
        error=error,
        state=status >> 4,
        valid=bool(status & 0x08),
    )
    voltage, current, soc, temperature, protection = _BATTERY.unpack_from(payload, battery_offset)
    battery = BatteryData(
        voltage=_measurement(voltage, limits.MIN_VB, limits.MAX_VB, 0xFF),
        current=_measurement(current, limits.MIN_BAT_CURRENT, limits.MAX_BAT_CURRENT, 0xFFFF),
        soc=soc,
        temperature=_measurement(temperature, limits.MIN_BAT_TEMP, limits.MAX_BAT_TEMP, 0xFF),
        protection=protection,
        valid=bool(status & 0x04),
    )
    remote = RemoteData(*_REMOTE.unpack_from(payload, remote_offset), valid=bool(status & 0x02))
    return McuData(tuple(motors), board, battery, remote)
