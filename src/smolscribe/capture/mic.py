from collections.abc import Buffer

import sounddevice as sd

from smolscribe.capture.base import DEFAULT_DEVICE, FrameSink, SourceInfo
from smolscribe.model import Check

MIC_FIX = "System Settings > Privacy & Security > Microphone"


class SoundDeviceMic:
    def __init__(self, device: str = DEFAULT_DEVICE) -> None:
        self._device = device
        self._stream: sd.RawInputStream | None = None

    def start(self, sink: FrameSink) -> SourceInfo:
        device, warning = _input(self._device)
        rate = int(device["default_samplerate"])

        def on_audio(indata: Buffer, frames: int, time: object, status: sd.CallbackFlags) -> None:
            sink(bytes(indata))

        self._stream = sd.RawInputStream(
            device=device["index"], samplerate=rate, channels=1, dtype="int16", callback=on_audio
        )
        self._stream.start()
        return SourceInfo(device=str(device["name"]), sample_rate=rate, warning=warning)

    def stop(self) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None


def _input(name: str) -> tuple[dict, str | None]:
    """The named input device. A name that is not connected gives the macOS input device and a warning."""
    default = sd.query_devices(kind="input")
    if name == DEFAULT_DEVICE:
        return default, None
    for device in sd.query_devices():
        if device["name"] == name and device["max_input_channels"] > 0:
            return device, None
    return default, f"No mic {name}. Recording {default['name']}."


def input_devices() -> list[str]:
    """The names of the connected input devices. PortAudio reads the list once, when smolscribe starts."""
    return [str(device["name"]) for device in sd.query_devices() if device["max_input_channels"] > 0]


def speakers_on() -> bool:
    """True when the macOS output device is speakers, so the mic hears the call. macOS names its built-in
    speakers "MacBook Pro Speakers" and a wired headset "External Headphones".
    """
    try:
        return "speaker" in str(sd.query_devices(kind="output")["name"]).casefold()
    except (sd.PortAudioError, ValueError):
        return False


def checks(name: str = DEFAULT_DEVICE) -> list[Check]:
    """Records one second (D29). Without the permission, macOS sends exact zeros and no error."""
    try:
        device, warning = _input(name)
        rate = int(device["default_samplerate"])
        samples = sd.rec(rate, samplerate=rate, channels=1, dtype="int16", device=device["index"], blocking=True)
    except (sd.PortAudioError, ValueError) as error:
        return [Check("Microphone", "warn", f"Does not start: {error}", MIC_FIX)]
    if not samples.any():
        return [Check("Microphone", "warn", "Silent", MIC_FIX)]
    if warning is not None:
        return [Check("Microphone", "warn", warning, "Settings > Capture > Mic")]
    found = [Check("Microphone", "ok", str(device["name"]))]
    if speakers_on():
        found.append(Check("Output", "warn", "Speakers", "Use headphones"))
    return found
