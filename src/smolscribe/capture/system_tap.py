"""The macOS output mix through a Core Audio process tap (D1). Needs macOS 14.2 and the System Audio Recording
permission. Without the permission, macOS sends zeros and no error.
"""

import catap

from smolscribe.capture.base import FrameSink, SourceInfo
from smolscribe.capture.pcm import float32_to_int16
from smolscribe.model import Check

TAP_FIX = "System Settings > Privacy & Security > Screen & System Audio Recording"

DEVICE = "Core Audio tap (system output mix)"
_SUPPORTED = {(32, "float"), (16, "signed_integer")}


class CoreAudioTap:
    def __init__(self) -> None:
        self._session: catap.RecordingSession | None = None

    def start(self, sink: FrameSink) -> SourceInfo:
        def on_buffer(buffer: catap.AudioBuffer) -> None:
            data = buffer.data
            sink(float32_to_int16(data) if buffer.format.is_float else data)

        # catap writes its WAV only at stop, so a crash would lose it all (D20).
        session = catap.record_system_audio(mono=True, on_buffer=on_buffer)
        session.start()
        self._session = session
        fmt = session.stream_format
        if fmt is None or fmt.num_channels != 1 or (fmt.bits_per_sample, fmt.sample_type) not in _SUPPORTED:
            self.stop()
            raise RuntimeError(f"unsupported tap format: {fmt}")
        return SourceInfo(device=DEVICE, sample_rate=int(fmt.sample_rate))

    def stop(self) -> None:
        if self._session is not None:
            self._session.stop()
            self._session = None


def checks() -> list[Check]:
    """No public API reads the System Audio Recording permission (D29)."""
    return [Check("System audio", "info", "Not checked", TAP_FIX)]
