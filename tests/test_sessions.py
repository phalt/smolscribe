from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

from smolscribe import sessions
from smolscribe.model import Retention, SpeakerMark, Utterance
from smolscribe.store.session import Session

NOW = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)


def make(root: Path, minute: int, *, wav: bool = True, transcript: bool = False, ended: bool = True, **meta) -> Session:
    created = datetime(2026, 12, 14, 9, minute, tzinfo=UTC)
    session = Session.create(root, created, None)
    old = session.read_meta()
    info = replace(old.session, ended_at=created if ended else None, **meta.pop("info", {}))
    session.write_meta(replace(old, session=info, **meta))
    if wav:
        session.mic_wav.write_bytes(b"m" * 2000)
    if transcript:
        session.write_transcript([Utterance("u0001", 0.0, 1.0, "mic", "Hi", "Hi")])
    return session


def test_rows_are_newest_first_with_a_state_for_each_session(tmp_path: Path):
    make(tmp_path, 0, transcript=True, info={"title": "Sync"}, retention=Retention(False, date(2026, 12, 21)))
    make(tmp_path, 1)
    make(tmp_path, 2, ended=False)
    make(tmp_path, 3, wav=False)
    broken = make(tmp_path, 4)
    broken.meta_path.write_text("[session")

    rows = sessions.rows(tmp_path)

    assert [r.state for r in rows] == ["broken", "empty", "unfinished", "unprocessed", "transcribed"]
    assert [r.can_process for r in rows] == [False, False, True, True, False]
    done = rows[-1]
    assert (done.title, done.voice_note, done.audio_size, done.delete_after) == ("Sync", True, 2000, date(2026, 12, 21))
    assert done.can_delete_audio


def test_keep_audio_hides_the_date(tmp_path: Path):
    make(tmp_path, 0, transcript=True, retention=Retention(True, date(2026, 12, 21)))
    (row,) = sessions.rows(tmp_path)
    assert (row.keep_audio, row.delete_after) == (True, None)


def test_delete_audio_then_the_row_says_deleted(tmp_path: Path):
    session = make(tmp_path, 0, transcript=True)
    assert sessions.delete_audio(session.path, NOW) == 2000
    (row,) = sessions.rows(tmp_path)
    assert (row.audio_size, row.audio_deleted, row.can_delete_audio) == (0, True, False)
    assert session.transcript_path.is_file()


def test_a_transcribed_row_counts_its_words(tmp_path: Path):
    make(tmp_path, 0, transcript=True)
    make(tmp_path, 1)
    assert [r.words for r in sessions.rows(tmp_path)] == [0, 1]


def test_delete_transcript_then_the_row_says_scrubbed(tmp_path: Path):
    session = make(tmp_path, 0, transcript=True)
    (row,) = sessions.rows(tmp_path)
    assert row.can_delete_transcript and row.transcript_size == session.transcript_path.stat().st_size

    assert sessions.delete_transcript(session.path, NOW) == row.transcript_size
    (row,) = sessions.rows(tmp_path)
    assert (row.state, row.words, row.transcript_size) == ("scrubbed", 0, 0)
    assert not (row.can_process or row.can_delete_transcript)
    assert row.can_delete_audio
    assert sessions.delete_audio(session.path, NOW) == 2000


def test_expire_transcripts_counts_the_sessions_and_bytes(tmp_path: Path):
    session = make(tmp_path, 0, transcript=True, retention=Retention(False, note_written_at=NOW))
    size = session.transcript_path.stat().st_size
    assert sessions.expire_transcripts(tmp_path, NOW, 0) == (0, 0)
    assert sessions.expire_transcripts(tmp_path, NOW, 1) == (0, 0)
    assert sessions.expire_transcripts(tmp_path, datetime(2026, 12, 22, tzinfo=UTC), 1) == (1, size)


def _at(day: int, state: sessions.State = "transcribed", **fields) -> sessions.SessionRow:
    created = datetime(2026, 12, day, 9, 0, tzinfo=UTC)
    return sessions.SessionRow(Path(f"{day}"), state, created=created, **fields)


def test_stats_sum_the_last_7_days_and_count_notes_per_day():
    rows = [
        _at(15, duration=600.0, words=100),
        _at(15, "unprocessed", duration=60.0),
        _at(9, duration=1200.0, words=50),
        _at(8, duration=300.0, words=10),
        _at(1, duration=999.0, words=5),
        _at(14, "empty", duration=0.0),
    ]

    totals = sessions.stats(rows, date(2026, 12, 15))

    assert totals.last_7_days == [1200.0, 0.0, 0.0, 0.0, 0.0, 0.0, 660.0]
    assert (totals.week, totals.previous_week) == (1860.0, 300.0)
    assert (totals.sessions, totals.words) == (5, 165)
    assert totals.notes_per_day == {
        date(2026, 12, 15): 1,
        date(2026, 12, 9): 1,
        date(2026, 12, 8): 1,
        date(2026, 12, 1): 1,
    }


def test_a_row_adds_up_how_long_each_named_speaker_spoke(tmp_path: Path):
    session = make(tmp_path, 0)
    session.write_transcript(
        [
            Utterance("u0001", 0.0, 4.0, "mic", "Hi all", "Hi all"),
            Utterance("u0002", 5.0, 15.0, "system", "Hi Paul", "Hi Paul"),
            Utterance("u0003", 20.0, 26.0, "system", "Me too", "Me too", speaker="Priya"),
            Utterance("u0004", 30.0, 32.0, "system", "Thanks", "Thanks"),
        ]
    )
    with session.event_log() as log:
        log.append(SpeakerMark(4.5, "Sam", "system"))
        log.append(SpeakerMark(29.0, "Sam", "system"))

    (row,) = sessions.rows(tmp_path)

    assert row.words == 7
    assert dict(row.talk) == {"Sam": 12.0, "Priya": 6.0}


def test_people_are_the_named_speakers_of_the_last_30_days_most_sessions_first():
    rows = [
        _at(15, talk=(("Paul", 900.0), ("Sam", 60.0), ("All", 30.0))),
        _at(14, talk=(("Priya", 600.0), ("Sam", 120.0), ("paul", 10.0))),
        _at(13, talk=(("Priya", 300.0),)),
        _at(12, talk=(("Alex", 600.0),)),
        _at(14, "scrubbed"),
        sessions.SessionRow(Path("x"), "transcribed", created=datetime(2026, 11, 15, tzinfo=UTC), talk=(("Old", 1.0),)),
    ]

    people = sessions.people(rows, date(2026, 12, 15), "Paul")

    assert people == [
        sessions.Person("Priya", 2, 900.0),
        sessions.Person("Sam", 2, 180.0),
        sessions.Person("Alex", 1, 600.0),
    ]
