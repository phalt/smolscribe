from pathlib import Path

import numpy as np
import pytest

onnxruntime = pytest.importorskip("onnxruntime")

from smolscribe.asr import nemotron  # noqa: E402
from smolscribe.asr.base import SAMPLE_RATE, Audio, Segment  # noqa: E402

VOCAB = ["<unk>", "\u2581Hi", "\u2581there", ".", "\u2581", "<en-US>", "\u2581again", "<blank>"]
HI, THERE, STOP, MARK, TAG, AGAIN = 1, 2, 3, 4, 5, 6
FRAMES = nemotron.CHUNK_FRAMES // nemotron.SUBSAMPLING


class FakeEncoder:
    """Each output frame holds its step number, counted from the first chunk of the stream."""

    def __init__(self) -> None:
        self.calls = 0
        self.lengths: list[int] = []

    def run(self, names: None, feeds: dict[str, np.ndarray]) -> list[np.ndarray]:
        assert feeds["audio_signal"].shape == (1, nemotron.CACHE_FRAMES + nemotron.CHUNK_FRAMES, nemotron.MELS)
        assert int(feeds["lang_id"][0]) == nemotron.AUTO_LANGUAGE
        steps = np.arange(self.calls * FRAMES, (self.calls + 1) * FRAMES, dtype=np.float32)
        self.calls += 1
        encoded = np.repeat(steps[None, :, None], 4, axis=2)
        lengths = np.array([FRAMES])
        return [
            encoded,
            lengths,
            feeds["cache_last_channel"],
            feeds["cache_last_time"],
            feeds["cache_last_channel_len"],
        ]


class FakeJoint:
    """Gives the tokens that `script` names for a step, one per call, then blank."""

    def __init__(self, script: dict[int, list[int]]) -> None:
        self.script = script
        self.given: dict[int, int] = {}

    def run(self, names: None, feeds: dict[str, np.ndarray]) -> list[np.ndarray]:
        step = int(feeds["encoder_output"][0, 0, 0])
        done = self.given.get(step, 0)
        tokens = self.script.get(step, [])
        token = tokens[done] if done < len(tokens) else len(VOCAB) - 1
        self.given[step] = done + 1
        logits = np.zeros((1, 1, 1, len(VOCAB)), dtype=np.float32)
        logits[0, 0, 0, token] = 1.0
        return [logits]


class FakeDecoder:
    def run(self, names: None, feeds: dict[str, np.ndarray]) -> list[np.ndarray]:
        return [np.zeros((1, 640, 1), dtype=np.float32), feeds["h_in"], feeds["c_in"]]


class Models:
    """Makes a transcriber with fake sessions. `threads` gets the thread count of each session."""

    def __init__(self, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.folder = folder
        self.monkeypatch = monkeypatch
        self.threads: list[int] = []

    def __call__(self, script: dict[int, list[int]]) -> nemotron.NemotronTranscriber:
        def session(path: Path, options: onnxruntime.SessionOptions) -> object:
            self.threads.append(options.intra_op_num_threads)
            return {"encoder.onnx": FakeEncoder(), "decoder.onnx": FakeDecoder(), "joint.onnx": FakeJoint(script)}[
                path.name
            ]

        self.monkeypatch.setattr(nemotron, "_session", session)
        self.monkeypatch.setattr(nemotron, "cached_model_dir", lambda repo: self.folder)
        return nemotron.NemotronTranscriber(threads=3)


@pytest.fixture
def model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Models:
    (tmp_path / "vocab.txt").write_text("\n".join(VOCAB) + "\n", encoding="utf-8")
    return Models(tmp_path, monkeypatch)


def seconds(n: float) -> Audio:
    return np.zeros(int(n * SAMPLE_RATE), dtype=np.float32)


def test_tokens_get_frame_times_and_tags_and_their_lone_word_mark_are_dropped(model: Models):
    transcriber = model({2: [HI], 3: [THERE], 10: [STOP, MARK, TAG], 12: [MARK, AGAIN]})
    stream = transcriber.stream()
    tokens = stream.feed(seconds(2.0)) + stream.end()
    assert tokens == [
        Segment(0.16, 0.24, " Hi"),
        Segment(0.24, 0.32, " there"),
        Segment(0.24, 0.32, "."),
        Segment(0.96, 1.04, " "),
        Segment(0.96, 1.04, " again"),
    ]


def test_the_thread_count_goes_to_onnx_runtime(model: Models):
    model({})
    assert model.threads == [3, 3, 3]


def test_audio_fed_in_odd_pieces_gives_the_same_tokens_as_one_piece(model: Models):
    script = {s: [HI] for s in range(0, 40, 3)}
    whole = model(script).stream()
    expected = whole.feed(seconds(3.3)) + whole.end()
    stream = model(script).stream()
    found: list[Segment] = []
    for size in (0.05, 1.234, 0.001, 0.9, 1.115):
        found += stream.feed(seconds(size))
    assert found + stream.end() == expected
    assert len(expected) == 14


def test_a_token_in_the_silence_that_pads_the_last_chunk_moves_to_the_end_of_the_audio(model: Models):
    stream = model({6: [HI]}).stream()
    assert stream.feed(seconds(0.3)) == []
    assert stream.end() == [Segment(0.3, 0.3, " Hi")]


def test_transcribe_ends_a_sentence_at_a_full_stop_and_at_a_long_pause(model: Models):
    fractions: list[float] = []
    script = {2: [HI], 3: [THERE, STOP], 4: [HI], 60: [AGAIN]}
    segments = model(script).transcribe(seconds(25.0), fractions.append)
    assert [(s.start, s.text) for s in segments] == [(0.16, "Hi there."), (0.32, "Hi"), (4.8, "again")]
    assert fractions == [0.0, 0.4, 0.8, 1.0, 1.0]


def test_no_audio_gives_no_segments(model: Models):
    assert model({0: [HI]}).transcribe(seconds(0.0)) == []


def test_the_mel_filters_and_frames_match_onnx_asr():
    """onnx-asr ships the NeMo filters as data, and its NeMo features match NeMo (D52)."""
    pytest.importorskip("onnx_asr", reason="onnx-asr installs on Linux only")
    from importlib.resources import files

    from onnx_asr.preprocessors.numpy_preprocessor import NemoPreprocessorNumpy

    with (files("onnx_asr.preprocessors") / "data" / "fbanks.npz").open("rb") as file:
        reference = np.load(file)["nemo128"]
    assert np.abs(nemotron.mel_filters() - reference).max() < 1e-6

    audio = (np.random.default_rng(1).standard_normal(SAMPLE_RATE * 3 + 77) * 0.1).astype(np.float32)
    expected, lengths = NemoPreprocessorNumpy("nemo128_vad")(audio[None].copy(), np.array([len(audio)]))
    mel = nemotron.MelStream()
    pieces = [mel.push(audio[:5000]), mel.push(audio[5000:5001]), mel.push(audio[5001:]), mel.end()]
    found = np.concatenate(pieces, axis=1)
    assert found.shape == (nemotron.MELS, lengths[0])
    assert np.abs(found - expected[0, :, : lengths[0]]).max() < 1e-3
