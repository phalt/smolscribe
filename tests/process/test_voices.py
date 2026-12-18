from dataclasses import replace
from pathlib import Path

import pytest

from smolscribe.asr.base import VoicePart
from smolscribe.capture.wav import WavWriter
from smolscribe.model import Note, SpeakerMark, Utterance, VoiceSpan
from smolscribe.process.voices import people, spans, suggestions, update_voices, with_voices
from smolscribe.store.session import Session
from tests.asr.fakes import tone_pcm
from tests.tui import scenes


def line(id: str, start: float, end: float, channel="system", text="Yes.", voice: str | None = None) -> Utterance:
    return Utterance(id, start, end, channel, text, text, voice=voice)


def test_letters_follow_the_order_of_first_speech_and_times_get_the_offset():
    parts = [VoicePart(5.0, 6.0, 0), VoicePart(1.0, 2.0, 3), VoicePart(7.0, 8.0, 3)]
    assert spans(parts, 0.25) == [VoiceSpan(1.25, 2.25, "A"), VoiceSpan(5.25, 6.25, "B"), VoiceSpan(7.25, 8.25, "A")]


def test_letters_go_past_z():
    found = spans([VoicePart(float(n), n + 0.5, n) for n in range(28)], 0.0)
    assert [s.voice for s in found[24:]] == ["Y", "Z", "AA", "AB"]


def test_a_call_line_gets_the_voice_that_overlaps_it_most_and_a_mic_line_gets_none():
    found = [VoiceSpan(0.0, 1.5, "A"), VoiceSpan(1.5, 4.0, "B")]
    lines = [line("u1", 1.0, 3.0), line("u2", 1.0, 3.0, channel="mic", voice="A"), line("u3", 9.0, 10.0, voice="A")]
    assert [u.voice for u in with_voices(lines, found)] == ["B", None, None]


def test_the_count_of_people_comes_from_the_call_marks_without_group_names():
    marks = [
        SpeakerMark(1.0, "Sam", "system"),
        SpeakerMark(2.0, "sam", "system"),
        SpeakerMark(3.0, "Priya", "system"),
        SpeakerMark(4.0, "All", "system"),
        SpeakerMark(5.0, "Paul", "mic"),
        Note(6.0, "x"),
    ]
    assert people(marks) == 2
    assert people([SpeakerMark(1.0, "ALL", "system")]) is None
    assert people([]) is None


def test_a_mark_suggests_a_name_for_the_voice_of_the_next_call_line():
    lines = [
        line("u1", 1.0, 2.0, voice="A"),
        line("u2", 3.0, 4.0, channel="mic"),
        line("u3", 5.0, 6.0, voice="B"),
        line("u4", 30.0, 31.0, voice="C"),
    ]
    marks = [SpeakerMark(4.5, "Jeremy", "system"), SpeakerMark(9.0, "Everyone", "system")]
    assert suggestions(lines, marks) == {"B": "Jeremy"}


def test_a_mark_too_long_before_the_next_call_line_suggests_nothing():
    assert suggestions([line("u1", 20.0, 21.0, voice="A")], [SpeakerMark(4.0, "Jeremy", "system")]) == {}


def test_an_introduction_suggests_a_name_and_the_most_votes_win():
    lines = [
        line("u1", 1.0, 2.0, text="Hi, I'm Henry. I joined three weeks ago.", voice="A"),
        line("u2", 5.0, 6.0, voice="A"),
        line("u3", 9.0, 10.0, voice="A"),
    ]
    marks = [SpeakerMark(4.5, "Hayden", "system"), SpeakerMark(8.5, "Hayden", "system")]
    assert suggestions(lines, marks) == {"A": "Hayden"}
    assert suggestions(lines, []) == {"A": "Henry"}


class FakeSplitter:
    def __init__(self) -> None:
        self.calls: list[tuple[int, int | None]] = []

    def split(self, audio, people, progress=None) -> list[VoicePart]:
        self.calls.append((len(audio), people))
        if progress is not None:
            progress(0.5)
        return [VoicePart(0.0, 30.0, 1), VoicePart(30.0, 80.0, 0)]


class Wrap:
    review_path: Path | None = None


@pytest.fixture
def session(tmp_path: Path) -> Session:
    wrap = Wrap()
    scenes.transcript(wrap, tmp_path)
    assert wrap.review_path is not None
    found = Session(wrap.review_path)
    with WavWriter(found.system_wav, 16000) as wav:
        wav.write(tone_pcm(16000, 2.0, [(0.5, 1.5)]))
    return found


def test_update_splits_once_then_reads_voices_jsonl_again(session: Session):
    splitter = FakeSplitter()
    seen: list[float] = []
    assert update_voices(session, lambda: splitter, seen.append)
    assert splitter.calls == [(32_000, 2)]
    assert seen == [0.5, 1.0]
    voiced = {u.id: u.voice for u in session.read_transcript()}
    assert voiced["u0001"] == "A" and voiced["u0011"] == "B" and voiced["u0002"] is None

    session.write_transcript([replace(u, voice=None) for u in session.read_transcript()])
    assert update_voices(session, None)
    assert splitter.calls == [(32_000, 2)]
    assert {u.id: u.voice for u in session.read_transcript()} == voiced


def test_update_without_a_model_or_voices_jsonl_does_nothing(session: Session):
    before = session.transcript_path.read_bytes()
    assert not update_voices(session, None)
    assert session.transcript_path.read_bytes() == before
    assert not session.voices_path.exists()


def test_update_without_system_wav_does_nothing(session: Session):
    session.system_wav.unlink()
    splitter = FakeSplitter()
    assert not update_voices(session, lambda: splitter)
    assert splitter.calls == []
