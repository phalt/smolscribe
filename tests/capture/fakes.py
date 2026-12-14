import math
import threading
import time
from array import array

from smolscribe.capture.base import FrameSink, SourceInfo

BLOCK_S = 0.01


class FakeSource:
    """Like a real source, it can call the sink before `start` returns."""

    def __init__(
        self,
        rate: int = 16000,
        *,
        zeros: bool = False,
        fail: bool = False,
        device: str = "Fake",
        warning: str | None = None,
    ) -> None:
        self.rate = rate
        self.zeros = zeros
        self.fail = fail
        self.device = device
        self.warning = warning
        self._stopped = threading.Event()
        self._thread: threading.Thread | None = None
        self._sample = 0

    def start(self, sink: FrameSink) -> SourceInfo:
        if self.fail:
            raise OSError("no such device")
        sink(self._block())
        self._thread = threading.Thread(target=self._run, args=(sink,), daemon=True)
        self._thread.start()
        return SourceInfo(device=self.device, sample_rate=self.rate, warning=self.warning)

    def stop(self) -> None:
        self._stopped.set()
        if self._thread is not None:
            self._thread.join()

    def _run(self, sink: FrameSink) -> None:
        next_at = time.monotonic()
        while not self._stopped.is_set():
            next_at += BLOCK_S
            time.sleep(max(0.0, next_at - time.monotonic()))
            if not self._stopped.is_set():
                sink(self._block())

    def _block(self) -> bytes:
        n = int(self.rate * BLOCK_S)
        if self.zeros:
            return bytes(2 * n)
        start, self._sample = self._sample, self._sample + n
        tone = (int(8000 * math.sin(2 * math.pi * 440 * (start + i) / self.rate)) for i in range(n))
        return array("h", tone).tobytes()
