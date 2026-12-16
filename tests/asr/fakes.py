import numpy as np

from smolscribe.asr.base import SAMPLE_RATE, Audio, Progress, Segment

LOUD = 0.1
FRAME = SAMPLE_RATE // 100


class FakeTranscriber:
    backend = "fake"
    model = "fake-model"

    def __init__(self, texts: dict[int, str] | None = None) -> None:
        self.texts = texts or {}
        self.calls = 0

    def transcribe(self, audio: Audio, progress: Progress | None = None) -> list[Segment]:
        self.calls += 1
        if progress is not None:
            progress(0.0)
        frames = np.abs(audio[: len(audio) // FRAME * FRAME]).reshape(-1, FRAME).max(axis=1, initial=0.0)
        loud = np.concatenate(([False], frames > LOUD, [False]))
        edges = np.flatnonzero(np.diff(loud.astype(np.int8)))
        segments = []
        for first, after in zip(edges[::2], edges[1::2], strict=True):
            start, end = float(first * FRAME / SAMPLE_RATE), float(after * FRAME / SAMPLE_RATE)
            segments.append(Segment(start, end, self.texts.get(round(start), f"words at {round(start)}")))
        if progress is not None:
            progress(1.0)
        return segments


def tone_pcm(rate: int, seconds: float, tone_ranges: list[tuple[float, float]], *, hiss: bool = False) -> bytes:
    t = np.arange(int(rate * seconds)) / rate
    samples = np.zeros(len(t))
    if hiss:
        samples[1::2] = 1 / 32767
    for start, end in tone_ranges:
        inside = (t >= start) & (t < end)
        samples[inside] = 0.5 * np.sin(2 * np.pi * 440 * t[inside])
    return (samples * 32767).astype("<i2").tobytes()


class FakeLive:
    """A live backend: one token for each loud half second of the window, so two passes over the same audio
    agree. `word` is formatted with the block number, counted from the start of the window.
    """

    BLOCK_S = 0.5

    def __init__(self, word: str = " w{}.") -> None:
        self.word = word
        self.passes = 0

    def tokens(self, audio: Audio) -> list[Segment]:
        self.passes += 1
        size = int(self.BLOCK_S * SAMPLE_RATE)
        tokens = []
        for i in range(len(audio) // size):
            if np.abs(audio[i * size : (i + 1) * size]).max(initial=0.0) > LOUD:
                start = i * self.BLOCK_S
                tokens.append(Segment(start, start + 0.4, self.word.format(i)))
        return tokens
