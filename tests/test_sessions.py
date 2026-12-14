from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

from smolscribe import sessions
from smolscribe.model import Retention, Utterance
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
