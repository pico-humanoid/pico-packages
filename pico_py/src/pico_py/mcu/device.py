"""Synchronous serial access to PICO MCU telemetry and commands."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from math import isfinite
from time import monotonic
from types import TracebackType

from serial import Serial, SerialException

from .payload import McuData, McuRanges, MitCommand, decode_payload, encode_mit_payload
from .protocol import McuFramer
from .tinyframe import TinyFrameFramer, encode_mit_frame


class Mcu:
    """Access PICO telemetry and send MIT commands over a serial port."""

    def __init__(
        self,
        port: str,
        baudrate: int,
        *,
        framer: McuFramer | None = None,
        ranges: McuRanges | None = None,
    ) -> None:
        if not isinstance(port, str) or not port.strip():
            raise ValueError("port must be a non-empty serial device name")
        if type(baudrate) is not int or baudrate <= 0:
            raise ValueError("baudrate must be a positive integer")

        self._port = port
        self._baudrate = baudrate
        self._framer = TinyFrameFramer() if framer is None else framer
        self._ranges = ranges
        self._serial: Serial | None = None
        self._next_command_id = 0
        self._pending: deque[bytes] = deque()

    def connect(self) -> bool:
        """Open the serial port without waiting for telemetry."""
        if self._serial is None:
            self._serial = Serial(
                port=self._port, baudrate=self._baudrate, timeout=1.0, write_timeout=0.05
            )
            self._next_command_id = 0
        return True

    def read_frame(self, timeout: float = 1.0) -> bytes:
        """Return the next validated telemetry payload."""
        if not isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be a finite, positive number of seconds")
        connection = self._serial
        if connection is None:
            raise RuntimeError("call connect() before reading from the MCU")

        deadline = monotonic() + timeout
        while not self._pending:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError(f"no valid MCU frame from {self._port} within {timeout:g} s")

            # Read queued bytes in batches, or wait for the first byte when idle.
            queued = connection.in_waiting
            size = min(queued, 4096) if queued else 1
            read_timeout = 0 if queued else remaining
            if connection.timeout != read_timeout:
                connection.timeout = read_timeout
            data = connection.read(size)
            if data:
                self._pending.extend(self._framer.feed(data))

        return self._pending.popleft()

    def read_data(self, timeout: float = 1.0) -> McuData:
        """Read and decode the next telemetry payload."""
        return decode_payload(self.read_frame(timeout), ranges=self._ranges)

    def write_commands(self, controller: Mapping[int, MitCommand]) -> None:
        """Send a complete MIT command frame on the connected TinyFrame port."""
        connection = self._serial
        if connection is None:
            raise RuntimeError("call connect() before writing to the MCU")
        if not isinstance(self._framer, TinyFrameFramer):
            raise RuntimeError("MIT commands require the TinyFrame protocol")

        payload = encode_mit_payload(controller, ranges=self._ranges)
        frame = encode_mit_frame(payload, frame_id=self._next_command_id)
        self._next_command_id = (self._next_command_id + 1) % 0x8000
        written = connection.write(frame)
        if written != len(frame):
            raise SerialException(f"wrote {written} of {len(frame)} bytes to {self._port}")

    def close(self) -> None:
        """Close the serial port and discard pending data."""
        connection = self._serial
        self._serial = None
        self._pending.clear()
        try:
            if connection is not None:
                connection.close()
        finally:
            self._framer.reset()

    def __enter__(self) -> Mcu:
        self.connect()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
