"""Print telemetry reported by the PICO MCU."""

import argparse
import sys
from pathlib import Path

from serial import SerialException

from pico_py.mcu import Mcu, McuRanges


def _load_ranges(path: Path) -> McuRanges:
    try:
        import yaml
    except ImportError as error:
        raise ValueError("--ranges-file requires PyYAML (python3 -m pip install PyYAML)") from error

    try:
        with path.open(encoding="utf-8") as stream:
            config = yaml.safe_load(stream)
    except yaml.YAMLError as error:
        raise ValueError(f"invalid YAML in {path}: {error}") from error

    if not isinstance(config, dict) or "mcu_ranges" not in config:
        raise ValueError(f"{path} must contain an mcu_ranges mapping")
    return McuRanges.from_mapping(config["mcu_ranges"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", help="serial port, for example /dev/ttyUSB0 or COM3")
    parser.add_argument("--baudrate", type=int, required=True, help="serial baud rate used by the MCU")
    parser.add_argument("--ranges-file", type=Path, metavar="YAML", help="optional MCU range overrides")
    args = parser.parse_args()

    try:
        ranges = _load_ranges(args.ranges_file) if args.ranges_file is not None else None
    except (OSError, ValueError) as error:
        parser.error(str(error))

    try:
        with Mcu(args.port, args.baudrate, ranges=ranges) as mcu:
            while True:
                data = mcu.read_data()
                motor = data.motor[0] if data.motor[0].valid else "invalid"
                board = data.board if data.board.valid else "invalid"
                battery = data.battery if data.battery.valid else "invalid"
                remote = data.remote if data.remote.valid else "invalid"
                print(f"motor[0]={motor} | board={board} | battery={battery} | remote={remote}", flush=True)
    except KeyboardInterrupt:
        return 0
    except (SerialException, TimeoutError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
