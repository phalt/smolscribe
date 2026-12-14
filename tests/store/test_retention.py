from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from smolscribe.model import Consent, Retention, Utterance
from smolscribe.store.retention import can_delete_audio, delete_audio, expire, is_due
from smolscribe.store.session import Session

NOW = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)
TEXT_FILES = ("meta.toml", "events.jsonl", "transcript.jsonl", "summary.md", "note.md", "live.jsonl")


def make(
    root: Path,
    second: int,
    *,
    retention: Retention | None,
    transcript: bool = True,
    ended: bool = True,
) -> Session:
    created = datetime(2026, 12, 14, 9, 30, second, tzinfo=UTC)
    session = Session.create(root, created, Consent(created, True, True))
    meta = session.read_meta()
    info = replace(meta.session, ended_at=created if ended else None, duration_s=60.0 if ended else None)
    session.write_meta(replace(meta, session=info, retention=retention))
    session.mic_wav.write_bytes(b"m" * 1000)
    session.system_wav.write_bytes(b"s" * 3000)
    for name in ("events.jsonl", "summary.md", "note.md", "live.jsonl", "mic.wav.bak"):
        (session.path / name).write_text("keep")
    if transcript:
        session.write_transcript([Utterance("u0001", 0.0, 1.0, "mic", "Hi", "Hi")])
    return session


def files(session: Session) -> set[str]:
    return {p.name for p in session.path.iterdir()}


DUE = Retention(keep_audio=False, delete_after=date(2026, 12, 21))


def test_deletes_only_the_two_wav_files_on_the_delete_after_day(tmp_path: Path):
    session = make(tmp_path, 0, retention=DUE)
    outside = tmp_path / "mic.wav"
    outside.write_bytes(b"not a session file")

    deleted = expire(tmp_path, NOW)

    assert [(d.session.id, d.size) for d in deleted] == [(session.id, 4000)]
    assert files(session) == {*TEXT_FILES, "mic.wav.bak"}
    assert outside.read_bytes() == b"not a session file"
    retention = session.read_meta().retention
    assert retention is not None and retention.audio_deleted_at == NOW


def test_keeps_audio_before_the_date(tmp_path: Path):
    session = make(tmp_path, 0, retention=Retention(keep_audio=False, delete_after=date(2026, 12, 22)))
    assert expire(tmp_path, NOW) == []
    assert {"mic.wav", "system.wav"} <= files(session)


def test_never_deletes_a_session_without_a_transcript(tmp_path: Path):
    unprocessed = make(tmp_path, 0, retention=DUE, transcript=False)
    unfinished = make(tmp_path, 1, retention=DUE, transcript=False, ended=False)

    assert expire(tmp_path, NOW) == []
    for session in (unprocessed, unfinished):
        assert {"mic.wav", "system.wav"} <= files(session)
        assert not can_delete_audio(session)
        with pytest.raises(ValueError, match="keeps its audio"):
            delete_audio(session, NOW)
        assert {"mic.wav", "system.wav"} <= files(session)


@pytest.mark.parametrize(
    "retention",
    [Retention(keep_audio=True), Retention(keep_audio=True, delete_after=date(2026, 12, 1)), None],
    ids=["keep", "keep-with-old-date", "no-retention-table"],
)
def test_does_nothing_to_a_session_that_keeps_its_audio_or_has_no_date(tmp_path: Path, retention):
    session = make(tmp_path, 0, retention=retention)
    before = {p.name: p.read_bytes() for p in session.path.iterdir()}
    assert not is_due(session, NOW.date())
    assert expire(tmp_path, NOW) == []
    assert {p.name: p.read_bytes() for p in session.path.iterdir()} == before


def test_a_broken_meta_keeps_its_audio_and_the_others_still_expire(tmp_path: Path):
    broken = make(tmp_path, 0, retention=DUE)
    broken.meta_path.write_text("not = [valid")
    good = make(tmp_path, 1, retention=DUE)

    assert [d.session.id for d in expire(tmp_path, NOW)] == [good.id]
    assert {"mic.wav", "system.wav"} <= files(broken)


def test_delete_by_hand_ignores_the_date_and_records_the_time(tmp_path: Path):
    session = make(tmp_path, 0, retention=Retention(keep_audio=True))
    session.system_wav.unlink()  # A voice note has only mic.wav.

    deleted = delete_audio(session, NOW)

    assert (deleted.size, [p.name for p in deleted.files]) == (1000, ["mic.wav"])
    assert files(session) == {*TEXT_FILES, "mic.wav.bak"}
    assert session.read_meta().retention == Retention(keep_audio=True, audio_deleted_at=NOW)
    assert not can_delete_audio(session)
