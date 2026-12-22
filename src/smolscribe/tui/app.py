from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import ClassVar

from textual.app import App
from textual.binding import Binding, BindingType

from smolscribe.config import FormatError
from smolscribe.model import Consent
from smolscribe.tui.backend import Backend, Mode, WrapUp
from smolscribe.tui.screens.ask import AskScreen
from smolscribe.tui.screens.consent import ConsentScreen
from smolscribe.tui.screens.dialogs import ConfirmStop
from smolscribe.tui.screens.doctor import DoctorScreen
from smolscribe.tui.screens.models import ModelsScreen
from smolscribe.tui.screens.processing import ProcessingScreen
from smolscribe.tui.screens.ready import ReadyScreen
from smolscribe.tui.screens.recording import RecordingScreen
from smolscribe.tui.screens.review import ReviewScreen
from smolscribe.tui.screens.saved import SavedScreen
from smolscribe.tui.screens.sessions import Action, SessionsScreen, size
from smolscribe.tui.screens.settings import SettingsScreen
from smolscribe.tui.screens.start import StartScreen
from smolscribe.tui.screens.wizard import WizardScreen
from smolscribe.tui.theme import use_theme
from smolscribe.tui.widgets.smol import use_mascot
from smolscribe.wrapup import Choices, Summarised, Written


