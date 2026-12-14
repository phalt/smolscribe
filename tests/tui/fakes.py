"""A backend for the screens with no audio and no model. The time is set by the test."""

from dataclasses import dataclass, field
from pathlib import Path

from smolscribe.model import Bookmark, Channel, Consent, Event, LiveLine, Note, Pause, SpeakerMark
from smolscribe.tui.backend import LiveStatus, Mode


@dataclass
class FakeRecording:
    path: Path
    voice_note: bool
    live: LiveStatus = field(default_factory=lambda: LiveStatus("on"))
    paused: bool = False
    now: float = 0.0
    events: list[Event] = field(default_factory=list)
    pending_lines: list[LiveLine] = field(default_factory=list)
    drafts: dict[Channel, str] = field(default_factory=dict)
    level: dict[Channel, float] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    error: str | None = None
    stopped: bool = False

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
class FakeBackend:
    root: Path
    user_name: str = "Paul"
    require_consent: bool = True
    live: LiveStatus = field(default_factory=lambda: LiveStatus("on", "parakeet-tdt-0.6b-v3 is on this Mac."))
    start_error: str | None = None
    start_warnings: list[str] = field(default_factory=list)
    started: list[tuple[Mode, Consent | None]] = field(default_factory=list)
    recording: FakeRecording | None = None

    def live_status(self) -> LiveStatus:
        return self.live

    def start(self, mode: Mode, consent: Consent | None) -> tuple[FakeRecording, list[str]]:
        if self.start_error:
            raise RuntimeError(self.start_error)
        self.started.append((mode, consent))
        live = self.live if self.live.state != "on" else LiveStatus("on")
        self.recording = FakeRecording(self.root / "2026-12-14_093000", mode == "voice_note", live)
        return self.recording, self.start_warnings
