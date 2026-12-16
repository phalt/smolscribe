import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import numpy as np
import numpy.typing as npt

SAMPLE_RATE = 16_000

Audio = npt.NDArray[np.float32]
"""Mono samples at `SAMPLE_RATE`, from -1.0 to 1.0."""

Progress = Callable[[float], None]
"""Gets the done fraction, from 0.0 to 1.0. It can raise to stop the work."""


@dataclass(frozen=True)
class Segment:
    """`start` and `end` are seconds from the first sample of the audio, not session time."""

    start: float
    end: float
    text: str


class ModelMissingError(RuntimeError):
    """Processing never downloads a model (D18)."""


class Transcriber(Protocol):
    backend: str
    model: str

    def transcribe(self, audio: Audio, progress: Progress | None = None) -> list[Segment]: ...


def _parakeet(model: str | None) -> Transcriber:
    # huggingface_hub reads this when it is imported.
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from smolscribe.asr.parakeet import ParakeetTranscriber

    return ParakeetTranscriber() if model is None else ParakeetTranscriber(model)


def _onnx_parakeet(model: str | None) -> Transcriber:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from smolscribe.asr.onnx import OnnxParakeetTranscriber

    return OnnxParakeetTranscriber() if model is None else OnnxParakeetTranscriber(model)


TRANSCRIBERS: dict[str, Callable[[str | None], Transcriber]] = {
    "parakeet-mlx": _parakeet,
    "onnx-parakeet": _onnx_parakeet,
}


def open_transcriber(backend: str, model: str | None = None) -> Transcriber:
    """`model` None means the backend's default. Raises ModelMissingError when the model is not on disk."""
    try:
        factory = TRANSCRIBERS[backend]
    except KeyError:
        raise ValueError(f"unknown ASR backend {backend!r}, expected one of {', '.join(TRANSCRIBERS)}") from None
    return factory(model)