class SmolscribeApp(App[None]):
    TITLE = "smolscribe"
    ENABLE_COMMAND_PALETTE = False
    CSS = """
    .thin-scroll {
        scrollbar-size-vertical: 1;
        scrollbar-color: $primary 40%;
        scrollbar-color-hover: $primary 60%;
        scrollbar-background: $background;
        scrollbar-background-hover: $background;
    }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("ctrl+q", "quit", "Quit", priority=True),
        Binding("ctrl+c", "quit", "Quit", show=False, priority=True),
    ]

    def __init__(self, backend: Backend) -> None:
        super().__init__()
        self.backend = backend
        themes, self.theme_errors = backend.editor.themes()
        self.theme_found = backend.theme in themes
        use_theme(self, backend.theme, themes)
        use_mascot(backend.mascot)

    def on_mount(self) -> None:
        expired = self.backend.expire_audio()
        scrubbed = self.backend.expire_transcripts()
        self.show_start()
        if not self.theme_found:
            name = self.backend.theme
            message = str(self.theme_errors.get(name, f"Theme {name} not found"))
            self.call_after_refresh(self.notify, message, severity="error", timeout=30, markup=False)
        if expired.sessions:
            message = f"Audio deleted: {expired.sessions} sessions, {size(expired.freed)}"
            self.call_after_refresh(self.notify, message, timeout=8)
        if scrubbed.sessions:
            message = f"Transcripts deleted: {scrubbed.sessions} sessions, {size(scrubbed.freed)}"
            self.call_after_refresh(self.notify, message, timeout=8)

    def show_start(self) -> None:
        self.push_screen(
            StartScreen(self.backend.live_status(), self.backend.sessions(), self.today(), self.backend.user_name),
            self._picked,
        )

    def today(self) -> date:
        return date.today()

    def _picked(self, mode: Mode | None) -> None:
        if mode == "meeting" and self.backend.require_consent:
            self.push_screen(ConsentScreen(), self._consented)
        else:
            self._record(mode or "meeting", None)

    def _consented(self, consent: Consent | None) -> None:
        if consent is None:
            self.show_start()
        else:
            self.push_screen(ReadyScreen(), lambda go: self._record("meeting", consent) if go else self.show_start())

    def _record(self, mode: Mode, consent: Consent | None) -> None:
        try:
            recording, warnings = self.backend.start(mode, consent)
        except RuntimeError as error:
            self.notify(str(error), severity="error", timeout=30)
            self.show_start()
            return
        self.push_screen(RecordingScreen(recording, self.backend.user_name), self._saved)
        for warning in warnings:
            self.notify(warning, severity="warning", timeout=12)

    def _saved(self, path: Path | None) -> None:
        if path is None:
            self.show_start()
        else:
            self.wrap_up(self.backend.wrap_up(path))

    def wrap_up(self, wrap: WrapUp) -> None:
        self.push_screen(WizardScreen(wrap), lambda choices: self._chosen(wrap, choices))

    def _chosen(self, wrap: WrapUp, choices: Choices | None) -> None:
        if choices is None:
            self.show_start()
        else:
            self._transcribe(wrap, choices, lambda: self.wrap_up(wrap))

    def _transcribe(self, wrap: WrapUp, choices: Choices, on_cancel: Callable[[], None]) -> None:
        if not wrap.model_ready():
            models = ModelsScreen(self.backend.models)
            self.push_screen(models, lambda ready: self._model_set(wrap, choices, ready, on_cancel))
            return
        screen = ProcessingScreen(wrap, choices, "transcribe")
        self.push_screen(screen, lambda done: self._review(wrap, choices) if done else on_cancel())

    def _model_set(self, wrap: WrapUp, choices: Choices, ready: bool | None, on_cancel: Callable[[], None]) -> None:
        """The models screen can change `asr.model`, so the wrap-up starts again with the new config."""
        if ready:
            self._transcribe(self.backend.wrap_up(wrap.path), choices, on_cancel)
        else:
            on_cancel()

    def _review(self, wrap: WrapUp, choices: Choices) -> None:
        screen = ReviewScreen(wrap.review(), choices.title or wrap.path.name, self.backend.editor)
        self.push_screen(screen, lambda done: self._reviewed(wrap, choices, done))

    def _reviewed(self, wrap: WrapUp, choices: Choices, done: str | None) -> None:
        wrap = self.backend.wrap_up(wrap.path)
        if done == "write":
            screen = ProcessingScreen(wrap, choices, "summary")
            self.push_screen(screen, lambda summarised: self._summarised(wrap, choices, summarised))
        elif done == "rerun":
            self._transcribe(wrap, choices, lambda: self._review(wrap, choices))
        else:
            self.show_start()

    def _summarised(self, wrap: WrapUp, choices: Choices, summarised: object) -> None:
        """`summarised.title` is the suggested title after the user confirmed or changed it (D59)."""
        if not isinstance(summarised, Summarised):
            self._review(wrap, choices)
            return
        if summarised.title is not None:
            choices = replace(choices, title=summarised.title)
        screen = ProcessingScreen(wrap, choices, "write", summarised)
        self.push_screen(screen, lambda written: self._written(wrap, choices, written))

    def _written(self, wrap: WrapUp, choices: Choices, written: object) -> None:
        if isinstance(written, Written):
            self.push_screen(SavedScreen(written), lambda _: self.show_start())
        else:
            self._review(wrap, choices)

    def action_doctor(self) -> None:
        self.push_screen(DoctorScreen(self.backend.doctor, self.backend.models), self._refresh_start)

    def action_sessions(self) -> None:
        self.push_screen(
            SessionsScreen(
                self.backend.sessions, self.backend.delete_audio, self.backend.delete_transcript, today=self.today()
            ),
            self._opened,
        )

    def _opened(self, picked: tuple[Action, Path] | None) -> None:
        """The flow pushes a new start screen at its end, so the old one goes now."""
        if picked is None:
            return
        action, path = picked
        if isinstance(self.screen, StartScreen):
            self.pop_screen()
        wrap = self.backend.wrap_up(path)
        if action == "process":
            self.wrap_up(wrap)
        else:
            self._reopen(wrap)

    def _reopen(self, wrap: WrapUp) -> None:
        """`w` opens the wizard because `meta.toml` stores no folder or running note."""
        defaults = wrap.defaults()
        screen = ReviewScreen(wrap.review(), defaults.title or wrap.path.name, self.backend.editor)
        self.push_screen(screen, lambda done: self._reopened(wrap, done))

    def _reopened(self, wrap: WrapUp, done: str | None) -> None:
        wrap = self.backend.wrap_up(wrap.path)
        if done == "write":
            self.push_screen(WizardScreen(wrap), lambda choices: self._rewrite(wrap, choices))
        elif done == "rerun":
            self._transcribe(wrap, wrap.defaults(), lambda: self._reopen(wrap))
        else:
            self.show_start()

    def _rewrite(self, wrap: WrapUp, choices: Choices | None) -> None:
        if choices is None:
            self._reopen(wrap)
            return
        wrap.save(choices)
        screen = ProcessingScreen(wrap, choices, "write")
        self.push_screen(screen, lambda written: self._written(wrap, choices, written))

    def action_ask(self) -> None:
        self.push_screen(AskScreen(self.backend.ask(), self.today()))

    def action_models(self) -> None:
        self.push_screen(ModelsScreen(self.backend.models), self._refresh_start)

    def action_settings(self) -> None:
        try:
            settings = self.backend.editor.load()
        except FormatError as error:
            self.notify(str(error), severity="error", timeout=30)
            return
        self.push_screen(SettingsScreen(self.backend.editor, self.backend.models, settings), self._rebuild_start)

    def _rebuild_start(self, _: object) -> None:
        if isinstance(self.screen, StartScreen):
            self.pop_screen()
        self.show_start()

    def _refresh_start(self, _: object) -> None:
        if isinstance(self.screen, StartScreen):
            self.screen.set_live(self.backend.live_status())

    async def action_quit(self) -> None:
        """During a recording, quit asks the stop question, so the app never quits without `ended_at` (D25)."""
        recording = next((s for s in self.screen_stack if isinstance(s, RecordingScreen)), None)
        if recording is None:
            self.exit()
            return
        if isinstance(self.screen, ConfirmStop) or recording.stopping:
            return
        while self.screen is not recording:
            self.pop_screen()
        recording.action_stop()
