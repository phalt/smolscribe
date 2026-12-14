# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy"]
# ///
"""Checks live_core.py with a fake parakeet stream. Run anywhere: uv run spikes/check_live.py"""

import threading
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
from live_core import (
    HOP,
    RATE,
    Agreement,
    Channel,
    Feed,
    FrameMap,
    LineBuilder,
    Output,
    spread,
    word_error_rate,
    words,
    worker,
)

KEEP = 16  # mel frames the fake keeps between calls, like the drop region of StreamingParakeet


@dataclass
class Token:
    text: str
    start: float
    end: float


class FakeStream:
    """Mimics StreamingParakeet 0.8.1: n samples give n / HOP + 1 mel frames, and the mel buffer keeps a tail
    that the next call encodes again. Token times count from the start of the encoded buffer.
    `script` maps a call number to (frame in the new audio, text).
    """

    def __init__(self, script: dict[int, list[tuple[int, str]]]) -> None:
        self.script, self.calls = script, 0
        self.mel_buffer: np.ndarray | None = None
        self.finalized_tokens: list[Token] = []

    def add_audio(self, audio: np.ndarray) -> None:
        kept = 0 if self.mel_buffer is None else self.mel_buffer.shape[1]
        frames = len(audio) // HOP + 1
        for frame, text in self.script.get(self.calls, []):
            start = (kept + frame) * HOP / RATE
            self.finalized_tokens.append(Token(text, start, start + 0.08))
        self.mel_buffer = np.zeros((1, min(kept + frames, KEEP)))
        self.calls += 1


def test_frame_map() -> None:
    frames = FrameMap()
    frames.add(16000, 101)
    frames.add(16000, 101)
    assert frames.seconds(0) == 0.0
    assert frames.seconds(100) == 1.0
    assert frames.seconds(101) == 1.0  # the extra frame of call 1 and the first of call 2 are the same time
    assert frames.seconds(151) == 1.5


def test_channel_uses_absolute_times_as_they_are() -> None:
    stream = SimpleNamespace(absolute=True, mel_buffer=None, finalized_tokens=[])
    stream.add_audio = lambda audio: stream.finalized_tokens.append(Token(" Hi.", 0.5, 0.7))
    channel = Channel("mic", stream, 0, origin=2.0, to_array=lambda a: a)
    lines = channel.feed(np.zeros(RATE, dtype=np.float32), lambda: 3.0)
    assert (lines[0].start, lines[0].end, lines[0].text) == (2.5, 2.7, "Hi.")


def test_channel_session_times() -> None:
    # Call 0 finalizes a word at 0.5 s. Call 1 finalizes one at 0.25 s into its own audio, which is 1.25 s.
    stream = FakeStream({0: [(50, " hello")], 1: [(25, " world.")]})
    channel = Channel("mic", stream, 101, origin=2.0, to_array=lambda a: a)
    now = iter([3.0, 4.0])
    channel.feed(np.zeros(RATE, dtype=np.float32), lambda: next(now))
    lines = channel.feed(np.zeros(RATE, dtype=np.float32), lambda: next(now))
    assert [round(t, 2) for t in (lines[0].start, lines[0].end)] == [2.5, 3.33]
    assert lines[0].text == "hello world."
    assert [round(d, 2) for d in channel.delays] == [0.42, 0.67]


def test_line_builder() -> None:
    lines = LineBuilder("mic")
    out = lines.add([(0.0, 0.2, " He"), (0.2, 0.3, "llo"), (2.0, 2.2, " again")], now=3.0)
    assert [line.text for line in out] == ["Hello"]  # a pause over GAP_S ends the line
    out = lines.add([(2.2, 2.4, " now?"), (2.5, 2.6, " Next")], now=4.0)
    assert [line.text for line in out] == ["again now?"]
    assert [line.text for line in lines.flush(5.0)] == ["Next"]
    assert lines.flush(5.0) == []


