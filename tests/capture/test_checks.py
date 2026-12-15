import importlib
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from smolscribe.model import Check

TAP_FIX = "System Settings > Privacy & Security > Screen & System Audio Recording"


class PortAudioError(Exception):
    pass


DEVICES = [
    {"index": 0, "name": "MacBook Pro Microphone", "max_input_channels": 1, "default_samplerate": 48000.0},
    {"index": 1, "name": "MacBook Pro Speakers", "max_input_channels": 0, "default_samplerate": 48000.0},
    {"index": 2, "name": "Paul's AirPods Pro", "max_input_channels": 1, "default_samplerate": 24000.0},
]


def fake_sounddevice(samples: np.ndarray | None, output: str = "External Headphones") -> SimpleNamespace:
    def rec(frames, samplerate, channels, dtype, device, blocking):
        assert (channels, dtype, blocking) == (1, "int16", True)
        assert frames == samplerate == DEVICES[device]["default_samplerate"]
        if samples is None:
            raise PortAudioError("Error opening InputStream")
        return samples

    def query_devices(device=None, kind=None):
        if kind == "input":
            return DEVICES[0]
        if kind == "output":
            return {"index": 1, "name": output, "max_input_channels": 0}
        return DEVICES

    return SimpleNamespace(query_devices=query_devices, rec=rec, PortAudioError=PortAudioError)


def load_mic(monkeypatch: pytest.MonkeyPatch, fake: SimpleNamespace):
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    monkeypatch.delitem(sys.modules, "smolscribe.capture.mic", raising=False)
    return importlib.import_module("smolscribe.capture.mic")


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
    try:
        assert load_mic(monkeypatch, fake_sounddevice(samples)).checks() == [expected]
    finally:
        sys.modules.pop("smolscribe.capture.mic", None)


SOUND = np.array([[0], [3], [-2]], dtype=np.int16)


@pytest.fixture
def unload_mic():
    yield
    sys.modules.pop("smolscribe.capture.mic", None)


def test_the_mic_check_records_the_named_mic(monkeypatch: pytest.MonkeyPatch, unload_mic: None):
    mic = load_mic(monkeypatch, fake_sounddevice(SOUND))
    assert mic.checks("Paul's AirPods Pro") == [Check("Microphone", "ok", "Paul's AirPods Pro")]


def test_a_mic_that_is_not_connected_warns_and_uses_the_macos_input(monkeypatch: pytest.MonkeyPatch, unload_mic: None):
    mic = load_mic(monkeypatch, fake_sounddevice(SOUND))
    warning = "No mic Studio Mic. Recording MacBook Pro Microphone."
    assert mic.checks("Studio Mic") == [Check("Microphone", "warn", warning, "Settings > Capture > Mic")]


def test_speakers_add_an_output_warning(monkeypatch: pytest.MonkeyPatch, unload_mic: None):
    mic = load_mic(monkeypatch, fake_sounddevice(SOUND, output="MacBook Pro Speakers"))
    assert mic.speakers_on()
    assert mic.checks()[1] == Check("Output", "warn", "Speakers", "Use headphones")


def test_headphones_are_not_speakers(monkeypatch: pytest.MonkeyPatch, unload_mic: None):
    assert not load_mic(monkeypatch, fake_sounddevice(SOUND)).speakers_on()


def test_input_devices_lists_only_devices_with_inputs(monkeypatch: pytest.MonkeyPatch, unload_mic: None):
    mic = load_mic(monkeypatch, fake_sounddevice(SOUND))
    assert mic.input_devices() == ["MacBook Pro Microphone", "Paul's AirPods Pro"]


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
