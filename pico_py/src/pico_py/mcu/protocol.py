"""Interface for streaming MCU frame parsers."""

from typing import NamedTuple, Protocol


MASKED_TELEMETRY_TYPE = 0x01
MIT_COMMAND_TYPE = 0x02


class TelemetryFrame(NamedTuple):
    """A validated telemetry payload with its wire message type."""

    frame_type: int
    payload: bytes


class McuFramer(Protocol):
    """Extract PICO telemetry payloads from a serial byte stream."""

    def feed(self, data: bytes, /) -> list[bytes]:
        """Return all complete validated payloads and retain any partial frame."""
        ...

    def reset(self) -> None:
        """Discard all pending input."""
        ...
