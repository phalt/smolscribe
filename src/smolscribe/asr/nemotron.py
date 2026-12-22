"""Nemotron 3.5 ASR Streaming through ONNX Runtime on the CPU (D60). The model loads from the Hugging Face cache
only (D18). The feed sizes, the language ids and the decoder loop follow `nemotron_speech.cpp` and
`examples/python/model-asr.py` in microsoft/onnxruntime-genai, which the ONNX export targets.
"""

import os
import re
from pathlib import Path

import numpy as np
import numpy.typing as npt
import onnxruntime

from smolscribe.asr.base import SAMPLE_RATE, Audio, Progress, Segment
from smolscribe.asr.cache import cached_model_dir
from smolscribe.asr.merge import sentences

MODEL = "onnx-community/nemotron-3.5-asr-streaming-0.6b-onnx-int4"
THREADS = max(1, (os.cpu_count() or 1) - 1)
AUTO_LANGUAGE = 101
"""The model finds the language. Fixed languages have ids from 0 (en-US) up."""

N_FFT = 512
WINDOW = 400
HOP = SAMPLE_RATE // 100
MELS = 128
PREEMPHASIS = 0.97
SILENCE = float(np.log(2.0**-24))
"""The log mel value of a silent frame. It pads the first and the last chunk."""
CHUNK_FRAMES = 56
"""560 ms of new mel frames per encoder call. The export takes this size only."""
CACHE_FRAMES = 9
"""Mel frames from the previous chunk that each encoder call gets again."""
SUBSAMPLING = 8
FRAME_S = SUBSAMPLING * HOP / SAMPLE_RATE
MAX_SYMBOLS = 10
LAYERS, CONTEXT, WIDTH, KERNEL = 24, 56, 1024, 8
DECODER_LAYERS, DECODER_WIDTH = 2, 640
TAG = re.compile(r"<[^<>]+>")
"""Language tags such as `<en-US>`, which the model writes into the text after a lone word mark."""
MARKS = re.compile(r"[^\w\s]+")
FEED_S = 10.0
PAUSE_S = 1.5
"""A sentence also ends at a pause this long, because the model can leave out its full stop."""

Floats = npt.NDArray[np.float32]


class NemotronTranscriber:
    backend = "onnx-nemotron"

    def __init__(self, model: str = MODEL, threads: int = THREADS) -> None:
        self.model = model
        folder = cached_model_dir(model)
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        self.encoder = _session(folder / "encoder.onnx", options)
        self.decoder = _session(folder / "decoder.onnx", options)
        self.joint = _session(folder / "joint.onnx", options)
        self.vocab = (folder / "vocab.txt").read_text(encoding="utf-8").splitlines()
        self.blank = len(self.vocab) - 1

    def stream(self) -> "NemotronStream":
        return NemotronStream(self)

    def transcribe(self, audio: Audio, progress: Progress | None = None) -> list[Segment]:
        report = progress or _ignore
        report(0.0)
        stream = self.stream()
        step = int(FEED_S * SAMPLE_RATE)
        tokens: list[Segment] = []
        for start in range(0, len(audio), step):
            tokens += stream.feed(audio[start : start + step])
            report(min(start + step, len(audio)) / len(audio))
        tokens += stream.end()
        report(1.0)
        return [sentence for run in _runs(tokens) for sentence in sentences(run)]


class NemotronStream:
    def __init__(self, model: NemotronTranscriber) -> None:
        self._model = model
        self._mel = MelStream()
        self._frames: list[Floats] = []
        self._cache = np.full((MELS, CACHE_FRAMES), SILENCE, dtype=np.float32)
        self._channel = np.zeros((1, LAYERS, CONTEXT, WIDTH), dtype=np.float32)
        self._time = np.zeros((1, LAYERS, WIDTH, KERNEL), dtype=np.float32)
        self._channel_len = np.zeros(1, dtype=np.int64)
        self._state = np.zeros((DECODER_LAYERS, 1, DECODER_WIDTH), dtype=np.float32)
        self._cell = np.zeros((DECODER_LAYERS, 1, DECODER_WIDTH), dtype=np.float32)
        self._prediction = self._predict(model.blank)
        self._step = 0
        self._samples = 0
        self._held: Segment | None = None
        self._said_until = 0.0

    def feed(self, audio: Audio) -> list[Segment]:
        self._samples += len(audio)
        self._frames.append(self._mel.push(audio))
        return self._encode(last=False)

    def end(self) -> list[Segment]:
        self._frames.append(self._mel.end())
        end = self._samples / SAMPLE_RATE
        tokens = [Segment(min(t.start, end), min(t.end, end), t.text) for t in self._encode(last=True)]
        self._held = None
        return tokens

    def _encode(self, *, last: bool) -> list[Segment]:
        frames = np.concatenate(self._frames, axis=1)
        tokens: list[Segment] = []
        while frames.shape[1] >= CHUNK_FRAMES or (last and frames.shape[1]):
            chunk, frames = frames[:, :CHUNK_FRAMES], frames[:, CHUNK_FRAMES:]
            if chunk.shape[1] < CHUNK_FRAMES:
                chunk = np.pad(chunk, ((0, 0), (0, CHUNK_FRAMES - chunk.shape[1])), constant_values=SILENCE)
            tokens += self._chunk(chunk)
        self._frames = [frames]
        return tokens

    def _chunk(self, chunk: Floats) -> list[Segment]:
        features = np.concatenate([self._cache, chunk], axis=1)
        self._cache = chunk[:, -CACHE_FRAMES:]
        outputs = _run(
            self._model.encoder,
            {
                "audio_signal": features.T[None],
                "length": np.array([features.shape[1]], dtype=np.int64),
                "cache_last_channel": self._channel,
                "cache_last_time": self._time,
                "cache_last_channel_len": self._channel_len,
                "lang_id": np.array([AUTO_LANGUAGE], dtype=np.int64),
            },
        )
        encoded, _, self._channel, self._time, self._channel_len = outputs
        tokens: list[Segment] = []
        for frame in range(encoded.shape[1]):
            start = self._step * FRAME_S
            for _ in range(MAX_SYMBOLS):
                logits = _run(
                    self._model.joint,
                    {"encoder_output": encoded[:, frame : frame + 1], "decoder_output": self._prediction},
                )[0]
                token = int(logits[0, 0, 0].argmax())
                if token == self._model.blank:
                    break
                self._prediction = self._predict(token)
                tokens += self._token(self._model.vocab[token].replace("\u2581", " "), start)
            self._step += 1
        return tokens

    def _token(self, text: str, start: float) -> list[Segment]:
        """A lone word mark waits for the next token, because a language tag drops it. The decoder often gives a full
        stop only when the next speech starts, so a mark takes the time of the word before it.
        """
        held, self._held = self._held, None
        if TAG.fullmatch(text.strip()):
            return []
        if MARKS.fullmatch(text):
            start = self._said_until - FRAME_S
        token = Segment(round(start, 2), round(start + FRAME_S, 2), text)
        if text == " ":
            self._held = token
            return [held] if held else []
        self._said_until = token.end
        return [held, token] if held else [token]

    def _predict(self, token: int) -> Floats:
        output, self._state, self._cell = _run(
            self._model.decoder,
            {"targets": np.array([[token]], dtype=np.int64), "h_in": self._state, "c_in": self._cell},
        )
        return output.transpose(0, 2, 1)


