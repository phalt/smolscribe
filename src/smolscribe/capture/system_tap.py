"""The macOS output mix through a Core Audio process tap (D1). Needs macOS 14.2 and the System Audio Recording
permission. Without the permission, macOS sends zeros and no error.
"""

import ctypes
from collections.abc import Callable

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


TCC = "/System/Library/PrivateFrameworks/TCC.framework/Versions/A/TCC"
CORE_FOUNDATION = "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
UTF8 = 0x08000100


def preflight() -> int | None:
    """Private TCC call (D41), as in insidegui/AudioCap: 0 allowed, 1 denied, else not asked yet. None if it fails."""
    try:
        cf = ctypes.CDLL(CORE_FOUNDATION)
        access = ctypes.CDLL(TCC).TCCAccessPreflight
    except (OSError, AttributeError):
        return None
    access.restype = ctypes.c_long
    access.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    cf.CFStringCreateWithCString.restype = ctypes.c_void_p
    cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
    cf.CFRelease.argtypes = [ctypes.c_void_p]
    service = cf.CFStringCreateWithCString(None, b"kTCCServiceAudioCapture", UTF8)
    try:
        return access(service, None)
    finally:
        cf.CFRelease(service)


def checks(read: Callable[[], int | None] = preflight) -> list[Check]:
    match read():
        case 0:
            return [Check("System audio", "ok", "Allowed")]
        case 1:
            return [Check("System audio", "warn", "Not allowed", TAP_FIX)]
        case None:
            return [Check("System audio", "info", "Not checked", TAP_FIX)]
        case _:
            return [Check("System audio", "info", "Not asked yet", TAP_FIX)]
