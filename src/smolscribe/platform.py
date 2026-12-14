import platform
import sys

from smolscribe.model import Channel

SUPPORTED = "darwin-arm64"


class UnsupportedPlatformError(RuntimeError):
    pass


def machine() -> str:
    return f"{sys.platform}-{platform.machine()}"


def default_sources() -> dict[Channel, str]:
    _require_supported()
    return {"mic": "sounddevice", "system": "coreaudio-tap"}


def default_transcriber() -> str:
    _require_supported()
    return "parakeet-mlx"


def _require_supported() -> None:
    if machine() != SUPPORTED:
        raise UnsupportedPlatformError(f"smolscribe v1 runs only on {SUPPORTED}, not {machine()}")
