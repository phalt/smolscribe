"""parakeet-mlx backend (D2): greedy decoding, no VAD, no word booster.

`BaseParakeet.transcribe` reads the file with ffmpeg, and `from_pretrained` downloads a missing model. smolscribe
needs neither, so this module loads the model from the cache only (D18) and runs the same chunk loop on samples.
"""

import mlx.core as mx
from parakeet_mlx import AlignedResult, AlignedToken, DecodingConfig, Greedy, from_pretrained
from parakeet_mlx.alignment import (
    merge_longest_common_subsequence,
    merge_longest_contiguous,
    sentences_to_result,
    tokens_to_sentences,
)
from parakeet_mlx.audio import get_logmel

from smolscribe.asr.base import SAMPLE_RATE, Audio, Progress, Segment
from smolscribe.asr.cache import cached_model_dir

MODEL = "mlx-community/parakeet-tdt-0.6b-v3"
CACHE_LIMIT = 256 * 2**20
"""MLX keeps freed buffers for reuse, by default up to about 1.5 times the GPU working set (D47)."""
# The defaults of the parakeet-mlx command line.
CHUNK_S = 120.0
OVERLAP_S = 15.0


class ParakeetTranscriber:
    backend = "parakeet-mlx"

    def __init__(self, model: str = MODEL) -> None:
        self.model = model
        self._parakeet = from_pretrained(str(cached_model_dir(model)))
        if self._parakeet.preprocessor_config.sample_rate != SAMPLE_RATE:
            raise ValueError(f"{model} expects {self._parakeet.preprocessor_config.sample_rate} Hz audio")
        self._config = DecodingConfig(decoding=Greedy())
        mx.set_cache_limit(CACHE_LIMIT)
        # The weights load as float32 and become bfloat16, so the cache holds 2.5 GB that is not used again.
        mx.eval(self._parakeet.parameters())
        mx.clear_cache()

    def transcribe(self, audio: Audio, progress: Progress | None = None) -> list[Segment]:
        if len(audio) < self._parakeet.preprocessor_config.hop_length:
            return []
        # float32: get_logmel views the complex STFT in the input dtype, and bfloat16 breaks it (PR 7).
        result = self._chunked(mx.array(audio, dtype=mx.float32), progress or _ignore)
        return [Segment(s.start, s.end, s.text.strip()) for s in result.sentences]

    def tokens(self, audio: Audio) -> list[Segment]:
        """One pass with no chunk loop, for the live window (D24). Each token's text keeps its leading space."""
        if len(audio) < self._parakeet.preprocessor_config.hop_length:
            return []
        mel = get_logmel(mx.array(audio, dtype=mx.float32), self._parakeet.preprocessor_config)
        result = self._parakeet.generate(mel, decoding_config=self._config)[0]
        return [Segment(t.start, t.end, t.text) for t in result.tokens]

    def _chunked(self, audio: mx.array, progress: Progress) -> AlignedResult:
        """A copy of the chunk loop in `BaseParakeet.transcribe` (parakeet-mlx 0.8.1), with samples as input."""
        parakeet = self._parakeet
        progress(0.0)
        if len(audio) <= CHUNK_S * SAMPLE_RATE:
            result = parakeet.generate(get_logmel(audio, parakeet.preprocessor_config), decoding_config=self._config)
            progress(1.0)
            return result[0]
        chunk = int(CHUNK_S * SAMPLE_RATE)
        tokens: list[AlignedToken] = []
        for start in range(0, len(audio), chunk - int(OVERLAP_S * SAMPLE_RATE)):
            end = min(start + chunk, len(audio))
            if end - start < parakeet.preprocessor_config.hop_length:
                break
            mel = get_logmel(audio[start:end], parakeet.preprocessor_config)
            part = parakeet.generate(mel, decoding_config=self._config)[0]
            for token in part.tokens:
                token.start += start / SAMPLE_RATE
                token.end = token.start + token.duration
            tokens = _merge(tokens, part.tokens)
            progress(end / len(audio))
        return sentences_to_result(tokens_to_sentences(tokens, self._config.sentence))


def _merge(before: list[AlignedToken], chunk: list[AlignedToken]) -> list[AlignedToken]:
    if not before:
        return chunk
    try:
        return merge_longest_contiguous(before, chunk, overlap_duration=OVERLAP_S)
    except RuntimeError:
        return merge_longest_common_subsequence(before, chunk, overlap_duration=OVERLAP_S)


def _ignore(fraction: float) -> None:
    pass
