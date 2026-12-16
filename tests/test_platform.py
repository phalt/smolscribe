import pytest

from smolscribe import platform
from smolscribe.asr.base import TRANSCRIBERS
from smolscribe.capture.base import CHECKS, SOURCES


def test_the_supported_mac_gets_the_mic_and_the_tap(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "darwin-arm64")
    assert platform.require_supported() is platform.MAC
    assert platform.default_sources() == {"mic": "sounddevice", "system": "coreaudio-tap"}
    assert platform.config_profile().backend == "parakeet-mlx"


def test_linux_gets_pulseaudio_and_onnx(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "linux-x86_64")
    assert platform.require_supported() is platform.LINUX
    assert platform.default_sources() == {"mic": "pulse", "system": "pulse-monitor"}
    assert platform.config_profile().backend == "onnx-parakeet"


@pytest.mark.parametrize("check", [platform.default_sources, platform.require_supported])
def test_an_unknown_machine_gets_a_clear_error(monkeypatch: pytest.MonkeyPatch, check):
    monkeypatch.setattr(platform, "machine", lambda: "linux-aarch64")
    with pytest.raises(
        platform.UnsupportedPlatformError, match="only on darwin-arm64 and linux-x86_64, not linux-aarch64"
    ):
        check()
    assert platform.profile() is None
    assert platform.config_profile() is platform.MAC


def test_the_mac_names_are_in_the_registries():
    assert set(platform.MAC.sources.values()) <= set(SOURCES) & set(CHECKS)
    assert set(platform.MAC.backends) <= set(TRANSCRIBERS)


def test_the_linux_sources_are_in_the_registries():
    assert set(platform.LINUX.sources.values()) <= set(SOURCES) & set(CHECKS)


def test_the_linux_backend_is_in_the_registry():
    assert set(platform.LINUX.backends) <= set(TRANSCRIBERS)
