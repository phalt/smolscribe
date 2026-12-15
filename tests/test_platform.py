from dataclasses import replace

import pytest

from smolscribe import platform
from smolscribe.asr.base import TRANSCRIBERS
from smolscribe.capture.base import CHECKS, SOURCES


def test_the_supported_mac_gets_the_mic_and_the_tap(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "darwin-arm64")
    assert platform.require_supported() is platform.MAC
    assert platform.default_sources() == {"mic": "sounddevice", "system": "coreaudio-tap"}
    assert platform.config_profile().backend == "parakeet-mlx"


def test_linux_has_a_profile_that_is_not_on_yet(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "linux-x86_64")
    assert platform.profile() is platform.LINUX
    assert platform.LINUX.sources == {"mic": "pulse", "system": "pulse-monitor"}
    assert platform.LINUX.backend == "onnx-parakeet"
    with pytest.raises(platform.UnsupportedPlatformError, match="does not support linux-x86_64 yet"):
        platform.default_sources()


def test_until_linux_is_on_config_uses_the_mac_rules(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "linux-x86_64")
    assert platform.config_profile() is platform.MAC


@pytest.mark.parametrize("check", [platform.default_sources, platform.require_supported])
def test_an_unknown_machine_gets_a_clear_error(monkeypatch: pytest.MonkeyPatch, check):
    monkeypatch.setattr(platform, "machine", lambda: "linux-aarch64")
    with pytest.raises(platform.UnsupportedPlatformError, match="only on darwin-arm64, not linux-aarch64"):
        check()
    assert platform.profile() is None
    assert platform.config_profile() is platform.MAC


def test_a_supported_linux_uses_its_own_config_rules(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "linux-x86_64")
    monkeypatch.setitem(platform.PROFILES, "linux-x86_64", replace(platform.LINUX, supported=True))
    assert platform.config_profile().backend == "onnx-parakeet"


def test_the_mac_names_are_in_the_registries():
    assert set(platform.MAC.sources.values()) <= set(SOURCES) & set(CHECKS)
    assert set(platform.MAC.backends) <= set(TRANSCRIBERS)


@pytest.mark.xfail(strict=True, reason="L2 adds pulse and pulse-monitor. Remove this mark in L2.")
def test_the_linux_sources_are_in_the_registries():
    assert set(platform.LINUX.sources.values()) <= set(SOURCES) & set(CHECKS)


@pytest.mark.xfail(strict=True, reason="L3 adds onnx-parakeet. Remove this mark in L3.")
def test_the_linux_backend_is_in_the_registry():
    assert set(platform.LINUX.backends) <= set(TRANSCRIBERS)
