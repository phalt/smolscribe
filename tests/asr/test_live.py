import numpy as np

from smolscribe.asr.base import SAMPLE_RATE, Segment
from smolscribe.asr.live import Agreement, LineBuilder, LiveChannel, is_silent
from smolscribe.model import LiveLine
from tests.asr.fakes import FakeLive, FakeStreaming


def tokens(*words: tuple[float, str]) -> list[Segment]:
    return [Segment(start, start + 0.3, text) for start, text in words]


def test_a_token_is_final_only_when_two_passes_agree():
    agreement = Agreement()
    assert agreement.update(tokens((0.0, " Ship"), (0.4, " it"))) == []
    assert agreement.update(tokens((0.0, " Ship"), (0.4, " that"), (0.8, " now"))) == tokens((0.0, " Ship"))
    assert [t.text for t in agreement.pending] == [" that", " now"]


def test_a_final_token_is_not_given_again_when_a_later_pass_repeats_it():
    agreement = Agreement()
    agreement.update(tokens((0.0, " Ship"), (0.4, " it")))
    agreement.update(tokens((0.0, " Ship"), (0.4, " it")))
    # The next window starts later and gives "it" again with a moved time.
    assert agreement.update(tokens((0.35, " it"), (0.8, " now"))) == []
    assert agreement.update(tokens((0.35, " it"), (0.8, " now"))) == tokens((0.8, " now"))


def test_flush_makes_the_pending_tokens_final():
    agreement = Agreement()
    agreement.update(tokens((0.0, " Bye.")))
    assert agreement.flush() == tokens((0.0, " Bye."))
    assert agreement.pending == []


def test_lines_end_at_a_sentence_end_and_at_a_gap():
    builder = LineBuilder("mic")
    lines = builder.add(tokens((0.0, " Hello"), (0.4, " there."), (1.0, " Next"), (3.0, " part")))
    assert lines == [LiveLine("mic", 0.0, 0.7, "Hello there."), LiveLine("mic", 1.0, 1.3, "Next")]
    assert builder.flush() == [LiveLine("mic", 3.0, 3.3, "part")]


def chunk(loud: bool, seconds: float = 2.0) -> np.ndarray:
    t = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    return (0.5 * np.sin(2 * np.pi * 440 * t) if loud else np.zeros(len(t))).astype(np.float32)


def test_a_channel_gives_lines_in_session_time():
    backend = FakeLive()
    live = LiveChannel("system", window_s=12.0, origin=10.0)
    lines = live.add(chunk(True), backend) + live.add(chunk(True), backend)
    assert lines == [LiveLine("system", 10.0 + i / 2, 10.4 + i / 2, f"w{i}.") for i in range(4)]
    lines = live.add(chunk(False), backend) + live.finish()
    assert [line.text for line in lines] == ["w4.", "w5.", "w6.", "w7."]


def test_a_silent_chunk_gets_a_pass_only_while_words_are_pending():
    backend = FakeLive(" w{}")
    live = LiveChannel("mic", window_s=12.0, origin=0.0)
    live.add(chunk(True), backend)
    assert live.draft == "w0 w1 w2 w3"
    live.add(chunk(False), backend)
    assert backend.passes == 2
    lines = live.add(chunk(False), backend)
    assert backend.passes == 2
    assert lines == [LiveLine("mic", 0.0, 1.9, "w0 w1 w2 w3")]
    live.add(chunk(False), backend)
    assert backend.passes == 2
    assert live.draft == ""


def test_silence_is_below_minus_50_dbfs():
    assert is_silent(np.zeros(100, dtype=np.float32))
    assert is_silent(np.full(100, 0.001, dtype=np.float32))
    assert not is_silent(np.full(100, 0.01, dtype=np.float32))


def test_when_the_window_passes_the_final_text_a_pass_starts_at_a_word():
    agreement = Agreement()
    agreement.update(tokens((20.0, " ship"), (20.4, " it"), (20.8, " now")))
    hypothesis = tokens((20.5, "it"), (20.6, " now"), (21.0, " please"))
    assert agreement.update(hypothesis, edge=20.5) == tokens((20.6, " now"))
    assert [t.text for t in agreement.pending] == [" please"]


def test_pending_words_that_left_the_window_do_not_block_the_rest():
    agreement = Agreement()
    agreement.update(tokens((10.0, " old"), (12.0, " ship"), (12.4, " it")))
    assert agreement.update(tokens((12.0, " ship"), (12.4, " it"), (12.8, " now")), edge=11.0) == tokens(
        (12.0, " ship"), (12.4, " it")
    )


class Gaps(FakeLive):
    """Gives no tokens on the passes in `empty`, counted from 1, as the real model sometimes does on speech."""

    def __init__(self, empty: set[int]) -> None:
        super().__init__(" w{}")
        self.empty = empty

    def tokens(self, audio: np.ndarray) -> list[Segment]:
        found = super().tokens(audio)
        return [] if self.passes in self.empty else found


def test_an_empty_pass_on_speech_keeps_the_pending_words():
    live = LiveChannel("mic", window_s=12.0, origin=0.0)
    backend = Gaps({2, 3})
    live.add(chunk(True), backend)
    live.add(chunk(True), backend)
    live.add(chunk(True), backend)
    assert live.draft.startswith("w0 w1 w2 w3")
    live.add(chunk(True), backend)
    assert backend.passes == 4
    assert live.draft.startswith("w0")


def test_the_pending_words_wait_only_a_few_empty_passes():
    live = LiveChannel("mic", window_s=12.0, origin=0.0)
    backend = Gaps({2, 3, 4})
    for _ in range(4):
        live.add(chunk(True), backend)
    assert live.draft == ""


def test_a_streaming_backend_gives_its_tokens_at_once_in_session_time():
    backend = FakeStreaming()
    live = LiveChannel("system", window_s=12.0, origin=10.0)
    lines = live.add(chunk(True), backend)
    assert lines == [LiveLine("system", 10.0 + i / 2, 10.4 + i / 2, f"s{i}.") for i in range(3)]
    assert len(backend.streams) == 1


def test_a_streaming_backend_gets_silence_too_so_its_times_stay_right():
    backend = FakeStreaming()
    live = LiveChannel("mic", window_s=12.0, origin=0.0)
    live.add(chunk(False), backend)
    live.add(chunk(False), backend)
    lines = live.add(chunk(True), backend) + live.finish()
    assert [(line.start, line.text) for line in lines] == [(4.0 + i / 2, f"s{8 + i}.") for i in range(4)]
    assert live.passes == 3
    assert backend.streams[0].ended
