import importlib
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from smolscribe.model import Check

TAP_FIX = "System Settings > Privacy & Security > Screen & System Audio Recording"


class PortAudioError(Exception):
    pass


def fake_sounddevice(samples: np.ndarray | None) -> SimpleNamespace:
    def rec(frames, samplerate, channels, dtype, blocking):
        assert (frames, samplerate, channels, dtype, blocking) == (48000, 48000, 1, "int16", True)
        if samples is None:
            raise PortAudioError("Error opening InputStream")
        return samples

    return SimpleNamespace(
        query_devices=lambda kind: {"name": "MacBook Pro Microphone", "default_samplerate": 48000.0},
        rec=rec,
        PortAudioError=PortAudioError,
    )


@pytest.mark.parametrize(
    ("samples", "expected"),
    [
        (np.array([[0], [3], [-2]], dtype=np.int16), Check("Microphone", "ok", "MacBook Pro Microphone")),
        (
            np.zeros((48000, 1), dtype=np.int16),
            Check("Microphone", "warn", "Silent", "System Settings > Privacy & Security > Microphone"),
        ),
        (
            None,
            Check(
                "Microphone",
                "warn",
                "Does not start: Error opening InputStream",
                "System Settings > Privacy & Security > Microphone",
            ),
        ),
    ],
)
def test_the_mic_check_reads_exact_zeros_as_no_permission(monkeypatch: pytest.MonkeyPatch, samples, expected):
    """D29: without the permission, macOS gives zeros and no error."""
    monkeypatch.setitem(sys.modules, "sounddevice", fake_sounddevice(samples))
    monkeypatch.delitem(sys.modules, "smolscribe.capture.mic", raising=False)
    try:
        assert importlib.import_module("smolscribe.capture.mic").checks() == [expected]
    finally:
        sys.modules.pop("smolscribe.capture.mic", None)


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (0, Check("System audio", "ok", "Allowed")),
        (1, Check("System audio", "warn", "Not allowed", TAP_FIX)),
        (2, Check("System audio", "info", "Not asked yet", TAP_FIX)),
        (None, Check("System audio", "info", "Not checked", TAP_FIX)),
    ],
)
def test_the_tap_check_reads_the_tcc_preflight(monkeypatch: pytest.MonkeyPatch, result, expected):
    """D41: 0 is allowed, 1 is denied, other values mean macOS did not ask yet."""
    monkeypatch.setitem(sys.modules, "catap", SimpleNamespace())
    monkeypatch.delitem(sys.modules, "smolscribe.capture.system_tap", raising=False)
    try:
        system_tap = importlib.import_module("smolscribe.capture.system_tap")
        assert system_tap.checks(lambda: result) == [expected]
    finally:
        sys.modules.pop("smolscribe.capture.system_tap", None)


def test_the_tap_preflight_runs_on_the_mac_and_is_none_elsewhere(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setitem(sys.modules, "catap", SimpleNamespace())
    monkeypatch.delitem(sys.modules, "smolscribe.capture.system_tap", raising=False)
    try:
        result = importlib.import_module("smolscribe.capture.system_tap").preflight()
        if sys.platform == "darwin":
            assert isinstance(result, int)
        else:
            assert result is None
    finally:
        sys.modules.pop("smolscribe.capture.system_tap", None)
