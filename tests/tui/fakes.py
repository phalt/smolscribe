"""A backend for the screens with no audio and no model. The time is set by the test."""

import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from pathlib import Path

from smolscribe.asr.catalog import MODELS
from smolscribe.asr.download import Progress
from smolscribe.model import AsrModel, Bookmark, Channel, Check, Consent, Event, LiveLine, Note, Pause, SpeakerMark
from smolscribe.review import Review
from smolscribe.sessions import Expired, SessionRow
from smolscribe.store.session import Session
from smolscribe.tui.backend import LiveStatus, Mode
from smolscribe.wrapup import Choices, ProfileChoice, Step, Written

PROFILES = [
    ProfileChoice("meeting", "Meeting", "Meetings/Inbox", append=False, summary=True),
    ProfileChoice("one_on_one", "1:1", "People", append=True, summary=False),
    ProfileChoice("voice_note", "Voice note", "Voice notes", append=False, summary=False),
]


@dataclass
class FakeRecording:
    path: Path
    voice_note: bool
    live: LiveStatus = field(default_factory=lambda: LiveStatus("on", "parakeet-tdt-0.6b-v3"))
    paused: bool = False
    now: float = 0.0
    events: list[Event] = field(default_factory=list)
    pending_lines: list[LiveLine] = field(default_factory=list)
    drafts: dict[Channel, str] = field(default_factory=dict)
    level: dict[Channel, float] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    error: str | None = None
    stopped: bool = False
    past_speakers: list[str] = field(default_factory=list)

    def elapsed(self) -> float:
        return self.now

    def levels(self) -> dict[Channel, float]:
        channels: tuple[Channel, ...] = ("mic",) if self.voice_note else ("mic", "system")
        return {c: 0.0 if self.paused else self.level.get(c, 0.0) for c in channels}

    def _add[E: Event](self, event: E) -> E:
        self.events.append(event)
        return event

    def note(self, text: str) -> Note:
        return self._add(Note(self.now, text))

    def bookmark(self, label: str) -> Bookmark:
        return self._add(Bookmark(self.now, label))

    def speaker(self, name: str) -> SpeakerMark:
        return self._add(SpeakerMark(self.now, name, "system"))

    def recent_speakers(self) -> list[str]:
        marked = [e.speaker for e in reversed(self.events) if isinstance(e, SpeakerMark)]
        return list(dict.fromkeys([*marked, *self.past_speakers]))

    def pause(self) -> Pause:
        self.paused = True
        return self._add(Pause(self.now, "start"))

    def resume(self) -> Pause:
        self.paused = False
        return self._add(Pause(self.now, "end"))

    def check(self) -> list[str]:
        if self.error:
            raise RuntimeError(self.error)
        warnings, self.warnings = self.warnings, []
        return warnings

    def live_status(self) -> LiveStatus:
        return self.live

    def live_lines(self) -> list[LiveLine]:
        lines, self.pending_lines = self.pending_lines, []
        return lines

    def live_drafts(self) -> dict[Channel, str]:
        return self.drafts

    def stop(self) -> None:
        self.stopped = True


@dataclass
class FakeWrapUp:
    path: Path
    voice_note: bool = False
    duration: float = 252.0
    profiles: list[ProfileChoice] = field(default_factory=lambda: list(PROFILES))
    ask_keep_audio: bool = True
    retention_days: int = 7
    summary_ready: bool = True
    vault_folders: list[str] = field(default_factory=list)
    vault_notes: dict[str, list[str]] = field(default_factory=dict)
    model: bool = True
    saved: list[Choices] = field(default_factory=list)
    processed: list[Choices] = field(default_factory=list)
    script: list[tuple[Step, float]] | None = None
    gate: threading.Event | None = None
    result: Written | None = None
    review_path: Path | None = None
    transcribed: int = 0
    written: list[Choices] = field(default_factory=list)

    @property
    def channels(self) -> list[Channel]:
        return ["mic"] if self.voice_note else ["mic", "system"]

    def defaults(self) -> Choices:
        name = "voice_note" if self.voice_note else "meeting"
        profile = next(p for p in self.profiles if p.name == name)
        return Choices(name, "", profile.folder, None, keep_audio=False, summary=profile.summary and self.summary_ready)

    def folders(self) -> list[str]:
        return self.vault_folders

    def notes(self, folder: str) -> list[str]:
        return self.vault_notes.get(folder, [])

    def model_ready(self) -> bool:
        return self.model

    def save(self, choices: Choices) -> None:
        self.saved.append(choices)

    def transcribe(self, choices: Choices, progress: Callable[[Step, float], None]) -> None:
        self.processed.append(choices)
        script = self.script if self.script is not None else [(step, 1.0) for step in self.channels]
        for step, fraction in script:
            progress(step, fraction)
        while self.gate is not None and not self.gate.wait(0.05):
            progress(*script[-1])  # Each report can raise Cancelled.
        self.transcribed += 1

    def review(self) -> Review:
        assert self.review_path is not None, "set review_path with scenes.transcript"
        return Review(Session(self.review_path), "Paul")

    def write(self, choices: Choices, progress: Callable[[Step, float], None]) -> Written:
        self.written.append(choices)
        if choices.summary:
            progress("summary", 1.0)
        progress("write", 1.0)
        return self.result or Written(Path("~/Vault").expanduser() / choices.folder / f"2026-12-14 {choices.title}.md")


