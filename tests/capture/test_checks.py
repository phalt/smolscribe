import importlib
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from smolscribe.model import Check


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
