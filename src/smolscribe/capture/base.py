from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from smolscribe.model import Check

DEFAULT_DEVICE = "default"
"""The mic device name that means the macOS input device."""
SPEAKERS_WARNING = "Speakers on. Use headphones."

FrameSink = Callable[[bytes], None]
"""Takes mono 16-bit little-endian PCM. A source can call it from any thread, also before `start` returns."""


@dataclass(frozen=True)
class SourceInfo:
    device: str
    sample_rate: int
    warning: str | None = None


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


def _sounddevice(device: str) -> AudioSource:
    from smolscribe.capture.mic import SoundDeviceMic

    return SoundDeviceMic(device)


def _coreaudio_tap(device: str) -> AudioSource:
    from smolscribe.capture.system_tap import CoreAudioTap

    return CoreAudioTap()


SOURCES: dict[str, Callable[[str], AudioSource]] = {
    "sounddevice": _sounddevice,
    "coreaudio-tap": _coreaudio_tap,
}


def open_source(name: str, device: str = DEFAULT_DEVICE) -> AudioSource:
    """`device` names the input device. The system tap has one device only, so it ignores `device`."""
    try:
        factory = SOURCES[name]
    except KeyError:
        raise ValueError(f"unknown audio source {name!r}, expected one of {', '.join(SOURCES)}") from None
    return factory(device)


def _sounddevice_checks(device: str) -> list[Check]:
    from smolscribe.capture.mic import checks

    return checks(device)


def _coreaudio_tap_checks(device: str) -> list[Check]:
    from smolscribe.capture.system_tap import checks

    return checks()


def input_devices() -> list[str]:
    from smolscribe.capture.mic import input_devices

    return input_devices()


def speakers_on() -> bool:
    """True when the macOS output is speakers. Then the mic hears the call, and the transcript has it twice."""
    from smolscribe.capture.mic import speakers_on

    return speakers_on()


CHECKS: dict[str, Callable[[str], list[Check]]] = {
    "sounddevice": _sounddevice_checks,
    "coreaudio-tap": _coreaudio_tap_checks,
}
"""Each adapter's own checks, for `doctor` (handoff 19.2)."""
