from pathlib import Path
from typing import ClassVar

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Static

from smolscribe.model import Event
from smolscribe.tui.backend import Recording, Status
from smolscribe.tui.screens.dialogs import ConfirmStop, Help, TextPrompt
from smolscribe.tui.screens.start import live_hint
from smolscribe.tui.theme import clock, colors
from smolscribe.tui.widgets import smol
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.widgets.events import Timeline
from smolscribe.tui.widgets.meter import Meter
from smolscribe.tui.widgets.smol import Action, Smol, bar_face

TICK_S = 0.25
CHECK_EVERY_TICKS = 4
# Levels map -60..0 dBFS to 0..1, so this is -39 dBFS: speech is above it, a quiet room below it.
LISTEN_LEVEL = 0.35
LISTEN_HOLD_TICKS = 4


class RecordingScreen(Screen[Path]):
    """Returns the session folder after stop. Every key writes to `events.jsonl` before the screen changes."""

    DEFAULT_CSS = """
    RecordingScreen { background: $background; layout: vertical; }
    RecordingScreen #body { height: 1fr; }
    RecordingScreen #timeline { height: 1fr; padding: 1 2 0 2; }
    RecordingScreen #side { width: auto; height: 1fr; }
    RecordingScreen #gap { height: 1fr; }
    RecordingScreen #bar { height: 1; padding: 0 2; background: $surface; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("n", "note", "Note"),
        Binding("b", "bookmark", "Bookmark"),
        Binding("s", "speaker", "Speaker"),
        Binding("m", "mute", "Mute"),
        Binding("p", "pause", "Pause"),
        Binding("space", "stop", "Stop"),
        Binding("question_mark", "help", "Help", key_display="⇧?"),
    ]

    def __init__(self, recording: Recording, user_name: str) -> None:
        super().__init__()
        self.recording = recording
        self.user_name = user_name
        self.stopping = False
        self._ticks = 0
        self._heard = -LISTEN_HOLD_TICKS
        self._meters = {"mic": Meter("mic", colors.accent)}
        if not recording.voice_note:
            self._meters["system"] = Meter("call", colors.muted)

    def compose(self) -> ComposeResult:
        kind = "Voice note" if self.recording.voice_note else "Meeting"
        yield TopBar(f"smolscribe · {kind}", self._status())
        with Horizontal(id="body"):
            yield Timeline(self.user_name, id="timeline")
            if smol.look.recording:
                with Vertical(id="side"):
                    yield Static(id="gap")
                    yield Smol(self._mood())
        yield Static(id="bar")
        yield Footer()

    def on_mount(self) -> None:
        self.set_interval(TICK_S, self.tick)
        self.tick()

    @property
    def timeline(self) -> Timeline:
        return self.query_one(Timeline)

    def tick(self) -> None:
        if self.stopping:
            return
        recording = self.recording
        self._ticks += 1
        if self._ticks % CHECK_EVERY_TICKS == 1:
            try:
                for warning in recording.check():
                    self.notify(warning, severity="warning", timeout=12)
            except RuntimeError as error:
                self.notify(str(error), severity="error", timeout=30)
                self._stop()
                return
        for line in recording.live_lines():
            self.timeline.add_line(line)
        self.timeline.set_drafts(recording.live_drafts())
        for channel, level in recording.levels().items():
            if channel in self._meters:
                self._meters[channel].add(level)
            if level > LISTEN_LEVEL:
                self._heard = self._ticks
        for pet in self.query(Smol):
            pet.action = self._mood()
        self.query_one(TopBar).set_status(self._status())
        self.query_one("#bar", Static).update(self._bar(recording.live_status()))

    def _status(self) -> Text:
        elapsed = clock(self.recording.elapsed())
        if self.stopping:
            return Text(f"■ stopping {elapsed}", colors.muted)
        if self.recording.paused:
            return Text(f"‖ PAUSED {elapsed}", colors.muted)
        rec = Text.assemble(("● ", colors.rec), (f"REC {elapsed}", colors.foreground))
        return Text.assemble(rec, ("   MIC MUTED", colors.rec)) if self.recording.muted else rec

    def _mood(self) -> Action:
        if self.recording.paused:
            return "sleeping"
        return "listening" if self._ticks - self._heard < LISTEN_HOLD_TICKS else "idle"

    def _bar(self, live: Status) -> Text:
        parts: list[Text | tuple[str, str]] = [bar_face(self._mood(), self._ticks), ("   ", "")]
        for meter in self._meters.values():
            parts += [meter.render(), ("   ", "")]
        return Text.assemble(*parts, live_hint(live))

    def _record(self, event: Event) -> None:
        self.timeline.add_event(event)

    def action_note(self) -> None:
        self.app.push_screen(TextPrompt("Note", ""), self._save_note)

    def _save_note(self, text: str | None) -> None:
        if text:
            self._record(self.recording.note(text))

    def action_bookmark(self) -> None:
        self.app.push_screen(TextPrompt("Bookmark", "Label"), self._save_mark)

    def _save_mark(self, label: str | None) -> None:
        if label:
            self._record(self.recording.bookmark(label))

    def action_speaker(self) -> None:
        if self.recording.voice_note:
            self.notify("A voice note has no other speakers.", timeout=5)
            return
        names = self.recording.recent_speakers()
        self.app.push_screen(TextPrompt("Who is speaking right now?", "Name", names), self._save_speaker)

    def _save_speaker(self, name: str | None) -> None:
        if name:
            self._record(self.recording.speaker(name))

    def action_pause(self) -> None:
        self._record(self.recording.resume() if self.recording.paused else self.recording.pause())
        self.tick()

    def action_mute(self) -> None:
        self._record(self.recording.unmute() if self.recording.muted else self.recording.mute())
        self.tick()

    def action_help(self) -> None:
        self.app.push_screen(Help())

    def action_stop(self) -> None:
        if not self.stopping:
            self.app.push_screen(ConfirmStop(), self._confirmed)

    def _confirmed(self, stop: bool | None) -> None:
        if stop:
            self._stop()

    def _stop(self) -> None:
        self.stopping = True
        self.query_one(TopBar).set_status(self._status())
        self._stop_worker()

    @work(thread=True, exclusive=True, group="stop")
    def _stop_worker(self) -> None:
        error = None
        try:
            self.recording.stop()
        except RuntimeError as failed:
            error = str(failed)
        self.app.call_from_thread(self._stopped, error)

    def _stopped(self, error: str | None) -> None:
        if error:
            self.notify(error, severity="error", timeout=30)
        self.dismiss(self.recording.path)
