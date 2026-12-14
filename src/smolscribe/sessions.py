from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Literal, NamedTuple

from smolscribe.store import retention
from smolscribe.store.fields import FormatError
from smolscribe.store.session import Session, list_sessions

State = Literal["unfinished", "unprocessed", "transcribed", "empty", "broken"]


@dataclass(frozen=True)
class SessionRow:
    path: Path
    state: State
    created: datetime | None = None
    title: str | None = None
    voice_note: bool = False
    duration: float | None = None
    audio_size: int = 0
    keep_audio: bool = False
    delete_after: date | None = None
    audio_deleted: bool = False

    @property
    def can_process(self) -> bool:
        return self.state in ("unfinished", "unprocessed")

    @property
    def can_delete_audio(self) -> bool:
        return self.state == "transcribed" and self.audio_size > 0


def row(session: Session) -> SessionRow:
    try:
        meta = session.read_meta()
    except (FormatError, OSError):
        return SessionRow(session.path, "broken")
    size = retention.audio_size(session)
    kept = meta.retention
    if session.transcript_path.is_file():
        state: State = "transcribed"
    elif size == 0:
        state = "empty"
    else:
        state = "unfinished" if meta.unfinished else "unprocessed"
    return SessionRow(
        path=session.path,
        state=state,
        created=meta.session.created,
        title=meta.session.title,
        voice_note=meta.consent is None,
        duration=meta.session.duration_s,
        audio_size=size,
        keep_audio=kept is not None and kept.keep_audio,
        delete_after=None if kept is None or kept.keep_audio else kept.delete_after,
        audio_deleted=kept is not None and kept.audio_deleted_at is not None,
    )


def rows(root: Path) -> list[SessionRow]:
    return [row(session) for session in reversed(list_sessions(root))]


def delete_audio(path: Path, now: datetime) -> int:
    return retention.delete_audio(Session.open(path), now).size


class Expired(NamedTuple):
    sessions: int
    freed: int


def expire(root: Path, now: datetime) -> Expired:
    deleted = retention.expire(root, now)
    return Expired(len(deleted), sum(d.size for d in deleted))
