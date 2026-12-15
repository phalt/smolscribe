import os
import threading
import time

import pytest

from smolscribe.capture.base import AudioSource, open_source
from tests.capture.fakes import FakeSource
from tests.capture.pulse_server import needs_pulseaudio

LIVE = os.environ.get("SMOLSCRIBE_LIVE") == "1"
RUN_S = 1.0


def make_source(name: str) -> AudioSource:
    return FakeSource() if name == "fake" else open_source(name)


@pytest.fixture(
    params=[
        "fake",
        pytest.param("sounddevice", marks=pytest.mark.skipif(not LIVE, reason="needs SMOLSCRIBE_LIVE=1 on the Mac")),
        pytest.param("coreaudio-tap", marks=pytest.mark.skipif(not LIVE, reason="needs SMOLSCRIBE_LIVE=1 on the Mac")),
        pytest.param("pulse", marks=needs_pulseaudio),
        pytest.param("pulse-monitor", marks=needs_pulseaudio),
    ]
)
def source(request: pytest.FixtureRequest) -> AudioSource:
    if request.param.startswith("pulse"):
        request.getfixturevalue("pulse_server")
    return make_source(request.param)


class Collector:
    def __init__(self) -> None:
        self.chunks: list[bytes] = []
        self.stopped = False
        self.after_stop = 0
        self._lock = threading.Lock()

    def __call__(self, pcm: bytes) -> None:
        with self._lock:
            if self.stopped:
                self.after_stop += 1
            self.chunks.append(pcm)

    def stop(self) -> None:
        with self._lock:
            self.stopped = True


def test_a_source_gives_whole_samples_at_its_rate_and_goes_quiet_after_stop(source: AudioSource):
    sink = Collector()
    info = source.start(sink)
    time.sleep(RUN_S)
    source.stop()
    sink.stop()
    time.sleep(0.2)

    assert info.device
    assert info.sample_rate >= 8000
    assert all(len(chunk) % 2 == 0 for chunk in sink.chunks)
    seconds = sum(len(chunk) for chunk in sink.chunks) / 2 / info.sample_rate
    assert 0.5 * RUN_S < seconds < 1.5 * RUN_S
    assert sink.after_stop == 0


def test_an_unknown_source_name_lists_the_known_ones():
    with pytest.raises(ValueError, match="expected one of sounddevice, coreaudio-tap, pulse, pulse-monitor"):
        open_source("blackhole")
