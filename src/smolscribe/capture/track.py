import queue
import threading
from pathlib import Path

from smolscribe.capture.base import Listener, SourceInfo
from smolscribe.capture.clock import SessionClock
from smolscribe.capture.wav import WavWriter

SYNC_EVERY_S = 1.0


class Track:
    """While `paused` is true, the track writes zeros in place of the audio, so the WAV stays aligned with the
    session clock (D19).
    """

    def __init__(self, path: Path, clock: SessionClock, listener: Listener | None = None) -> None:
        self.path = path
        self.listener = listener
        self.paused = False
        self.first_sample_s: float | None = None
        self.heard_sound = False
        self.live_bytes = 0
        self.error: Exception | None = None
        self._clock = clock
        self._queue: queue.SimpleQueue[tuple[float, bytes] | None] = queue.SimpleQueue()
        self._thread: threading.Thread | None = None

    def sink(self, pcm: bytes) -> None:
        if self.paused:
            pcm = bytes(len(pcm))
        else:
            self.live_bytes += len(pcm)
            if not self.heard_sound and pcm.count(0) != len(pcm):
                self.heard_sound = True
        now = self._clock.now()
        self._queue.put((now, pcm))
        if self.listener is not None:
            self.listener.push(now, pcm)

    def begin(self, info: SourceInfo) -> None:
        if self.listener is not None:
            self.listener.begin(info.sample_rate)
        writer = WavWriter(self.path, info.sample_rate)
        self._thread = threading.Thread(target=self._run, args=(writer, info.sample_rate), name=self.path.name)
        self._thread.start()

    def close(self) -> None:
        if self._thread is None:
            return
        self._queue.put(None)
        self._thread.join()
        self._thread = None

    def _run(self, writer: WavWriter, rate: int) -> None:
        unsynced = 0
        try:
            with writer:
                while (item := self._queue.get()) is not None:
                    arrived, pcm = item
                    if self.first_sample_s is None:
                        self.first_sample_s = _first_sample_s(arrived, len(pcm), rate)
                    writer.write(pcm)
                    unsynced += len(pcm)
                    if unsynced >= SYNC_EVERY_S * rate * 2:
                        writer.sync()
                        unsynced = 0
        except Exception as error:
            self.error = error


def _first_sample_s(arrived: float, nbytes: int, rate: int) -> float:
    """A source delivers a buffer once it is full, so its first sample is one buffer before it arrived."""
    return max(0.0, arrived - nbytes / 2 / rate)
