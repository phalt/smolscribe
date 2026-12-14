"""parakeet-mlx backend (D2): greedy decoding, no VAD, no word booster.

`BaseParakeet.transcribe` reads the file with ffmpeg, and `from_pretrained` downloads a missing model. smolscribe
needs neither, so this module loads the model from the cache only (D18) and runs the same chunk loop on samples.
"""

from pathlib import Path

import mlx.core as mx
from huggingface_hub import try_to_load_from_cache
from parakeet_mlx import AlignedResult, AlignedToken, DecodingConfig, Greedy, from_pretrained
from parakeet_mlx.alignment import (
    merge_longest_common_subsequence,
    merge_longest_contiguous,
    sentences_to_result,
    tokens_to_sentences,
)
from parakeet_mlx.audio import get_logmel

from smolscribe.asr.base import SAMPLE_RATE, Audio, ModelMissingError, Segment

MODEL = "mlx-community/parakeet-tdt-0.6b-v3"
MODEL_FILES = ("config.json", "model.safetensors")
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

    def transcribe(self, audio: Audio) -> list[Segment]:
        if len(audio) < self._parakeet.preprocessor_config.hop_length:
            return []
        # float32: get_logmel views the complex STFT in the input dtype, and bfloat16 breaks it (PR 7).
        result = self._chunked(mx.array(audio, dtype=mx.float32))
        return [Segment(s.start, s.end, s.text.strip()) for s in result.sentences]

    def _chunked(self, audio: mx.array) -> AlignedResult:
        """A copy of the chunk loop in `BaseParakeet.transcribe` (parakeet-mlx 0.8.1), with samples as input."""
        parakeet = self._parakeet
        if len(audio) <= CHUNK_S * SAMPLE_RATE:
            return parakeet.generate(get_logmel(audio, parakeet.preprocessor_config), decoding_config=self._config)[0]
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
        return sentences_to_result(tokens_to_sentences(tokens, self._config.sentence))


def _merge(before: list[AlignedToken], chunk: list[AlignedToken]) -> list[AlignedToken]:
    if not before:
        return chunk
    try:
        return merge_longest_contiguous(before, chunk, overlap_duration=OVERLAP_S)
    except RuntimeError:
        return merge_longest_common_subsequence(before, chunk, overlap_duration=OVERLAP_S)


def cached_model_dir(model: str) -> Path:
    """The snapshot folder in the Hugging Face cache. It never downloads."""
    paths = [try_to_load_from_cache(model, name) for name in MODEL_FILES]
    found = [Path(p) for p in paths if isinstance(p, str)]
    if len(found) != len(MODEL_FILES):
        raise ModelMissingError(
            f"The ASR model {model} is not on this Mac. Download it once (about 2.5 GB) with:\n"
            f"  uvx --from huggingface-hub hf download {model} {' '.join(MODEL_FILES)}"
        )
    return found[0].parent
