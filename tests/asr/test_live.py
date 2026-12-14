import numpy as np

from smolscribe.asr.base import SAMPLE_RATE, Segment
from smolscribe.asr.live import Agreement, LineBuilder, LiveChannel, is_silent
from smolscribe.model import LiveLine
from tests.asr.fakes import FakeLive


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
    live.add(chunk(False), backend)  # confirms the pending words
    assert backend.passes == 2
    lines = live.add(chunk(False), backend)  # nothing pending: no pass, and the open line ends
    assert backend.passes == 2
    assert lines == [LiveLine("mic", 0.0, 1.9, "w0 w1 w2 w3")]
    live.add(chunk(False), backend)
    assert backend.passes == 2
    assert live.draft == ""


def test_silence_is_below_minus_50_dbfs():
    assert is_silent(np.zeros(100, dtype=np.float32))
    assert is_silent(np.full(100, 0.001, dtype=np.float32))
    assert not is_silent(np.full(100, 0.01, dtype=np.float32))
