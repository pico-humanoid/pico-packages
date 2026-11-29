"""Interface for streaming MCU frame parsers."""

from typing import Protocol


class McuFramer(Protocol):
    """Extract PICO telemetry payloads from a serial byte stream."""

    def feed(self, data: bytes, /) -> list[bytes]:
        """Return all complete validated payloads and retain any partial frame."""
        ...

    def reset(self) -> None:
        """Discard all pending input."""
        ...
