"""The Linux gate (D52, plan L6): a simulated call on a private PulseAudio server, with the real ONNX model.

`make test-linux` runs these tests. In a Claude Code cloud session, or with `SMOLSCRIBE_LINUX_AUDIO=1`, a missing tool
or model fails the run. Elsewhere it skips them.
"""

import os
import sys
from pathlib import Path

import pytest

from smolscribe import platform
from smolscribe.asr.cache import model_on_disk
from smolscribe.asr.catalog import VOICES
from tests.capture.pulse_server import HAS_PULSEAUDIO, pulse_server  # noqa: F401  (fixture)

# The tests set HOME to a temporary folder. The model stays in the real Hugging Face cache.
HUB_CACHE = os.environ.setdefault("HF_HUB_CACHE", str(Path("~/.cache/huggingface/hub").expanduser()))

REQUIRED = os.environ.get("CLAUDE_CODE_REMOTE") == "true" or os.environ.get("SMOLSCRIBE_LINUX_AUDIO") == "1"
SETUP = "Run: sh scripts/linux-test-setup.sh"
ASR_MODELS = [
    (platform.LINUX.backend, platform.LINUX.default_model),
    ("onnx-nemotron", "onnx-community/nemotron-3.5-asr-streaming-0.6b-onnx-int4"),
]
"""Each model records the call (D60)."""


def missing() -> str | None:
    if not sys.platform.startswith("linux"):
        return "needs Linux"
    if not HAS_PULSEAUDIO:
        return f"needs pulseaudio and pulseaudio-utils. {SETUP}"
    for model in [*(model for _, model in ASR_MODELS), VOICES.repo]:
        if not model_on_disk(model):
            return f"needs the model {model}. {SETUP}"
    return None


def pytest_runtest_setup(item: pytest.Item) -> None:
    """A hook, not a fixture: it must run before the session-scoped `pulse_server` starts PulseAudio."""
    reason = missing()
    if reason is not None:
        if REQUIRED and reason != "needs Linux":
            pytest.fail(reason)
        pytest.skip(reason)


@pytest.fixture(autouse=True)
def linux(monkeypatch: pytest.MonkeyPatch) -> platform.Profile:
    monkeypatch.setattr(platform, "profile", lambda: platform.LINUX)
    return platform.LINUX
