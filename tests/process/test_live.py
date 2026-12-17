import threading
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from smolscribe.asr.base import ModelMissingError
from smolscribe.process.live import ChannelFeed, LiveEngine, level
from smolscribe.store.session import Session
from tests.asr.fakes import FakeLive, tone_pcm


@pytest.fixture
def session(tmp_path: Path, started: datetime) -> Session:
    return Session.create(tmp_path, started, None)


def test_a_feed_gives_16k_chunks_and_keeps_the_rest():
    feed = ChannelFeed()
    feed.keep = True
    feed.begin(48000)
    feed.push(0.5, tone_pcm(48000, 3.0, [(0, 3)]))
    chunk = feed.take(2.0)
    assert chunk is not None and len(chunk) == 32000
    assert feed.take(2.0) is None
    last = feed.take(2.0, last=True)
    assert last is not None and len(last) == 32000
    assert np.abs(last[16000:]).max() == 0
    assert feed.take(2.0, last=True) is None


def test_the_origin_is_one_buffer_before_the_first_push():
    feed = ChannelFeed()
    feed.push(1.0, bytes(2 * 4800))  # before begin, as a source can do
    feed.begin(48000)
    assert feed.origin == pytest.approx(0.9)


def test_a_feed_keeps_no_audio_until_the_engine_wants_it():
    feed = ChannelFeed()
    feed.begin(16000)
    feed.push(0.0, tone_pcm(16000, 3.0, [(0, 3)]))
    assert feed.take(2.0, last=True) is None
    assert feed.level > 0.8


def test_level_is_0_for_silence_and_near_1_for_full_scale():
    assert level(bytes(200)) == 0.0
    assert level(np.full(100, 32767, dtype="<i2").tobytes()) == pytest.approx(1.0, abs=0.01)


def engine(session: Session, feeds: dict, open_backend) -> LiveEngine:
    return LiveEngine(feeds, open_backend, session.live_log, chunk_s=2.0, window_s=12.0)


def wait_for(condition, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.01)


def test_the_engine_writes_final_lines_to_live_jsonl_and_finishes_at_stop(session: Session):
    feed = ChannelFeed()
    live = engine(session, {"mic": feed}, FakeLive)
    live.start()
    wait_for(lambda: live.state.state == "on")
    feed.begin(16000)
    feed.push(0.0, tone_pcm(16000, 4.0, [(0, 1)]))
    wait_for(lambda: live.drafts().get("mic") == "")
    live.stop()
    texts = [line.text for line in session.read_live()]
    assert texts == ["w0.", "w1."]
    assert [line.text for line in live.lines()] == texts


def test_audio_before_the_model_loads_gets_live_text(session: Session):
    loaded = threading.Event()

    def slow_model() -> FakeLive:
        loaded.wait(5.0)
        return FakeLive()

    feed = ChannelFeed()
    live = engine(session, {"mic": feed}, slow_model)
    live.start()
    feed.begin(16000)
    feed.push(0.0, tone_pcm(16000, 4.0, [(0, 1)]))
    assert live.state.state == "loading"
    loaded.set()
    wait_for(lambda: live.state.state == "on")
    wait_for(lambda: live.drafts().get("mic") == "")
    live.stop()
    lines = session.read_live()
    assert [line.text for line in lines] == ["w0.", "w1."]
    assert lines[0].start == 0.0


def test_no_model_means_live_text_off_and_no_live_jsonl(session: Session):
    def missing():
        raise ModelMissingError("no model")

    feed = ChannelFeed()
    live = engine(session, {"mic": feed}, missing)
    live.start()
    wait_for(lambda: live.state.state != "loading")
    assert live.state.state == "off"
    assert not feed.keep
    feed.begin(16000)
    feed.push(0.0, tone_pcm(16000, 3.0, [(0, 3)]))
    assert feed.take(2.0, last=True) is None
    live.stop()
    assert not session.live_path.exists()
