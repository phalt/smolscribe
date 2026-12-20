"""The folder name never changes (D15). `Session.create` writes `meta.toml` at consent, before any audio (D6)."""

import os
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import Self

from smolscribe.model import (
    Bookmark,
    Consent,
    Event,
    Labels,
    LiveLine,
    Meta,
    Note,
    SessionInfo,
    Utterance,
    VoiceSpan,
)
from smolscribe.store.annotations import Annotation, encode_annotations, parse_annotations
from smolscribe.store.events import encode_event, parse_events
from smolscribe.store.labels import labels_to_toml, parse_labels
from smolscribe.store.live import encode_line, parse_live
from smolscribe.store.meta import meta_to_toml, parse_meta
from smolscribe.store.transcript import encode_transcript, parse_transcript
from smolscribe.store.voices import encode_voices, parse_voices

SESSION_ID_FORMAT = "%Y-%m-%d_%H%M%S"


def session_id(created: datetime) -> str:
    return created.strftime(SESSION_ID_FORMAT)


def is_session_id(name: str) -> bool:
    try:
        parsed = datetime.strptime(name, SESSION_ID_FORMAT)
    except ValueError:
        return False
    # strptime accepts some short fields, such as "2026-1-5". Only the exact form is a session id.
    return session_id(parsed) == name


@dataclass(frozen=True)
class Session:
    """Every read goes to disk, so each stage can run again from the files."""

    path: Path

    @classmethod
    def create(cls, root: Path, created: datetime, consent: Consent | None) -> Self:
        """Raises FileExistsError when a session already started in the same second."""
        if created.utcoffset() is None:
            raise ValueError("created must carry a UTC offset (D7)")
        session = cls(root / session_id(created))
        root.mkdir(parents=True, exist_ok=True)
        session.path.mkdir()
        session.write_meta(Meta(session=SessionInfo(id=session.id, created=created), consent=consent))
        return session

    @classmethod
    def open(cls, path: Path) -> Self:
        session = cls(path)
        if not session.meta_path.is_file():
            raise FileNotFoundError(f"not a session folder, no meta.toml: {path}")
        return session

    @property
    def id(self) -> str:
        return self.path.name

    @property
    def meta_path(self) -> Path:
        return self.path / "meta.toml"

    @property
    def events_path(self) -> Path:
        return self.path / "events.jsonl"

    @property
    def annotations_path(self) -> Path:
        return self.path / "annotations.jsonl"

    @property
    def live_path(self) -> Path:
        return self.path / "live.jsonl"

    @property
    def transcript_path(self) -> Path:
        return self.path / "transcript.jsonl"

    @property
    def previous_transcript_path(self) -> Path:
        return self.path / "transcript.prev.jsonl"

    @property
    def summary_path(self) -> Path:
        return self.path / "summary.md"

    @property
    def labels_path(self) -> Path:
        return self.path / "labels.toml"

    @property
    def note_path(self) -> Path:
        return self.path / "note.md"

    @property
    def mic_wav(self) -> Path:
        return self.path / "mic.wav"

    @property
    def system_wav(self) -> Path:
        return self.path / "system.wav"

    def read_meta(self) -> Meta:
        return parse_meta(self.meta_path.read_text(encoding="utf-8"), str(self.meta_path))

    def write_meta(self, meta: Meta) -> None:
        if meta.session.id != self.id:
            raise ValueError(f"meta id {meta.session.id!r} does not match folder {self.id!r} (D15)")
        _write_atomic(self.meta_path, meta_to_toml(meta).encode())

    def is_unfinished(self) -> bool:
        return self.read_meta().unfinished

    def event_log(self) -> "EventLog":
        return EventLog(self.events_path)

    def read_events(self) -> list[Event]:
        if not self.events_path.exists():
            return []
        return parse_events(self.events_path.read_bytes(), str(self.events_path))

    def read_annotations(self) -> list[Annotation]:
        """The notes and bookmarks: from `annotations.jsonl` when review changed them, else from the events (D27)."""
        if self.annotations_path.exists():
            return parse_annotations(self.annotations_path.read_bytes(), str(self.annotations_path))
        return [e for e in self.read_events() if isinstance(e, Note | Bookmark)]

    def write_annotations(self, annotations: Iterable[Annotation]) -> None:
        _write_atomic(self.annotations_path, encode_annotations(annotations))

    def read_timeline_events(self) -> list[Event]:
        """The events for merge: speaker marks and pauses from `events.jsonl`, notes from `read_annotations`."""
        kept: list[Event] = [e for e in self.read_events() if not isinstance(e, Note | Bookmark)]
        return kept + self.read_annotations()

    def live_log(self) -> "LiveLog":
        return LiveLog(self.live_path)

    def read_live(self) -> list[LiveLine]:
        if not self.live_path.exists():
            return []
        return parse_live(self.live_path.read_bytes(), str(self.live_path))

    def read_transcript(self) -> list[Utterance]:
        return parse_transcript(self.transcript_path.read_bytes(), str(self.transcript_path))

    def write_transcript(self, utterances: Iterable[Utterance]) -> None:
        _write_atomic(self.transcript_path, encode_transcript(utterances))

    @property
    def voices_path(self) -> Path:
        return self.path / "voices.jsonl"

    def read_voices(self) -> list[VoiceSpan] | None:
        """None when the voice split has not run."""
        if not self.voices_path.is_file():
            return None
        return parse_voices(self.voices_path.read_bytes(), str(self.voices_path))

    def write_voices(self, spans: Iterable[VoiceSpan]) -> None:
        _write_atomic(self.voices_path, encode_voices(spans))

    def read_summary(self) -> str | None:
        return self.summary_path.read_text(encoding="utf-8") if self.summary_path.is_file() else None

    def write_summary(self, content: str) -> None:
        _write_atomic(self.summary_path, content.encode())

    def read_labels(self) -> Labels:
        if not self.labels_path.is_file():
            return Labels()
        return parse_labels(self.labels_path.read_text(encoding="utf-8"), str(self.labels_path))

    def write_labels(self, labels: Labels) -> None:
        _write_atomic(self.labels_path, labels_to_toml(labels).encode())

    def write_note(self, content: str) -> None:
        """Each render replaces this copy. D5 covers only the vault."""
        _write_atomic(self.note_path, content.encode())


def list_sessions(root: Path) -> list[Session]:
    if not root.is_dir():
        return []
    found = (p for p in root.iterdir() if p.is_dir() and is_session_id(p.name) and (p / "meta.toml").is_file())
    return [Session(p) for p in sorted(found)]


class AppendLog:
    """One JSON line per write, flushed to disk. The log must be new. An append to an old log can join a new line
    to a line that a crash cut short. Then both lines are lost.
    """

    def __init__(self, path: Path) -> None:
        self._file = path.open("xb")

    def _write(self, line: bytes) -> None:
        self._file.write(line)
        self._file.flush()
        os.fsync(self._file.fileno())

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, traceback: TracebackType | None
    ) -> None:
        self.close()


class EventLog(AppendLog):
    def append(self, event: Event) -> None:
        self._write(encode_event(event))


class LiveLog(AppendLog):
    def append(self, line: LiveLine) -> None:
        self._write(encode_line(line))


def _write_atomic(path: Path, content: bytes) -> None:
    """The rename is atomic, so a crash never leaves half a file."""
    temp = path.with_name(f".{path.name}.tmp")
    with temp.open("wb") as file:
        file.write(content)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temp, path)
