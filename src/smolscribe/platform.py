"""Platform detection lives only here (handoff 4.1)."""

import platform
import sys
from dataclasses import dataclass

from smolscribe.model import Channel


@dataclass(frozen=True)
class Profile:
    machine: str
    system: str
    """`sys.platform`."""
    sources: dict[Channel, str]
    """Names in `capture.base.SOURCES`."""
    backends: tuple[str, ...]
    """Names in `asr.base.TRANSCRIBERS`."""
    default_model: str
    silence_fix: str
    url_opener: tuple[str, ...] = ()

    @property
    def backend(self) -> str:
        return self.backends[0]


MAC = Profile(
    machine="darwin-arm64",
    system="darwin",
    sources={"mic": "sounddevice", "system": "coreaudio-tap"},
    backends=("parakeet-mlx", "onnx-nemotron"),
    default_model="mlx-community/parakeet-tdt-0.6b-v3",
    silence_fix=(
        "your terminal app needs the System Audio Recording permission: System Settings, Privacy & Security, "
        "Screen & System Audio Recording, System Audio Recording Only. Then quit and reopen the terminal."
    ),
    url_opener=("open",),
)
LINUX = Profile(
    machine="linux-x86_64",
    system="linux",
    sources={"mic": "pulse", "system": "pulse-monitor"},
    backends=("onnx-parakeet", "onnx-nemotron"),
    default_model="istupakov/parakeet-tdt-0.6b-v3-onnx",
    silence_fix=(
        "the call plays on another output. smolscribe records the default output. Pick the call's output as the "
        "default in the sound settings, then start a new recording."
    ),
    url_opener=("xdg-open",),
)
PROFILES = {p.machine: p for p in (MAC, LINUX)}


class UnsupportedPlatformError(RuntimeError):
    pass


def machine() -> str:
    return f"{sys.platform}-{platform.machine()}"


def profile() -> Profile | None:
    return PROFILES.get(machine())


def config_profile() -> Profile:
    """An unknown machine uses the Mac rules, so `smolscribe --help` and config errors still work there."""
    return profile() or MAC


def default_sources() -> dict[Channel, str]:
    return dict(require_supported().sources)


def require_supported() -> Profile:
    found = profile()
    if found is None:
        raise UnsupportedPlatformError(f"smolscribe runs only on {' and '.join(PROFILES)}, not {machine()}")
    return found
