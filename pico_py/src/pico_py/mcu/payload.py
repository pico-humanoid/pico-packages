"""Data types and decoder for the PICO MCU telemetry payload."""

from collections.abc import Mapping
from dataclasses import dataclass, fields
from enum import Enum
from math import isfinite
from struct import Struct
from typing import TypeVar

PAYLOAD_SIZE = 279
MOTOR_COUNT = 32

_MOTOR = Struct(">HHHBB")
_VALIDITY = Struct(">I")
_BOARD = Struct(">BBHBH")
_BATTERY = Struct(">BHBBH")
_REMOTE = Struct(">4b")


class OutOfRange(Enum):
    """A measurement encoded with a reserved range marker."""

    BELOW = "below"
    ABOVE = "above"


Measurement = float | OutOfRange
_RangesT = TypeVar("_RangesT", bound="McuRanges")


@dataclass(frozen=True, slots=True)
class McuRanges:
    """Quantization limits, named as in the PICO protocol."""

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
    position: Measurement
    speed: Measurement
    torque: Measurement
    temperature: Measurement
    error: int
    state: int
    valid: bool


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


def _measurement(raw: int, lower: float, upper: float, max_code: int) -> Measurement:
    if raw == 0:
        return OutOfRange.BELOW
    if raw == max_code:
        return OutOfRange.ABOVE
    if raw == max_code - 1:
        return float(upper)
    fraction = (raw - 1) / (max_code - 2)
    return lower + fraction * (upper - lower)


def decode_payload(payload: bytes, *, ranges: McuRanges | None = None) -> McuData:
    """Decode a 279-byte payload obtained from the frame parser."""
    if len(payload) != PAYLOAD_SIZE:
        raise ValueError(f"expected {PAYLOAD_SIZE} payload bytes, got {len(payload)}")
    limits = _DEFAULT_RANGES if ranges is None else ranges
    motor_valid, = _VALIDITY.unpack_from(payload, 256)
    motors = []
    for index in range(MOTOR_COUNT):
        position, speed, torque, temperature, status = _MOTOR.unpack_from(payload, index * _MOTOR.size)
        motors.append(MotorData(
            position=_measurement(position, limits.MIN_POSITION, limits.MAX_POSITION, 0xFFFF),
            speed=_measurement(speed, limits.MIN_SPEED, limits.MAX_SPEED, 0xFFFF),
            torque=_measurement(torque, limits.MIN_TORQUE, limits.MAX_TORQUE, 0xFFFF),
            temperature=_measurement(temperature, limits.MIN_MOTOR_TEMP, limits.MAX_MOTOR_TEMP, 0xFF),
            error=status >> 2,
            state=status & 0x03,
            valid=bool(motor_valid & (1 << index)),
        ))

    status = payload[278]
    input_voltage, motor_voltage, current, temperature, error = _BOARD.unpack_from(payload, 260)
    board = BoardData(
        input_voltage=_measurement(input_voltage, limits.MIN_VBUS, limits.MAX_VBUS, 0xFF),
        motor_voltage=_measurement(motor_voltage, limits.MIN_VMBUS, limits.MAX_VMBUS, 0xFF),
        current=_measurement(current, limits.MIN_BOARD_CURRENT, limits.MAX_BOARD_CURRENT, 0xFFFF),
        temperature=_measurement(temperature, limits.MIN_BOARD_TEMP, limits.MAX_BOARD_TEMP, 0xFF),
        error=error,
        state=status >> 4,
        valid=bool(status & 0x08),
    )
    voltage, current, soc, temperature, protection = _BATTERY.unpack_from(payload, 267)
    battery = BatteryData(
        voltage=_measurement(voltage, limits.MIN_VB, limits.MAX_VB, 0xFF),
        current=_measurement(current, limits.MIN_BAT_CURRENT, limits.MAX_BAT_CURRENT, 0xFFFF),
        soc=soc,
        temperature=_measurement(temperature, limits.MIN_BAT_TEMP, limits.MAX_BAT_TEMP, 0xFF),
        protection=protection,
        valid=bool(status & 0x04),
    )
    remote = RemoteData(*_REMOTE.unpack_from(payload, 274), valid=bool(status & 0x02))
    return McuData(tuple(motors), board, battery, remote)