def test_words_and_wer() -> None:
    assert words("Ship the Kraken, Friday!") == ["ship", "the", "kraken", "friday"]
    assert word_error_rate(["a", "b", "c", "d"], ["a", "x", "c"]) == 0.5
    assert word_error_rate([], ["a"]) is None
    assert spread([]) == {"n": 0}
    assert spread([float(i) for i in range(1, 11)]) == {"n": 10, "p50": 5.5, "p90": 10.0, "max": 10.0}


def test_agreement_keeps_what_two_passes_agree_on() -> None:
    agreement = Agreement()
    assert agreement.update([(0.0, 0.3, " Hello"), (0.4, 0.6, " wor")]) == []
    final = agreement.update([(0.0, 0.3, " Hello"), (0.4, 0.7, " world"), (0.8, 1.0, " and")])
    assert final == [(0.0, 0.3, " Hello")]
    # The window moved on. The pass repeats " Hello" with a new time, and then agrees on " world".
    final = agreement.update([(0.05, 0.3, " Hello"), (0.4, 0.7, " world"), (0.8, 1.0, " again")])
    assert final == [(0.4, 0.7, " world")]
    assert agreement.update([(0.8, 1.0, " again"), (1.1, 1.3, " now")]) == [(0.8, 1.0, " again")]
    assert agreement.flush() == [(1.1, 1.3, " now")]


def test_feed_chunks_and_resamples() -> None:
    feed = Feed(chunk_s=1.0)
    assert feed.take() is None
    feed.push(np.ones(30000, dtype=np.float32), 48000, now=1.0)
    assert feed.take() is None
    assert feed.origin == 1.0 - 30000 / 48000
    feed.push(np.ones(30000, dtype=np.float32), 48000, now=2.0)
    chunk = feed.take()
    assert chunk is not None and chunk.shape == (RATE,) and chunk.dtype == np.float32
    assert feed.max_backlog_s == 1.25
    feed.push(np.ones(12000, dtype=np.float32), 48000, now=3.0)
    assert feed.take() is None
    rest = feed.take(last=True)  # 0.5 s of sound and 0.5 s of silence
    assert rest is not None and rest.shape == (RATE,) and rest[RATE // 8] == 1.0 and rest[-1] == 0.0
    assert feed.take(last=True) is None


def test_worker_feeds_both_channels_on_one_model() -> None:
    opened: list[tuple[str, ...]] = []

    def open_stream(names, args):
        opened.append(tuple(names))
        streams = {name: FakeStream({0: [(10, f" {name} says hi.")]}) for name in names}
        return streams.__getitem__, RATE // HOP + 1, lambda a: a, lambda: None

    feeds = {name: Feed(1.0) for name in ("mic", "system")}
    for name in feeds:
        feeds[name].push(np.zeros(2 * RATE, dtype=np.float32), RATE, now=2.0)
    args = SimpleNamespace(right=16, depth=1, chunk=1.0)
    stop, ready, results, errors = threading.Event(), threading.Event(), {}, []
    stop.set()  # drain what is queued, then finish
    with TemporaryDirectory() as tmp:
        output = Output(Path(tmp) / "live.jsonl")
        worker(("mic", "system"), feeds, open_stream, args, lambda: 5.0, ready, stop, output, results, errors)
        output.close()
        saved = (Path(tmp) / "live.jsonl").read_text().splitlines()
    assert errors == [] and ready.is_set() and opened == [("mic", "system")]
    assert [line.text for line in output.lines] == ["mic says hi.", "system says hi."]
    assert len(saved) == 2
    assert results["mic"]["audio_s"] == 2.0 and results["mic"]["final_delay_s"]["n"] == 1


def test_worker_reports_a_failed_load() -> None:
    def open_stream(names, args):
        raise RuntimeError("no model")

    stop, ready, errors = threading.Event(), threading.Event(), []
    worker(("mic",), {}, open_stream, None, lambda: 0.0, ready, stop, None, {}, errors)
    assert ready.is_set() and stop.is_set() and errors == ["mic: RuntimeError('no model')"]


if __name__ == "__main__":
    tests = [value for key, value in dict(globals()).items() if key.startswith("test_")]
    for test in tests:
        test()
        print(f"ok {test.__name__}")
    print(f"{len(tests)} passed")
