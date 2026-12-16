from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("onnx_asr", reason="onnx-asr installs on Linux only")

from smolscribe.asr import onnx  # noqa: E402
from smolscribe.asr.base import SAMPLE_RATE, Audio  # noqa: E402

BLOCK = SAMPLE_RATE // 2


@dataclass
class Result:
    tokens: list[str]
    timestamps: list[float]
    end_timestamps: list[float] | None


class FakeAsr:
    def __init__(self) -> None:
        self.lengths: list[int] = []

    def recognize(self, waveform: Audio) -> Result:
        self.lengths.append(len(waveform))
        if waveform[0] != 0.0:
            return Result([], [], [])
        tokens, starts = [], []
        for i in range(len(waveform) // BLOCK):
            level = float(waveform[i * BLOCK])
            if level:
                tokens.append(f" w{round(level * 10_000)}")
                starts.append(i * 0.5)
        return Result(tokens, starts, [s + 0.4 for s in starts])


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeAsr:
    asr = FakeAsr()

    class Loaded:
        def with_timestamps(self) -> FakeAsr:
            return asr

    def load_model(*, path: Path, quantization: str) -> Loaded:
        assert quantization == "int8"
        return Loaded()

    monkeypatch.setattr(onnx, "cached_model_dir", lambda model: Path("/cache") / model)
    monkeypatch.setattr(onnx.onnx_asr, "load_model", load_model)
    return asr


def speech(seconds: float, loud_from: float = 0.0) -> Audio:
    blocks = int(seconds * 2)
    levels = np.array([(i + 1) / 10_000 if i * 0.5 >= loud_from else 0.0 for i in range(blocks)], dtype=np.float32)
    return np.repeat(levels, BLOCK)


def test_a_pass_starts_with_silence_and_token_times_leave_it_out(fake: FakeAsr):
    tokens = onnx.OnnxParakeetTranscriber().tokens(speech(2.0))
    assert [(t.start, t.text) for t in tokens] == [(0.0, " w1"), (0.5, " w2"), (1.0, " w3"), (1.5, " w4")]
    assert fake.lengths == [int((2.0 + onnx.PAD_S) * SAMPLE_RATE)]


def test_short_audio_gets_no_pass(fake: FakeAsr):
    assert onnx.OnnxParakeetTranscriber().tokens(np.zeros(10, dtype=np.float32)) == []
    assert fake.lengths == []


def test_long_audio_is_cut_into_overlapping_chunks_and_each_word_is_kept_once(fake: FakeAsr):
    seconds = 300.0
    fractions: list[float] = []
    segments = onnx.OnnxParakeetTranscriber().transcribe(speech(seconds), fractions.append)
    words = " ".join(s.text for s in segments).split()
    assert words == [f"w{i + 1}" for i in range(int(seconds * 2))]
    assert len(fake.lengths) == 3
    assert max(fake.lengths) == int((onnx.CHUNK_S + onnx.PAD_S) * SAMPLE_RATE)
    assert fractions == sorted(fractions)
    assert (fractions[0], fractions[-1]) == (0.0, 1.0)


def test_short_audio_is_one_pass(fake: FakeAsr):
    onnx.OnnxParakeetTranscriber().transcribe(speech(30.0))
    assert len(fake.lengths) == 1
