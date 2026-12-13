import pytest

from smolscribe import platform


def test_the_supported_mac_gets_the_mic_and_the_tap(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "darwin-arm64")
    assert platform.default_sources() == {"mic": "sounddevice", "system": "coreaudio-tap"}


def test_any_other_machine_gets_a_clear_error(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "linux-x86_64")
    with pytest.raises(platform.UnsupportedPlatformError, match="only on darwin-arm64, not linux-x86_64"):
        platform.default_sources()
