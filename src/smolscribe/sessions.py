from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Literal, NamedTuple

from smolscribe.store import retention
from smolscribe.store.fields import FormatError
from smolscribe.store.session import Session, list_sessions

State = Literal["unfinished", "unprocessed", "transcribed", "scrubbed", "empty", "broken"]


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
    words: int = 0
    transcript_size: int = 0

    @property
    def can_process(self) -> bool:
        return self.state in ("unfinished", "unprocessed")

    @property
    def can_delete_audio(self) -> bool:
        return self.state in ("transcribed", "scrubbed") and self.audio_size > 0

    @property
    def can_delete_transcript(self) -> bool:
        return self.state == "transcribed"


def row(session: Session) -> SessionRow:
    try:
        meta = session.read_meta()
    except (FormatError, OSError):
        return SessionRow(session.path, "broken")
    size = retention.audio_size(session)
    kept = meta.retention
    if session.transcript_path.is_file():
        state: State = "transcribed"
    elif kept is not None and kept.transcript_deleted_at is not None:
        state = "scrubbed"
    elif size == 0:
        state = "empty"
    else:
        state = "unfinished" if meta.unfinished else "unprocessed"
    return SessionRow(
        path=session.path,
        state=state,
        words=_words(session) if state == "transcribed" else 0,
        created=meta.session.created,
        title=meta.session.title or _suggested_title(session),
        voice_note=meta.consent is None,
        duration=meta.session.duration_s,
        audio_size=size,
        keep_audio=kept is not None and kept.keep_audio,
        delete_after=None if kept is None or kept.keep_audio else kept.delete_after,
        audio_deleted=kept is not None and kept.audio_deleted_at is not None,
        transcript_size=retention.transcript_size(session) if state == "transcribed" else 0,
    )


def _suggested_title(session: Session) -> str | None:
    try:
        return session.read_labels().title
    except (OSError, FormatError):
        return None


def _words(session: Session) -> int:
    try:
        return sum(len(u.text.split()) for u in session.read_transcript())
    except (FormatError, OSError):
        return 0


def rows(root: Path) -> list[SessionRow]:
    return [row(session) for session in reversed(list_sessions(root))]


def delete_audio(path: Path, now: datetime) -> int:
    return retention.delete_audio(Session.open(path), now).size


def delete_transcript(path: Path, now: datetime) -> int:
    return retention.delete_transcript(Session.open(path), now).size


class Expired(NamedTuple):
    sessions: int
    freed: int


def expire(root: Path, now: datetime) -> Expired:
    deleted = retention.expire(root, now)
    return Expired(len(deleted), sum(d.size for d in deleted))


def expire_transcripts(root: Path, now: datetime, days: int) -> Expired:
    deleted = retention.expire_transcripts(root, now, days)
    return Expired(len(deleted), sum(d.size for d in deleted))


@dataclass(frozen=True)
class Stats:
    week: float
    previous_week: float
    sessions: int
    words: int
    last_7_days: list[float]
    notes_per_day: Counter[date]


def stats(rows: list[SessionRow], today: date) -> Stats:
    days = [0.0] * 14
    notes: Counter[date] = Counter()
    for r in rows:
        if r.created is None:
            continue
        day = r.created.date()
        ago = (today - day).days
        if 0 <= ago < 14:
            days[13 - ago] += r.duration or 0.0
        if r.state == "transcribed":
            notes[day] += 1
    counted = [r for r in rows if r.state not in ("empty", "broken")]
    return Stats(
        week=sum(days[7:]),
        previous_week=sum(days[:7]),
        sessions=len(counted),
        words=sum(r.words for r in counted),
        last_7_days=days[7:],
        notes_per_day=notes,
    )
