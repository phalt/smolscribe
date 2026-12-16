from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from smolscribe.asr.dictionary import Dictionary
from smolscribe.capture.wav import WavWriter
from smolscribe.model import Capture, Consent
from smolscribe.process.pipeline import NoAudioError, keep_reviewed_transcript, transcribe_session, transcribe_sound
from smolscribe.store.session import Session
from tests.asr.fakes import FakeTranscriber, tone_pcm

NOW = datetime(2026, 12, 13, 15, 5, tzinfo=UTC)


def write_wav(
    path: Path, rate: int, seconds: float, loud: list[tuple[float, float]], *, digital_silence: bool = False
) -> None:
    with WavWriter(path, rate) as wav:
        wav.write(tone_pcm(rate, seconds, loud, hiss=not digital_silence))


def make_session(
    tmp_path: Path, started: datetime, consent: Consent | None, capture: Capture, *, ended: bool = True
) -> Session:
    session = Session.create(tmp_path, started, consent)
    meta = session.read_meta()
    info = replace(meta.session, ended_at=started, duration_s=6.0) if ended else meta.session
    session.write_meta(replace(meta, session=info, capture=capture))
    return session


@pytest.fixture
def meeting(tmp_path: Path, started: datetime, consent: Consent) -> Session:
    capture = Capture(mic_device="Fake mic", system_source="fake-tap", mic_offset_s=0.5, system_offset_s=0.25)
    session = make_session(tmp_path, started, consent, capture)
    write_wav(session.mic_wav, 24000, 6.0, [(1.0, 2.0), (4.0, 4.5)])
    write_wav(session.system_wav, 48000, 6.0, [(2.0, 3.0)])
    return session


def test_utterances_are_in_session_time_and_in_order_across_channels(meeting: Session):
    utterances = transcribe_session(meeting, FakeTranscriber(), Dictionary(), NOW)

    assert [(u.id, u.channel, u.raw) for u in utterances] == [
        ("u0001", "mic", "words at 1"),
        ("u0002", "system", "words at 2"),
        ("u0003", "mic", "words at 4"),
    ]
    starts = [u.start for u in utterances]
    assert starts == pytest.approx([1.5, 2.25, 4.5], abs=0.002)
    assert utterances[1].end == pytest.approx(3.25, abs=0.002)
    assert meeting.read_transcript() == utterances


def test_the_dictionary_changes_text_and_keeps_raw(meeting: Session):
    transcriber = FakeTranscriber({2: "so for crack end we ship"})
    utterances = transcribe_session(meeting, transcriber, Dictionary(replace={"crack end": "Kraken"}), NOW)
    system = next(u for u in utterances if u.channel == "system")
    assert system.text == "so for Kraken we ship"
    assert system.raw == "so for crack end we ship"
    assert system.speaker is None
    assert not system.edited


def test_a_second_run_writes_the_same_transcript(meeting: Session):
    transcribe_session(meeting, FakeTranscriber(), Dictionary(), NOW)
    first = meeting.transcript_path.read_bytes()
    transcribe_session(meeting, FakeTranscriber(), Dictionary(), NOW)
    assert meeting.transcript_path.read_bytes() == first


def test_meta_gets_the_backend_model_and_time(meeting: Session):
    transcribe_session(meeting, FakeTranscriber(), Dictionary(), NOW)
    meta = meeting.read_meta()
    assert meta.asr is not None
    assert (meta.asr.backend, meta.asr.model, meta.asr.processed_at) == ("fake", "fake-model", NOW)
    assert meta.session.duration_s == 6.0


def test_a_voice_note_has_only_the_mic(tmp_path: Path, started: datetime):
    session = make_session(tmp_path, started, None, Capture(mic_device="Fake mic", mic_offset_s=0.1))
    write_wav(session.mic_wav, 24000, 3.0, [(1.0, 2.0)])
    transcriber = FakeTranscriber()
    utterances = transcribe_session(session, transcriber, Dictionary(), NOW)
    assert transcriber.calls == 1
    assert [(u.channel, u.start) for u in utterances] == [("mic", pytest.approx(1.1, abs=0.002))]


def test_an_unfinished_session_gets_its_duration_from_the_longest_wav(tmp_path: Path, started: datetime):
    capture = Capture(mic_offset_s=0.3, system_offset_s=0.2)
    session = make_session(tmp_path, started, None, capture, ended=False)
    write_wav(session.mic_wav, 24000, 4.0, [])
    write_wav(session.system_wav, 48000, 5.0, [])
    assert transcribe_session(session, FakeTranscriber(), Dictionary(), NOW) == []
    meta = session.read_meta()
    assert meta.session.duration_s == 5.2
    assert meta.unfinished


def test_missing_offsets_count_as_zero(tmp_path: Path, started: datetime):
    session = make_session(tmp_path, started, None, Capture())
    write_wav(session.mic_wav, 16000, 2.0, [(1.0, 1.5)])
    assert [u.start for u in transcribe_session(session, FakeTranscriber(), Dictionary(), NOW)] == [1.0]


def test_a_session_without_audio_fails(tmp_path: Path, started: datetime):
    session = make_session(tmp_path, started, None, Capture())
    with pytest.raises(NoAudioError, match="no mic.wav or system.wav"):
        transcribe_session(session, FakeTranscriber(), Dictionary(), NOW)
    assert not session.transcript_path.exists()


def test_a_reviewed_transcript_is_copied_aside_before_a_new_run(meeting: Session):
    utterances = transcribe_session(meeting, FakeTranscriber(), Dictionary(), NOW)
    assert keep_reviewed_transcript(meeting) is None
    meeting.write_transcript([replace(utterances[0], speaker="Sam"), *utterances[1:]])
    reviewed = meeting.transcript_path.read_bytes()

    assert keep_reviewed_transcript(meeting) == meeting.previous_transcript_path
    assert meeting.previous_transcript_path.read_bytes() == reviewed
    assert meeting.transcript_path.read_bytes() == reviewed


def test_a_call_channel_is_transcribed_one_part_at_a_time_between_digital_silences(tmp_path: Path, started: datetime):
    session = make_session(tmp_path, started, None, Capture(system_offset_s=0.25))
    write_wav(session.system_wav, 48000, 10.0, [(1.0, 2.0), (6.0, 7.5)], digital_silence=True)
    transcriber = FakeTranscriber()
    utterances = transcribe_session(session, transcriber, Dictionary(), NOW)
    assert transcriber.calls == 2
    assert [(u.start, u.end) for u in utterances] == [
        (pytest.approx(1.25, abs=0.002), pytest.approx(2.25, abs=0.002)),
        (pytest.approx(6.25, abs=0.002), pytest.approx(7.75, abs=0.002)),
    ]


def test_progress_counts_the_parts_by_length():
    audio = np.zeros(16000 * 10, dtype=np.float32)
    audio[16000 * 1 : 16000 * 2] = 0.5
    audio[16000 * 6 : 16000 * 8] = 0.5
    seen: list[float] = []
    transcribe_sound(FakeTranscriber(), audio, seen.append)
    assert seen == pytest.approx([0.0, 1.5 / 4, 1.5 / 4, 1.0])


def test_digital_silence_reports_done_with_no_pass():
    transcriber = FakeTranscriber()
    seen: list[float] = []
    assert transcribe_sound(transcriber, np.zeros(16000 * 3, dtype=np.float32), seen.append) == []
    assert (transcriber.calls, seen) == (0, [1.0])
