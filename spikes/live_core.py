"""Logic for spikes/live.py that needs no Mac: chunking, session times, lines, and stats. See check_live.py."""

import bisect
import json
import re
import statistics
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

RATE = 16000
HOP = 160  # parakeet-tdt-0.6b-v3 preprocessor hop_length
SENTENCE_END = (".", "?", "!")
GAP_S = 1.0
MAX_LINE_S = 12.0
Token = tuple[float, float, str]  # session start, session end, text


@dataclass
class Line:
    channel: str
    start: float
    end: float
    text: str
    final_at: float


class FrameMap:
    """Maps a stream's mel frame index to seconds of the audio fed to it.

    parakeet's get_logmel gives n / hop + 1 frames for n samples (centred STFT), so each add_audio call adds one
    frame more than its audio holds. A plain frames * hop count drifts by one hop per call.
    """

    def __init__(self) -> None:
        self._first_frames: list[int] = []
        self._first_samples: list[int] = []
        self.frames = 0
        self.samples = 0

    def add(self, samples: int, frames: int) -> None:
        self._first_frames.append(self.frames)
        self._first_samples.append(self.samples)
        self.frames += frames
        self.samples += samples

    def seconds(self, frame: float) -> float:
        i = max(bisect.bisect_right(self._first_frames, frame) - 1, 0)
        return (self._first_samples[i] + (frame - self._first_frames[i]) * HOP) / RATE


class LineBuilder:
    """Groups final tokens into lines: at a sentence end, a pause, or a long run of speech."""

    def __init__(self, channel: str) -> None:
        self.channel = channel
        self._tokens: list[Token] = []

    def add(self, tokens: list[Token], now: float) -> list[Line]:
        lines: list[Line] = []
        for token in tokens:
            starts_word = token[2].startswith(" ")
            if self._tokens and starts_word:
                if token[0] - self._tokens[-1][1] > GAP_S or token[1] - self._tokens[0][0] > MAX_LINE_S:
                    lines += self.flush(now)
            self._tokens.append(token)
            if token[2].rstrip().endswith(SENTENCE_END):
                lines += self.flush(now)
        return lines

    def flush(self, now: float) -> list[Line]:
        if not self._tokens:
            return []
        text = "".join(t[2] for t in self._tokens).strip()
        line = Line(self.channel, round(self._tokens[0][0], 2), round(self._tokens[-1][1], 2), text, round(now, 2))
        self._tokens = []
        return [line]


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def word_error_rate(reference: list[str], hypothesis: list[str]) -> float | None:
    if not reference:
        return None
    row = list(range(len(hypothesis) + 1))
    for i, ref in enumerate(reference, 1):
        prev, row[0] = row[0], i
        for j, hyp in enumerate(hypothesis, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ref != hyp))
    return round(row[-1] / len(reference), 3)


def spread(values: list[float]) -> dict:
    if not values:
        return {"n": 0}
    ordered = sorted(values)
    p90 = ordered[min(len(ordered) - 1, int(0.9 * len(ordered)))]
    p50 = statistics.median(ordered)
    return {"n": len(values), "p50": round(p50, 2), "p90": round(p90, 2), "max": round(ordered[-1], 2)}


def resample(samples: np.ndarray, rate: int, size: int) -> np.ndarray:
    if rate == RATE and len(samples) == size:
        return samples.astype(np.float32)
    positions = np.linspace(0, len(samples) - 1, size)
    return np.interp(positions, np.arange(len(samples)), samples).astype(np.float32)


class Agreement:
    """LocalAgreement-2 for passes over a sliding window: a token is final when two passes in a row agree on it.

    Each pass gives tokens in stream seconds. Tokens before the last final token are left out, and so is a
    repeat of the last few final tokens, because a pass can give them again with a slightly different time.
    """

    def __init__(self) -> None:
        self.final_until = 0.0
        self._tail: list[str] = []
        self._pending: list[Token] = []

    def update(self, hypothesis: list[Token]) -> list[Token]:
        fresh = [token for token in hypothesis if token[0] >= self.final_until - 0.2]
        for k in range(min(5, len(self._tail), len(fresh)), 0, -1):
            if [token[2] for token in fresh[:k]] == self._tail[-k:]:
                fresh = fresh[k:]
                break
        agreed = 0
        for old, new in zip(self._pending, fresh, strict=False):
            if old[2] != new[2]:
                break
            agreed += 1
        final, self._pending = fresh[:agreed], fresh[agreed:]
        return self._finalize(final)

    def flush(self) -> list[Token]:
        """At the end, the last pass is all there is."""
        final, self._pending = self._pending, []
        return self._finalize(final)

    def _finalize(self, final: list[Token]) -> list[Token]:
        if final:
            self.final_until = final[-1][1]
            self._tail = (self._tail + [token[2] for token in final])[-5:]
        return final


