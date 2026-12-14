"""A backend for the screens with no audio and no model. The time is set by the test."""

import threading
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from pathlib import Path

from smolscribe.asr.catalog import MODELS
from smolscribe.asr.download import Progress
from smolscribe.model import AsrModel, Bookmark, Channel, Check, Consent, Event, LiveLine, Note, Pause, SpeakerMark
from smolscribe.tui.backend import LiveStatus, Mode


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
    models: FakeModels = field(default_factory=FakeModels)
    checks: list[Check] = field(default_factory=lambda: list(OK_CHECKS))

    def doctor(self) -> list[Check]:
        return self.checks

    def live_status(self) -> LiveStatus:
        return self.live

    def start(self, mode: Mode, consent: Consent | None) -> tuple[FakeRecording, list[str]]:
        if self.start_error:
            raise RuntimeError(self.start_error)
        self.started.append((mode, consent))
        live = self.live
        self.recording = FakeRecording(self.root / "2026-12-14_093000", mode == "voice_note", live)
        return self.recording, self.start_warnings
