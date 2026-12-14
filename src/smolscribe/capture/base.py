from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from smolscribe.model import Check

FrameSink = Callable[[bytes], None]
"""Takes mono 16-bit little-endian PCM. A source can call it from any thread, also before `start` returns."""


@dataclass(frozen=True)
class SourceInfo:
    device: str
    sample_rate: int


class Listener(Protocol):
    """Gets a copy of what a track writes, zeros in a pause included. `push` runs on the audio thread, so it must
    be quick.
    """

    def begin(self, sample_rate: int) -> None: ...

    def push(self, now: float, pcm: bytes) -> None: ...


class AudioSource(Protocol):
    def start(self, sink: FrameSink) -> SourceInfo:
        """Start the stream. Raises when the source cannot start."""
        ...

    def stop(self) -> None:
        """Stop the stream. After this returns, the source does not call the sink again."""
        ...


def _sounddevice() -> AudioSource:
    from smolscribe.capture.mic import SoundDeviceMic

    return SoundDeviceMic()


def _coreaudio_tap() -> AudioSource:
    from smolscribe.capture.system_tap import CoreAudioTap

    return CoreAudioTap()


SOURCES: dict[str, Callable[[], AudioSource]] = {
    "sounddevice": _sounddevice,
    "coreaudio-tap": _coreaudio_tap,
}


def open_source(name: str) -> AudioSource:
    try:
        factory = SOURCES[name]
    except KeyError:
        raise ValueError(f"unknown audio source {name!r}, expected one of {', '.join(SOURCES)}") from None
    return factory()


def _sounddevice_checks() -> list[Check]:
    from smolscribe.capture.mic import checks

    return checks()


def _coreaudio_tap_checks() -> list[Check]:
    from smolscribe.capture.system_tap import checks

    return checks()


CHECKS: dict[str, Callable[[], list[Check]]] = {
    "sounddevice": _sounddevice_checks,
    "coreaudio-tap": _coreaudio_tap_checks,
}
"""Each adapter's own checks, for `doctor` (handoff 19.2)."""
