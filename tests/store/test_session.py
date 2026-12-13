from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smolscribe.model import Consent, Note, Pause, Utterance
from smolscribe.store.session import EventLog, Session, is_session_id, list_sessions


def test_create_names_the_folder_by_start_time_to_the_second(tmp_path: Path, started: datetime, consent: Consent):
    session = Session.create(tmp_path / "sessions", started, consent)
    assert session.path == tmp_path / "sessions" / "2026-12-13_140005"
    assert session.id == "2026-12-13_140005"


def test_create_writes_meta_before_any_audio(tmp_path: Path, started: datetime, consent: Consent):
    session = Session.create(tmp_path, started, consent)
    assert sorted(p.name for p in session.path.iterdir()) == ["meta.toml"]
    meta = session.read_meta()
    assert meta.session.id == session.id
    assert meta.session.created == started
    assert meta.consent == consent


def test_a_new_session_is_unfinished_until_ended_at_is_set(tmp_path: Path, started: datetime, consent: Consent):
    session = Session.create(tmp_path, started, consent)
    assert session.is_unfinished()
    meta = session.read_meta()
    session.write_meta(replace(meta, session=replace(meta.session, ended_at=started + timedelta(minutes=5))))
    assert not session.is_unfinished()


def test_two_sessions_in_the_same_second_collide(tmp_path: Path, started: datetime, consent: Consent):
    Session.create(tmp_path, started, consent)
    with pytest.raises(FileExistsError):
        Session.create(tmp_path, started.replace(microsecond=999), consent)


def test_create_needs_a_utc_offset(tmp_path: Path, started: datetime, consent: Consent):
    with pytest.raises(ValueError, match="UTC offset"):
        Session.create(tmp_path, started.replace(tzinfo=None), consent)


def test_write_meta_refuses_a_different_id(tmp_path: Path, started: datetime, consent: Consent):
    session = Session.create(tmp_path, started, consent)
    meta = session.read_meta()
    with pytest.raises(ValueError, match="does not match folder"):
        session.write_meta(replace(meta, session=replace(meta.session, id="2026-12-13_150000")))


def test_write_meta_leaves_no_temp_file(tmp_path: Path, started: datetime, consent: Consent):
    session = Session.create(tmp_path, started, consent)
    session.write_meta(session.read_meta())
    assert sorted(p.name for p in session.path.iterdir()) == ["meta.toml"]


def test_open_needs_meta_toml(tmp_path: Path, started: datetime, consent: Consent):
    created = Session.create(tmp_path, started, consent)
    assert Session.open(created.path) == created
    with pytest.raises(FileNotFoundError, match="no meta.toml"):
        Session.open(tmp_path / "elsewhere")


def test_list_sessions_is_oldest_first_and_skips_other_folders(tmp_path: Path, started: datetime, consent: Consent):
    later = Session.create(tmp_path, started + timedelta(hours=1), consent)
    earlier = Session.create(tmp_path, started, consent)
    (tmp_path / "2026-12-13_160000").mkdir()  # no meta.toml
    (tmp_path / "notes").mkdir()
    (tmp_path / "2026-12-13_170000").write_text("a file")
    assert list_sessions(tmp_path) == [earlier, later]


def test_list_sessions_of_a_missing_root_is_empty(tmp_path: Path):
    assert list_sessions(tmp_path / "missing") == []


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("2026-12-13_140005", True),
        ("2026-12-13_1400", False),
        ("2026-1-3_140005", False),
        ("2026-12-13_140005_x", False),
    ],
)
def test_is_session_id(name: str, expected: bool):
    assert is_session_id(name) is expected


def test_event_log_is_readable_after_each_append_without_close(tmp_path: Path, started: datetime, consent: Consent):
    session = Session.create(tmp_path, started, consent)
    assert session.read_events() == []
    with session.event_log() as log:
        log.append(Note(t=1.5, text="first"))
        assert session.read_events() == [Note(t=1.5, text="first")]
        log.append(Pause(t=2.0, action="start"))
        assert session.read_events() == [Note(t=1.5, text="first"), Pause(t=2.0, action="start")]


def test_event_log_refuses_to_append_to_an_old_log(tmp_path: Path):
    path = tmp_path / "events.jsonl"
    path.write_bytes(b'{"t": 1.0, "type": "no')
    with pytest.raises(FileExistsError):
        EventLog(path)


def test_transcript_round_trips_through_the_folder(tmp_path: Path, started: datetime, consent: Consent):
    session = Session.create(tmp_path, started, consent)
    utterances = [Utterance(id="u0001", start=0.5, end=2.0, channel="mic", text="Hello", raw="Hello")]
    session.write_transcript(utterances)
    assert session.read_transcript() == utterances
    session.write_transcript([])
    assert session.read_transcript() == []
