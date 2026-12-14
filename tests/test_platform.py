import pytest

from smolscribe import platform


def test_the_supported_mac_gets_the_mic_the_tap_and_parakeet(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "darwin-arm64")
    assert platform.default_sources() == {"mic": "sounddevice", "system": "coreaudio-tap"}
    assert platform.default_transcriber() == "parakeet-mlx"


@pytest.mark.parametrize("default", [platform.default_sources, platform.default_transcriber])
def test_any_other_machine_gets_a_clear_error(monkeypatch: pytest.MonkeyPatch, default):
    monkeypatch.setattr(platform, "machine", lambda: "linux-x86_64")
    with pytest.raises(platform.UnsupportedPlatformError, match="only on darwin-arm64, not linux-x86_64"):
        default()
