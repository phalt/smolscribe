"""Reads a session WAV and changes its rate to 16 kHz (D10)."""

import wave
from pathlib import Path

import numpy as np

from smolscribe.asr.base import SAMPLE_RATE, Audio

_OUTPUT_BLOCK_SAMPLES = SAMPLE_RATE * 60
SILENCE_S = 1.0
MARGIN_S = 0.25


def read_wav(path: Path) -> tuple[Audio, int]:
    with wave.open(str(path), "rb") as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise ValueError(f"{path} must be mono 16-bit PCM")
        rate = wav.getframerate()
        pcm = wav.readframes(wav.getnframes())
    return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0, rate


def wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as wav:
        return wav.getnframes() / wav.getframerate()


def to_16k(samples: Audio, rate: int) -> Audio:
    """Linear interpolation, as in the P2 spike."""
    if rate == SAMPLE_RATE or len(samples) == 0:
        return samples
    step = rate / SAMPLE_RATE
    count = int((len(samples) - 1) / step) + 1
    out = np.empty(count, dtype=np.float32)
    for first in range(0, count, _OUTPUT_BLOCK_SAMPLES):
        positions = np.arange(first, min(first + _OUTPUT_BLOCK_SAMPLES, count)) * step
        left = positions.astype(np.int64)
        right = np.minimum(left + 1, len(samples) - 1)
        weight = (positions - left).astype(np.float32)
        out[first : first + len(positions)] = samples[left] * (1 - weight) + samples[right] * weight
    return out


def load_16k(path: Path) -> Audio:
    return to_16k(*read_wav(path))


def sound_spans(audio: Audio) -> list[tuple[int, int]]:
    """Parakeet can stop early on long digital silence and lose a whole turn (L6). A call channel gives exact zeros
    when nobody talks, and D19 writes zeros for a pause.
    """
    silence, margin = round(SILENCE_S * SAMPLE_RATE), round(MARGIN_S * SAMPLE_RATE)
    edges = np.flatnonzero(np.diff(np.concatenate(([0], (audio == 0).view(np.int8), [0]))))
    spans: list[tuple[int, int]] = []
    start = 0
    for first, after in zip(edges[::2], edges[1::2], strict=True):
        if after - first < silence:
            continue
        if first > start:
            spans.append((max(0, start - margin), int(first) + margin))
        start = int(after)
    if start < len(audio):
        spans.append((max(0, start - margin), len(audio)))
    return spans
