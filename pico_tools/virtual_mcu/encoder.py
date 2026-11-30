"""Independent PICO telemetry encoder for the virtual MCU."""

from binascii import crc32
from math import floor, isfinite
from struct import pack

MOTOR_COUNT = 32
MOTOR_SIZE = 8
MASK_SIZE = 4
DEVICE_BLOCK_SIZE = 19
TELEMETRY_TYPE = 0x01


def measure(key, label, unit, offset, size, lower, upper, default, step):
    return dict(key=key, label=label, kind="measure", unit=unit, offset=offset,
                size=size, minimum=lower, maximum=upper, default=default, step=step)


def integer(key, label, offset, lower, upper, default, unit=""):
    return dict(key=key, label=label, kind="integer", offset=offset, size=1,
                minimum=lower, maximum=upper, default=default, unit=unit, step=1)


def bits(key, label, kind, offset, width, *, size=1, shift=0, default=0, labels=()):
    return dict(key=key, label=label, kind=kind, offset=offset, size=size,
                width=width, shift=shift, default=default, labels=labels)


GROUPS = {
    "motor": [
        measure("position", "位置", "rad", 0, 2, -12.57, 12.57, 0, 0.01),
        measure("speed", "速度", "rad/s", 2, 2, -35, 35, 0, 0.1),
        measure("torque", "反馈力矩", "N·m", 4, 2, -50, 50, 0, 0.1),
        measure("temperature", "温度", "°C", 6, 1, -30, 225, 30, 1),
        bits("state", "运行状态", "choice", 7, 2, default=2, labels=("复位", "标定", "运行", "保留")),
        bits("error", "故障码", "flags", 7, 6, shift=2),
        bits("valid", "反馈有效", "switch", 0, 1, default=False),
    ],
    "board": [
        measure("input_voltage", "板端输入电压", "V", 0, 1, 20, 65, 48, 0.1),
        measure("motor_voltage", "电机母线电压", "V", 1, 1, 0, 75, 48, 0.1),
        measure("current", "电流", "A", 2, 2, 0, 50, 5, 0.1),
        measure("temperature", "温度", "°C", 4, 1, -30, 225, 35, 1),
        bits("error", "故障码", "flags", 5, 15, size=2),
        bits("state", "供电状态", "flags", 18, 4, shift=4, default=15,
             labels=("12 V", "预充电", "VMBUS", "24 V")),
        bits("valid", "反馈有效", "switch", 18, 1, shift=3, default=True),
    ],
    "battery": [
        measure("voltage", "电池电压", "V", 7, 1, 0, 75, 48, 0.1),
        measure("current", "充放电电流", "A", 8, 2, -50, 50, -5, 0.1),
        integer("soc", "剩余电量", 10, 0, 100, 75, "%"),
        measure("temperature", "最高探头温度", "°C", 11, 1, -30, 225, 32, 1),
        bits("protection", "保护码", "flags", 12, 16, size=2),
        bits("valid", "反馈有效", "switch", 18, 1, shift=2, default=True),
    ],
    "remote": [
        *(integer(f"ch{channel}", f"通道 {channel}", 13 + channel, -100, 100, 0, "%")
          for channel in range(1, 5)),
        bits("valid", "反馈有效", "switch", 18, 1, shift=1, default=True),
    ],
}


def defaults():
    motors = []
    for index in range(MOTOR_COUNT):
        motor = {field["key"]: field["default"] for field in GROUPS["motor"]}
        motor["valid"] = index in (0, 31)
        motors.append(motor)
    state = {"motor": motors}
    for group in ("board", "battery", "remote"):
        state[group] = {field["key"]: field["default"] for field in GROUPS[group]}
    return state


def field_code(field, value):
    kind = field["kind"]
    if kind == "switch":
        if type(value) is not bool:
            raise ValueError("expected a boolean")
        return int(value)
    if kind in ("flags", "choice"):
        if type(value) is not int or not 0 <= value < 1 << field["width"]:
            raise ValueError("invalid bit field value")
        return value

    lower = field["minimum"]
    upper = field["maximum"]
    if kind == "integer":
        if type(value) is not int or not lower <= value <= upper:
            raise ValueError(f"expected an integer from {lower} to {upper}")
        return value & 0xFF

    max_code = (1 << (8 * field["size"])) - 1
    if value == "below":
        return 0
    if value == "above":
        return max_code
    if type(value) not in (float, int) or not lower <= value <= upper or not isfinite(value):
        raise ValueError(f"expected a value from {lower} to {upper}")
    return 1 + floor((value - lower) / (upper - lower) * (max_code - 2) + 0.5)


def encode_payload(state):
    if not isinstance(state, dict):
        raise ValueError("expected a state object")
    motors = state.get("motor")
    if not isinstance(motors, list) or len(motors) != MOTOR_COUNT:
        raise ValueError("expected exactly 32 motors")

    motor_mask = 0
    for index, motor in enumerate(motors):
        if not isinstance(motor, dict) or type(motor.get("valid")) is not bool:
            raise ValueError(f"motor[{index}].valid: expected a boolean")
        if motor["valid"]:
            motor_mask |= 1 << index

    motor_offset = MASK_SIZE + DEVICE_BLOCK_SIZE
    payload = bytearray(motor_offset + MOTOR_SIZE * motor_mask.bit_count())
    payload[:MASK_SIZE] = motor_mask.to_bytes(MASK_SIZE, "big")
    for group, fields in GROUPS.items():
        devices = motors if group == "motor" else [state.get(group)]
        for device in devices:
            if not isinstance(device, dict):
                raise ValueError(f"expected an object for {group}")
            base_offset = motor_offset if group == "motor" else MASK_SIZE
            for field in fields:
                key = field["key"]
                try:
                    code = field_code(field, device[key])
                except (KeyError, ValueError) as error:
                    raise ValueError(f"{group}.{key}: {error}") from error
                if group == "motor" and (key == "valid" or not device["valid"]):
                    continue
                offset = base_offset + field["offset"]
                shift = field.get("shift", 0)
                encoded = (code << shift).to_bytes(field["size"], "big")
                for byte_offset, item in enumerate(encoded, offset):
                    payload[byte_offset] |= item
            if group == "motor" and device["valid"]:
                motor_offset += MOTOR_SIZE
    return bytes(payload)


def encode_frame(payload, frame_id):
    header = pack(">BHHB", 1, frame_id, len(payload), TELEMETRY_TYPE)
    return header + pack(">I", crc32(header)) + payload + pack(">I", crc32(payload))
