"""Every Transcriber passes these tests (handoff §14). With SMOLSCRIBE_LIVE=1 they also run against parakeet-mlx,
which needs the model in the Hugging Face cache.
"""

import os

import numpy as np
import pytest

from smolscribe.asr.base import SAMPLE_RATE, Transcriber, open_transcriber
from tests.asr.fakes import FakeTranscriber

LIVE = os.environ.get("SMOLSCRIBE_LIVE") == "1"


@pytest.fixture(
    scope="module",
    params=[
        "fake",
        pytest.param("parakeet-mlx", marks=pytest.mark.skipif(not LIVE, reason="needs SMOLSCRIBE_LIVE=1 on the Mac")),
    ],
)
def transcriber(request: pytest.FixtureRequest) -> Transcriber:
    return FakeTranscriber() if request.param == "fake" else open_transcriber(request.param)


def test_a_transcriber_names_its_backend_and_model(transcriber: Transcriber):
    assert transcriber.backend
    assert transcriber.model


@pytest.mark.parametrize("seconds", [0.0, 0.001, 5.0])
def test_silence_gives_no_segments(transcriber: Transcriber, seconds: float):
    """D19 writes zeros for a pause, and D2 found that parakeet invents no text on silence."""
    assert transcriber.transcribe(np.zeros(int(seconds * SAMPLE_RATE), dtype=np.float32)) == []


def test_segments_are_in_order_inside_the_audio_and_the_same_on_each_run(transcriber: Transcriber):
    rng = np.random.default_rng(7)
    audio = np.zeros(SAMPLE_RATE * 6, dtype=np.float32)
    audio[SAMPLE_RATE : SAMPLE_RATE * 2] = rng.uniform(-0.5, 0.5, SAMPLE_RATE)
    audio[SAMPLE_RATE * 4 : SAMPLE_RATE * 5] = rng.uniform(-0.5, 0.5, SAMPLE_RATE)
    first = transcriber.transcribe(audio)
    assert first == transcriber.transcribe(audio)
    for segment in first:
        assert 0 <= segment.start <= segment.end <= 6.0
        assert segment.text == segment.text.strip()
    assert [s.start for s in first] == sorted(s.start for s in first)


def test_an_unknown_backend_names_the_known_ones():
    with pytest.raises(ValueError, match="unknown ASR backend 'nope', expected one of parakeet-mlx"):
        open_transcriber("nope")
