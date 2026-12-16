"""Parakeet through onnx-asr on the CPU, for Linux (D52). The model loads from the Hugging Face cache only (D18).

In the D52 spike, one pass over 626 s of audio failed with an attention broadcast error, so `transcribe` cuts the
audio into chunks as the parakeet-mlx backend does.
"""

import os

import onnx_asr
import onnxruntime

from smolscribe.asr.base import SAMPLE_RATE, Audio, Progress, Segment
from smolscribe.asr.cache import cached_model_dir
from smolscribe.asr.merge import merge, sentences

MODEL = "istupakov/parakeet-tdt-0.6b-v3-onnx"
QUANTIZATION = None
"""Full precision. The int8 encoder drops whole sentences (L4 spike, D52)."""
CHUNK_S = 120.0
OVERLAP_S = 15.0
HOP = SAMPLE_RATE // 100
THREADS = max(1, (os.cpu_count() or 1) - 1)
"""One core stays free for the capture and the app. On 4 cores, 3 threads keep up with live text (D52, L4)."""


class OnnxParakeetTranscriber:
    backend = "onnx-parakeet"

    def __init__(self, model: str = MODEL, threads: int = THREADS) -> None:
        self.model = model
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        # The model type comes from config.json in the folder. The folder exists, so onnx-asr does not download.
        self._asr = onnx_asr.load_model(
            path=cached_model_dir(model), quantization=QUANTIZATION, sess_options=options
        ).with_timestamps()

    def transcribe(self, audio: Audio, progress: Progress | None = None) -> list[Segment]:
        report = progress or _ignore
        report(0.0)
        chunk = int(CHUNK_S * SAMPLE_RATE)
        step = chunk - int(OVERLAP_S * SAMPLE_RATE)
        tokens: list[Segment] = []
        starts = [0] if len(audio) <= chunk else range(0, len(audio), step)
        for start in starts:
            end = min(start + chunk, len(audio))
            if end - start < HOP:
                break
            offset = start / SAMPLE_RATE
            part = [Segment(t.start + offset, t.end + offset, t.text) for t in self.tokens(audio[start:end])]
            tokens = merge(tokens, part, OVERLAP_S)
            if end < len(audio):
                report(end / len(audio))
        report(1.0)
        return sentences(tokens)

    def tokens(self, audio: Audio) -> list[Segment]:
        """Each token's text keeps its leading space."""
        if len(audio) < HOP:
            return []
        result = self._asr.recognize(audio)
        starts = result.timestamps or []
        ends = result.end_timestamps
        if ends is None:
            ends = [*starts[1:], len(audio) / SAMPLE_RATE][: len(starts)]
        return [Segment(start, end, text) for text, start, end in zip(result.tokens or [], starts, ends, strict=True)]


def _ignore(fraction: float) -> None:
    pass
