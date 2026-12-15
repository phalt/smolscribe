"""Parakeet through onnx-asr on the CPU, for Linux (D52). The model loads from the Hugging Face cache only (D18).

In the D52 spike, one pass over 626 s of audio failed with an attention broadcast error, so `transcribe` cuts the
audio into chunks as the parakeet-mlx backend does.
"""

import numpy as np
import onnx_asr

from smolscribe.asr.base import SAMPLE_RATE, Audio, Progress, Segment
from smolscribe.asr.cache import cached_model_dir
from smolscribe.asr.merge import merge, sentences

MODEL = "istupakov/parakeet-tdt-0.6b-v3-onnx"
QUANTIZATION = "int8"
CHUNK_S = 120.0
OVERLAP_S = 15.0
PAD_S = 1.0
"""Parakeet gives empty text when the audio starts in a word (D52 spike), so each pass starts with silence."""
HOP = SAMPLE_RATE // 100


class OnnxParakeetTranscriber:
    backend = "onnx-parakeet"

    def __init__(self, model: str = MODEL) -> None:
        self.model = model
        # The model type comes from config.json in the folder. The folder exists, so onnx-asr does not download.
        self._asr = onnx_asr.load_model(path=cached_model_dir(model), quantization=QUANTIZATION).with_timestamps()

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
        pad = int(PAD_S * SAMPLE_RATE)
        result = self._asr.recognize(np.concatenate([np.zeros(pad, dtype=np.float32), audio]))
        starts = result.timestamps or []
        ends = result.end_timestamps
        if ends is None:
            ends = [*starts[1:], len(audio) / SAMPLE_RATE + PAD_S][: len(starts)]
        return [
            Segment(max(0.0, start - PAD_S), max(0.0, end - PAD_S), text)
            for text, start, end in zip(result.tokens or [], starts, ends, strict=True)
        ]


def _ignore(fraction: float) -> None:
    pass
