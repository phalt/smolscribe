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
    supported: bool
    """False until Paul runs a real call end to end on the platform (D52 gate)."""

    @property
    def backend(self) -> str:
        return self.backends[0]


MAC = Profile(
    machine="darwin-arm64",
    system="darwin",
    sources={"mic": "sounddevice", "system": "coreaudio-tap"},
    backends=("parakeet-mlx",),
    default_model="mlx-community/parakeet-tdt-0.6b-v3",
    supported=True,
)
LINUX = Profile(
    machine="linux-x86_64",
    system="linux",
    sources={"mic": "pulse", "system": "pulse-monitor"},
    backends=("onnx-parakeet",),
    default_model="istupakov/parakeet-tdt-0.6b-v3-onnx",
    supported=False,
)
PROFILES = {p.machine: p for p in (MAC, LINUX)}


class UnsupportedPlatformError(RuntimeError):
    pass


def machine() -> str:
    return f"{sys.platform}-{platform.machine()}"


def profile() -> Profile | None:
    return PROFILES.get(machine())


def config_profile() -> Profile:
    """A platform that is not supported yet uses the Mac rules, so a Linux CI runner or dev container loads the same
    config files as the Mac.
    """
    found = profile()
    return found if found is not None and found.supported else MAC


def default_sources() -> dict[Channel, str]:
    return dict(require_supported().sources)


def require_supported() -> Profile:
    found = profile()
    if found is None:
        supported = ", ".join(p.machine for p in PROFILES.values() if p.supported)
        raise UnsupportedPlatformError(f"smolscribe runs only on {supported}, not {machine()}")
    if not found.supported:
        raise UnsupportedPlatformError(f"smolscribe does not support {found.machine} yet")
    return found