@dataclass
class FakeDownload:
    """Gives `steps` of bytes, then waits for `cancel` when `hold` is set. `error` fails it after the steps."""

    total: int
    steps: list[int] = field(default_factory=list)
    hold: bool = False
    error: str | None = None
    cancelled: threading.Event = field(default_factory=threading.Event)
    shown: threading.Event = field(default_factory=threading.Event)

    def progress(self) -> Iterator[Progress]:
        yield Progress(0, self.total)
        for done in self.steps:
            yield Progress(done, self.total)
        self.shown.set()
        if self.hold:
            self.cancelled.wait(5)
        if self.error and not self.cancelled.is_set():
            raise RuntimeError(self.error)

    def cancel(self) -> None:
        self.cancelled.set()


@dataclass
class FakeModels:
    current: str = MODELS[0].repo
    installed: set[str] = field(default_factory=lambda: {MODELS[0].repo})
    next_download: FakeDownload | None = None
    downloads: list[str] = field(default_factory=list)

    def ready(self) -> bool:
        return self.current in self.installed

    def options(self) -> list[AsrModel]:
        return [replace(m, installed=m.repo in self.installed) for m in MODELS]

    def use(self, repo: str) -> None:
        self.current = repo

    def download(self, repo: str) -> FakeDownload:
        self.downloads.append(repo)
        size = next(m.size for m in MODELS if m.repo == repo)
        download = self.next_download or FakeDownload(size, [size])
        if not (download.hold or download.error):
            self.installed.add(repo)
        return download


OK_CHECKS = [
    Check("Platform", "ok", "darwin-arm64"),
    Check("macOS", "ok", "27.2.1"),
    Check("Microphone", "ok", "MacBook Pro Microphone"),
    Check(
        "System audio", "info", "Not checked", "System Settings > Privacy & Security > Screen & System Audio Recording"
    ),
    Check("Disk", "ok", "212 GB free"),
    Check("ASR model", "ok", "parakeet-tdt-0.6b-v3"),
    Check("Ollama", "info", "Off"),
]


@dataclass
class FakeBackend:
    root: Path
    user_name: str = "Paul"
    require_consent: bool = True
    live: LiveStatus = field(default_factory=lambda: LiveStatus("on", "parakeet-tdt-0.6b-v3"))
    start_error: str | None = None
    start_warnings: list[str] = field(default_factory=list)
    started: list[tuple[Mode, Consent | None]] = field(default_factory=list)
    recording: FakeRecording | None = None
    wrap: FakeWrapUp | None = None
    models: FakeModels = field(default_factory=FakeModels)
    checks: list[Check] = field(default_factory=lambda: list(OK_CHECKS))
    rows: list[SessionRow] = field(default_factory=list)
    expired: Expired = Expired(0, 0)
    deleted: list[Path] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.rows = list(self.rows)

    def doctor(self) -> list[Check]:
        return self.checks

    def sessions(self) -> list[SessionRow]:
        return list(self.rows)

    def delete_audio(self, path: Path) -> int:
        self.deleted.append(path)
        index = next(i for i, r in enumerate(self.rows) if r.path == path)
        row = self.rows[index]
        self.rows[index] = replace(row, audio_size=0, audio_deleted=True)
        return row.audio_size

    def expire_audio(self) -> Expired:
        return self.expired

    def live_status(self) -> LiveStatus:
        return self.live

    def start(self, mode: Mode, consent: Consent | None) -> tuple[FakeRecording, list[str]]:
        if self.start_error:
            raise RuntimeError(self.start_error)
        self.started.append((mode, consent))
        live = self.live
        self.recording = FakeRecording(self.root / "2026-12-14_093000", mode == "voice_note", live)
        return self.recording, self.start_warnings

    def wrap_up(self, path: Path) -> FakeWrapUp:
        if self.wrap is None:
            self.wrap = FakeWrapUp(path, voice_note=self.recording is not None and self.recording.voice_note)
        return self.wrap
