from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path

from smolscribe.model import Retention
from smolscribe.store.fields import FormatError
from smolscribe.store.session import Session, list_sessions

AUDIO_FILES = ("mic.wav", "system.wav")


@dataclass(frozen=True)
class Deleted:
    session: Session
    files: list[Path]
    size: int


def audio_files(session: Session) -> list[Path]:
    return [path for name in AUDIO_FILES if (path := session.path / name).is_file()]


def audio_size(session: Session) -> int:
    return sum(path.stat().st_size for path in audio_files(session))


def can_delete_audio(session: Session) -> bool:
    """Audio is the only copy of an unprocessed session, so it stays until `transcript.jsonl` exists."""
    return session.transcript_path.is_file() and bool(audio_files(session))


def is_due(session: Session, today: date) -> bool:
    retention = session.read_meta().retention
    if retention is None or retention.keep_audio or retention.delete_after is None:
        return False
    return retention.delete_after <= today and can_delete_audio(session)


def delete_audio(session: Session, now: datetime) -> Deleted:
    if not can_delete_audio(session):
        raise ValueError(f"{session.id} has no transcript or no audio, so smolscribe keeps its audio")
    files = audio_files(session)
    size = sum(path.stat().st_size for path in files)
    for path in files:
        path.unlink()
    meta = session.read_meta()
    retention = meta.retention or Retention(keep_audio=False)
    session.write_meta(replace(meta, retention=replace(retention, audio_deleted_at=now)))
    return Deleted(session, files, size)


def expire(root: Path, now: datetime) -> list[Deleted]:
    deleted: list[Deleted] = []
    for session in list_sessions(root):
        try:
            if is_due(session, now.date()):
                deleted.append(delete_audio(session, now))
        except FormatError:
            continue
    return deleted
