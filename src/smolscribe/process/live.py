"""Runs the live text during a recording (D24). One worker thread holds the model and serves both channels."""

import math
import queue
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import numpy as np

from smolscribe.asr.audio import to_16k
from smolscribe.asr.base import Audio, ModelMissingError
from smolscribe.asr.live import LiveChannel, LiveTranscriber
from smolscribe.model import Channel, LiveLine
from smolscribe.store.session import LiveLog

IDLE_S = 0.05
LiveState = Literal["loading", "on", "off", "failed"]
LEVEL_FLOOR_DB = -60.0
NO_MODEL = "No model installed"


class ChannelFeed:
    """Takes the PCM that a track writes (a capture `Listener`) and gives it back in chunks at 16 kHz.

    It keeps audio only while `keep` is true.
    """

    def __init__(self) -> None:
        self.keep = False
        self.level = 0.0
        self.origin: float | None = None
        self._rate = 0
        self._parts: deque[bytes] = deque()
        self._size = 0
        self._first: tuple[float, int] | None = None
        self._lock = threading.Lock()

    def begin(self, sample_rate: int) -> None:
        with self._lock:
            self._rate = sample_rate
            self._set_origin()

    def push(self, now: float, pcm: bytes) -> None:
        self.level = level(pcm)
        with self._lock:
            if self._first is None:
                self._first = (now, len(pcm))
                self._set_origin()
            if self.keep:
                self._parts.append(pcm)
                self._size += len(pcm)

    def drop(self) -> None:
        with self._lock:
            self.keep = False
            self._parts.clear()
            self._size = 0

    def take(self, chunk_s: float, *, last: bool = False) -> Audio | None:
        """One chunk, or None when a whole chunk is not there yet. With `last`, the rest is padded with silence."""
        with self._lock:
            need = 2 * round(self._rate * chunk_s)
            if not self._rate or not self._size or (self._size < need and not last):
                return None
            joined = b"".join(self._parts).ljust(need, b"\0")
            rest = joined[need:]
            self._parts = deque([rest] if rest else [])
            self._size = len(rest)
        samples = np.frombuffer(joined[:need], dtype="<i2").astype(np.float32) / 32768.0
        return to_16k(samples, self._rate)

    def _set_origin(self) -> None:
        """A source delivers a buffer once it is full, so its first sample is one buffer before it arrived."""
        if self._first is not None and self._rate and self.origin is None:
            now, nbytes = self._first
            self.origin = max(0.0, now - nbytes / 2 / self._rate)


def level(pcm: bytes) -> float:
    """From 0.0 at -60 dBFS or less to 1.0 at full scale."""
    samples = np.frombuffer(pcm, dtype="<i2")
    if len(samples) == 0:
        return 0.0
    rms = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64)))) / 32768.0
    if rms <= 0:
        return 0.0
    return min(1.0, max(0.0, 1 - 20 * math.log10(rms) / LEVEL_FLOOR_DB))


@dataclass(frozen=True)
class EngineState:
    state: LiveState
    message: str = ""


class LiveEngine:
    """`open_backend` runs on the worker thread, because MLX streams are thread-local (P8a). `live.jsonl` is
    opened only when the model loads.
    """

    def __init__(
        self,
        feeds: dict[Channel, ChannelFeed],
        open_backend: Callable[[], LiveTranscriber],
        open_log: Callable[[], LiveLog],
        *,
        chunk_s: float,
        window_s: float,
        label: str = "",
    ) -> None:
        self.feeds = feeds
        self.chunk_s = chunk_s
        self.window_s = window_s
        self.label = label
        self.state = EngineState("loading")
        self._open = open_backend
        self._open_log = open_log
        self._log: LiveLog | None = None
        self._lines: queue.SimpleQueue[LiveLine] = queue.SimpleQueue()
        self._channels: dict[Channel, LiveChannel] = {}
        self._drafts: dict[Channel, str] = {}
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="live", daemon=True)
        for feed in feeds.values():
            feed.keep = True

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        """Transcribes the rest of each channel, then returns."""
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join()
        if self._log is not None:
            self._log.close()

    def lines(self) -> list[LiveLine]:
        found = []
        while not self._lines.empty():
            found.append(self._lines.get())
        return found

    def drafts(self) -> dict[Channel, str]:
        return dict(self._drafts)

    def _run(self) -> None:
        try:
            backend = self._open()
        except ModelMissingError:
            self._drop(EngineState("off", NO_MODEL))
            return
        except Exception as error:
            self._drop(EngineState("failed", f"Model failed: {error}"))
            return
        try:
            self._log = self._open_log()
            self.state = EngineState("on", self.label)
            self._loop(backend, self._log)
        except Exception as error:
            self._drop(EngineState("failed", f"Live text stopped: {error}"))

    def _drop(self, state: EngineState) -> None:
        self.state = state
        for feed in self.feeds.values():
            feed.drop()

    def _loop(self, backend: LiveTranscriber, log: LiveLog) -> None:
        while True:
            stopping = self._stop.is_set()
            fed = False
            for channel, feed in self.feeds.items():
                chunk = feed.take(self.chunk_s, last=stopping)
                if chunk is None:
                    continue
                live = self._channel(channel, feed)
                self._emit(log, live.add(chunk, backend))
                self._drafts[channel] = live.draft
                fed = True
            if stopping and not fed:
                break
            if not fed:
                time.sleep(IDLE_S)
        for channel, live in self._channels.items():
            self._emit(log, live.finish())
            self._drafts[channel] = ""

    def _channel(self, channel: Channel, feed: ChannelFeed) -> LiveChannel:
        if channel not in self._channels:
            self._channels[channel] = LiveChannel(channel, self.window_s, feed.origin or 0.0)
        return self._channels[channel]

    def _emit(self, log: LiveLog, lines: list[LiveLine]) -> None:
        for line in lines:
            log.append(line)
            self._lines.put(line)