class MelStream:
    """Log mel frames as NeMo makes them (centred STFT, no normalisation), from audio that arrives in pieces. Frame
    `i` is centred on sample `i * HOP`.
    """

    def __init__(self) -> None:
        self._buffer = np.zeros(N_FFT // 2, dtype=np.float32)
        self._last = 0.0
        self._samples = 0
        self._made = 0

    def push(self, audio: Audio) -> Floats:
        if len(audio) == 0:
            return np.zeros((MELS, 0), dtype=np.float32)
        audio = audio.astype(np.float32)
        emphasised = audio - PREEMPHASIS * np.concatenate([[self._last], audio[:-1]]).astype(np.float32)
        self._last = float(audio[-1])
        self._samples += len(audio)
        self._buffer = np.concatenate([self._buffer, emphasised])
        return self._frames(limit=None)

    def end(self) -> Floats:
        self._buffer = np.concatenate([self._buffer, np.zeros(N_FFT // 2, dtype=np.float32)])
        return self._frames(limit=self._samples // HOP)

    def _frames(self, limit: int | None) -> Floats:
        count = 0 if len(self._buffer) < N_FFT else (len(self._buffer) - N_FFT) // HOP + 1
        if limit is not None:
            count = max(0, min(count, limit - self._made))
        if count == 0:
            return np.zeros((MELS, 0), dtype=np.float32)
        windows = np.lib.stride_tricks.sliding_window_view(self._buffer, N_FFT)[::HOP][:count]
        self._buffer = self._buffer[count * HOP :]
        self._made += count
        power = np.abs(np.fft.rfft(windows * _WINDOW, N_FFT)).astype(np.float32) ** 2
        return np.log(power @ _FILTERS + 2.0**-24).astype(np.float32).T


def _runs(tokens: list[Segment]) -> list[list[Segment]]:
    runs: list[list[Segment]] = []
    for token in tokens:
        if runs and token.start - runs[-1][-1].end < PAUSE_S:
            runs[-1].append(token)
        else:
            runs.append([token])
    return runs


def mel_filters(mels: int = MELS, n_fft: int = N_FFT, rate: int = SAMPLE_RATE) -> Floats:
    """Slaney mel filters with Slaney area norm, as `librosa.filters.mel` makes them, shape (n_fft // 2 + 1, mels)."""
    edges = _mel_to_hz(np.linspace(_hz_to_mel(0.0), _hz_to_mel(rate / 2), mels + 2))
    bins = np.linspace(0, rate / 2, n_fft // 2 + 1)
    ramps = edges[:, None] - bins[None, :]
    widths = np.diff(edges)
    lower = -ramps[:-2] / widths[:-1, None]
    upper = ramps[2:] / widths[1:, None]
    weights = np.maximum(0, np.minimum(lower, upper)) * (2.0 / (edges[2:] - edges[:-2]))[:, None]
    return weights.T.astype(np.float32)


_LINEAR_HZ = 200.0 / 3
_LOG_HZ, _LOG_MEL, _LOG_STEP = 1000.0, 15.0, np.log(6.4) / 27.0


def _hz_to_mel(hz: float) -> float:
    return hz / _LINEAR_HZ if hz < _LOG_HZ else _LOG_MEL + float(np.log(hz / _LOG_HZ)) / _LOG_STEP


def _mel_to_hz(mel: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    return np.where(mel < _LOG_MEL, mel * _LINEAR_HZ, _LOG_HZ * np.exp(_LOG_STEP * (mel - _LOG_MEL)))


_FILTERS = mel_filters()
_WINDOW = np.pad(np.hanning(WINDOW), (N_FFT - WINDOW) // 2).astype(np.float32)


def _session(path: Path, options: onnxruntime.SessionOptions) -> onnxruntime.InferenceSession:
    return onnxruntime.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def _run(session: onnxruntime.InferenceSession, feeds: dict[str, np.ndarray]) -> list[np.ndarray]:
    return [np.asarray(output) for output in session.run(None, feeds)]


def _ignore(fraction: float) -> None:
    pass
