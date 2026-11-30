"""Send one MIT test command to a PICO MCU."""

import argparse
import sys
from pathlib import Path

from serial import SerialException

from pico_py.mcu import Mcu, MitCommand

from _mcu_ranges import load_ranges


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("motor_id", type=int, help="target motor number (0-31)")
    parser.add_argument("k_p", type=float, nargs="?", default=0.0, help="stiffness (N m/rad)")
    parser.add_argument("k_d", type=float, nargs="?", default=0.0, help="damping (N m s/rad)")
    parser.add_argument("q_r", type=float, nargs="?", default=0.0, help="target position (rad)")
    parser.add_argument("dq_r", type=float, nargs="?", default=0.0, help="target velocity (rad/s)")
    parser.add_argument("tau_ff", type=float, nargs="?", default=0.0, help="feedforward torque (N m)")
    parser.add_argument("--port", required=True, help="serial port, for example /dev/ttyUSB0 or COM3")
    parser.add_argument("--baudrate", type=int, required=True, help="serial baud rate used by the MCU")
    parser.add_argument("--ranges-file", type=Path, metavar="YAML", help="optional MCU range overrides")
    args = parser.parse_intermixed_args()
    if not 0 <= args.motor_id <= 31:
        parser.error("motor_id must be between 0 and 31")

    try:
        ranges = load_ranges(args.ranges_file) if args.ranges_file is not None else None
    except (OSError, ValueError) as error:
        parser.error(str(error))

    command = MitCommand(
        k_p=args.k_p,
        k_d=args.k_d,
        q_r=args.q_r,
        dq_r=args.dq_r,
        tau_ff=args.tau_ff,
        valid=True,
    )
    try:
        with Mcu(args.port, args.baudrate, ranges=ranges) as mcu:
            print(
                f"Sending one MIT frame: port={args.port} baudrate={args.baudrate} "
                f"motor_id={args.motor_id} k_p={command.k_p} k_d={command.k_d} "
                f"q_r={command.q_r} dq_r={command.dq_r} tau_ff={command.tau_ff}",
                flush=True,
            )
            mcu.write_commands({args.motor_id: command})
    except (SerialException, ValueError) as error:
        print(f"MIT write failed: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130

    print("Serial write complete. MCU acknowledgement is unavailable.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