class Feed:
    """Native-rate float32 samples from one source, taken in fixed chunks and resampled to 16 kHz."""

    def __init__(self, chunk_s: float) -> None:
        self.chunk_s = chunk_s
        self.rate = 0
        self.origin: float | None = None  # session time of the first sample
        self.max_backlog_s = 0.0
        self._parts: deque[np.ndarray] = deque()
        self._size = 0
        self._lock = threading.Lock()

    def push(self, samples: np.ndarray, rate: int, now: float) -> None:
        with self._lock:
            if self.origin is None:
                self.rate, self.origin = rate, now - len(samples) / rate
            self._parts.append(samples)
            self._size += len(samples)
            self.max_backlog_s = max(self.max_backlog_s, self._size / rate)

    def take(self, last: bool = False) -> np.ndarray | None:
        """One chunk, or None if a whole chunk is not there yet. With last, the rest is padded with silence."""
        with self._lock:
            need = round(self.rate * self.chunk_s)
            if not self.rate or not self._size or (self._size < need and not last):
                return None
            joined = np.concatenate(self._parts)
            if len(joined) < need:
                joined = np.concatenate([joined, np.zeros(need - len(joined), dtype=np.float32)])
                self._size = need
            self._parts = deque([joined[need:]])
            self._size -= need
        return resample(joined[:need], self.rate, round(RATE * self.chunk_s))


@dataclass
class Channel:
    """One channel's stream. It turns the stream's chunk-relative token times into session times."""

    name: str
    stream: object  # parakeet_mlx StreamingParakeet, or a fake with the same attributes
    frames_per_chunk: int
    origin: float
    to_array: Callable[[np.ndarray], object]
    frames: FrameMap = field(default_factory=FrameMap)
    delays: list[float] = field(default_factory=list)
    compute_s: float = 0.0
    audio_s: float = 0.0

    def __post_init__(self) -> None:
        self.lines = LineBuilder(self.name)

    def feed(self, audio: np.ndarray, clock: Callable[[], float], measure: bool = True) -> list[Line]:
        stream = self.stream
        previous = 0 if stream.mel_buffer is None else stream.mel_buffer.shape[1]
        base = self.frames.frames - previous  # mel frame of features[0] in this call
        known = len(stream.finalized_tokens)
        started = time.perf_counter()
        stream.add_audio(self.to_array(audio))
        if measure:
            self.compute_s += time.perf_counter() - started
            self.audio_s += len(audio) / RATE
        self.frames.add(len(audio), self.frames_per_chunk)
        return self._collect(known, base, clock(), measure)

    def _collect(self, known: int, base: int, now: float, measure: bool) -> list[Line]:
        stream = self.stream
        tokens = []
        absolute = getattr(stream, "absolute", False)  # token times already count from the stream start
        for token in stream.finalized_tokens[known:]:
            if absolute:
                start, end = self.origin + token.start, self.origin + token.end
            else:
                start = self.origin + self.frames.seconds(base + token.start * RATE / HOP)
                end = self.origin + self.frames.seconds(base + token.end * RATE / HOP)
            if measure:
                self.delays.append(now - end)
            tokens.append((start, end, token.text))
        return self.lines.add(tokens, now)

    def finish(self, drop_s: float, chunk_s: float, clock: Callable[[], float]) -> list[Line]:
        """Feed silence until the draft tokens are final, then flush the last line."""
        lines: list[Line] = []
        for _ in range(int(drop_s / chunk_s) + 2):
            lines += self.feed(np.zeros(round(RATE * chunk_s), dtype=np.float32), clock, measure=False)
        if hasattr(self.stream, "flush"):
            known = len(self.stream.finalized_tokens)
            self.stream.flush()
            lines += self._collect(known, 0, clock(), measure=False)
        return lines + self.lines.flush(clock())

    def report(self) -> dict:
        rtf = round(self.compute_s / self.audio_s, 3) if self.audio_s else None
        return {"final_delay_s": spread(self.delays), "rtf": rtf, "audio_s": round(self.audio_s, 1)}


class Output:
    def __init__(self, path: Path) -> None:
        self._file = path.open("w")
        self._lock = threading.Lock()
        self.lines: list[Line] = []

    def write(self, lines: list[Line]) -> None:
        with self._lock:
            for line in lines:
                self._file.write(json.dumps(asdict(line)) + "\n")
                self._file.flush()
                self.lines.append(line)
                print(f"[{int(line.start // 60):02d}:{line.start % 60:04.1f}] {line.channel:6} {line.text}", flush=True)

    def close(self) -> None:
        self._file.close()


def worker(names, feeds, open_stream, args, clock, ready, stop, output, results, errors) -> None:
    """One thread. All MLX work, the model load included, stays on this thread, because MLX streams are
    thread-local. `ready` is set when the model is loaded, or when the load fails.
    """
    try:
        try:
            stream_for, frames_per_chunk, to_array, close = open_stream(names, args)
        finally:
            ready.set()
        channels: dict[str, Channel] = {}
        while True:
            fed = False
            for name in names:
                feed = feeds[name]
                audio = feed.take()
                if audio is None:
                    continue
                if name not in channels:
                    channels[name] = Channel(name, stream_for(name), frames_per_chunk, feed.origin or 0.0, to_array)
                output.write(channels[name].feed(audio, clock))
                fed = True
            if not fed:
                if stop.is_set():
                    for name in channels:
                        rest = feeds[name].take(last=True)
                        if rest is not None:
                            output.write(channels[name].feed(rest, clock))
                    break
                time.sleep(0.02)
        drop_s = args.right * args.depth * 8 * HOP / RATE
        for channel in channels.values():
            output.write(channel.finish(drop_s, args.chunk, clock))
            results[channel.name] = channel.report()
        close()
    except Exception as error:  # a spike reports every failure in report.json
        errors.append(f"{'+'.join(names)}: {error!r}")
        stop.set()
