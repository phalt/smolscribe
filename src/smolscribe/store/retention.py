from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path

from smolscribe.model import Retention
from smolscribe.store.fields import FormatError
from smolscribe.store.session import Session, list_sessions

AUDIO_FILES = ("mic.wav", "system.wav")
TRANSCRIPT_FILES = (
    "transcript.jsonl",
    "transcript.prev.jsonl",
    "voices.jsonl",
    "live.jsonl",
    "events.jsonl",
    "annotations.jsonl",
    "summary.md",
    "note.md",
)


@dataclass(frozen=True)
class Deleted:
    session: Session
    files: list[Path]
    size: int


def _files(session: Session, names: tuple[str, ...]) -> list[Path]:
    return [path for name in names if (path := session.path / name).is_file()]


def audio_files(session: Session) -> list[Path]:
    return _files(session, AUDIO_FILES)


def audio_size(session: Session) -> int:
    return sum(path.stat().st_size for path in audio_files(session))


def transcript_files(session: Session) -> list[Path]:
    return _files(session, TRANSCRIPT_FILES)


def transcript_size(session: Session) -> int:
    return sum(path.stat().st_size for path in transcript_files(session))


def is_scrubbed(session: Session) -> bool:
    retention = session.read_meta().retention
    return retention is not None and retention.transcript_deleted_at is not None


def can_delete_audio(session: Session) -> bool:
    processed = session.transcript_path.is_file() or is_scrubbed(session)
    return processed and bool(audio_files(session))


def is_due(session: Session, today: date) -> bool:
    retention = session.read_meta().retention
    if retention is None or retention.keep_audio or retention.delete_after is None:
        return False
    return retention.delete_after <= today and can_delete_audio(session)


def _delete(session: Session, files: list[Path], deleted_at: dict[str, datetime]) -> Deleted:
    size = sum(path.stat().st_size for path in files)
    for path in files:
        path.unlink()
    meta = session.read_meta()
    retention = meta.retention or Retention(keep_audio=False)
    session.write_meta(replace(meta, retention=replace(retention, **deleted_at)))
    return Deleted(session, files, size)


def delete_audio(session: Session, now: datetime) -> Deleted:
    if not can_delete_audio(session):
        raise ValueError(f"{session.id} has no transcript or no audio, so smolscribe keeps its audio")
    return _delete(session, audio_files(session), {"audio_deleted_at": now})


def delete_transcript(session: Session, now: datetime) -> Deleted:
    if not session.transcript_path.is_file():
        raise ValueError(f"{session.id} has no transcript")
    return _delete(session, transcript_files(session), {"transcript_deleted_at": now})


def transcript_is_due(session: Session, today: date, days: int) -> bool:
    retention = session.read_meta().retention
    if days <= 0 or retention is None or retention.note_written_at is None:
        return False
    written = retention.note_written_at.date()
    return written + timedelta(days=days) <= today and session.transcript_path.is_file()


def expire(root: Path, now: datetime) -> list[Deleted]:
    deleted: list[Deleted] = []
    for session in list_sessions(root):
        try:
            if is_due(session, now.date()):
                deleted.append(delete_audio(session, now))
        except FormatError:
            continue
    return deleted


def expire_transcripts(root: Path, now: datetime, days: int) -> list[Deleted]:
    deleted: list[Deleted] = []
    if days <= 0:
        return deleted
    for session in list_sessions(root):
        try:
            if transcript_is_due(session, now.date(), days):
                deleted.append(delete_transcript(session, now))
        except FormatError:
            continue
    return deleted
