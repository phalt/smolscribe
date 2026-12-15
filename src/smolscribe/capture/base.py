from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from smolscribe import platform
from smolscribe.model import Check

DEFAULT_DEVICE = "default"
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


def _pulse(device: str) -> AudioSource:
    from smolscribe.capture.pulse import mic

    return mic(device)


def _pulse_monitor(device: str) -> AudioSource:
    from smolscribe.capture.pulse import call

    return call()


SOURCES: dict[str, Callable[[str], AudioSource]] = {
    "sounddevice": _sounddevice,
    "coreaudio-tap": _coreaudio_tap,
    "pulse": _pulse,
    "pulse-monitor": _pulse_monitor,
}


def open_source(name: str, device: str = DEFAULT_DEVICE) -> AudioSource:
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


def _pulse_checks(device: str) -> list[Check]:
    from smolscribe.capture.pulse import mic_checks

    return mic_checks(device)


def _pulse_monitor_checks(device: str) -> list[Check]:
    from smolscribe.capture.pulse import monitor_checks

    return monitor_checks()


def _sounddevice_inputs() -> list[str]:
    from smolscribe.capture.mic import input_devices

    return input_devices()


def _sounddevice_speakers() -> bool:
    from smolscribe.capture.mic import speakers_on

    return speakers_on()


def _pulse_inputs() -> list[str]:
    from smolscribe.capture.pulse import input_devices

    return input_devices()


def _pulse_speakers() -> bool:
    from smolscribe.capture.pulse import speakers_on

    return speakers_on()


INPUTS: dict[str, Callable[[], list[str]]] = {"sounddevice": _sounddevice_inputs, "pulse": _pulse_inputs}
"""Mic names for the Settings picker, by the mic source name in the platform profile."""
SPEAKERS: dict[str, Callable[[], bool]] = {"sounddevice": _sounddevice_speakers, "pulse": _pulse_speakers}
"""True when the output is the speakers, by the mic source name in the platform profile."""


def _mic_source() -> str:
    """The platform's mic source, supported or not, so a Linux machine never asks PortAudio. An unknown platform
    gets the Mac's.
    """
    return (platform.profile() or platform.MAC).sources["mic"]


def input_devices() -> list[str]:
    return INPUTS[_mic_source()]()


def speakers_on() -> bool:
    return SPEAKERS[_mic_source()]()


CHECKS: dict[str, Callable[[str], list[Check]]] = {
    "sounddevice": _sounddevice_checks,
    "coreaudio-tap": _coreaudio_tap_checks,
    "pulse": _pulse_checks,
    "pulse-monitor": _pulse_monitor_checks,
}
"""Each adapter's own checks, for `doctor` (handoff 19.2)."""
