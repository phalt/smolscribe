from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import ClassVar, Literal

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Vertical
from textual.screen import ModalScreen, Screen
from textual.widgets import Footer, OptionList, Static
from textual.widgets.option_list import Option

from smolscribe.sessions import SessionRow
from smolscribe.tui.screens.dialogs import keys
from smolscribe.tui.theme import clock, colors
from smolscribe.tui.widgets.bar import TopBar

Action = Literal["process", "review"]
STARTED, TITLE, LENGTH, STATE, AUDIO = 18, 24, 10, 15, 9

STATES = {
    "unfinished": ("Unfinished", "rec"),
    "unprocessed": ("Not processed", "warning"),
    "transcribed": ("Transcribed", "muted"),
    "empty": ("No audio", "dim"),
    "broken": ("Unreadable", "rec"),
}


class SessionsScreen(Screen[tuple[Action, Path] | None]):
    DEFAULT_CSS = """
    SessionsScreen { background: $background; }
    SessionsScreen Center { height: 1fr; }
    SessionsScreen #card { width: 94; height: 1fr; border: round $primary; padding: 1 1; margin: 1 0;
        background: $background; }
    SessionsScreen #head { padding: 0 1; }
    SessionsScreen OptionList, SessionsScreen OptionList:focus {
        height: 1fr; border: none; background: $background; padding: 0; scrollbar-size-vertical: 1;
    }
    SessionsScreen OptionList > .option-list--option { padding: 0 1; background: $background; }
    SessionsScreen OptionList > .option-list--option-highlighted,
    SessionsScreen OptionList:focus > .option-list--option-highlighted { background: $primary 15%; text-style: none; }
    SessionsScreen #none { color: $text-muted; padding: 1 1; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("enter", "open('process')", "Process", priority=True),
        Binding("enter", "open('review')", "Review", priority=True),
        Binding("x", "delete", "Delete audio"),
        Binding("escape", "back", "Back"),
    ]

    def __init__(
        self, rows: Callable[[], list[SessionRow]], delete_audio: Callable[[Path], int], today: date | None = None
    ) -> None:
        super().__init__()
        self._rows = rows
        self._delete_audio = delete_audio
        self.today = today or date.today()
        self.rows: list[SessionRow] = []

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Sessions")
        with Center(), Vertical(id="card"):
            yield Static(_head(), id="head")
            yield OptionList()
            yield Static("No sessions", id="none")
        yield Footer()

    def on_mount(self) -> None:
        self._load()

    def _load(self) -> None:
        options = self.query_one(OptionList)
        highlighted = options.highlighted
        self.rows = self._rows()
        options.clear_options()
        options.add_options([Option(_row(r, self.today), str(r.path)) for r in self.rows])
        if self.rows:
            options.highlighted = min(highlighted or 0, len(self.rows) - 1)
        self.query_one("#none").display = not self.rows
        self.query_one("#head").display = options.display = bool(self.rows)
        total = sum(r.audio_size for r in self.rows)
        self.query_one(TopBar).set_status(Text.assemble(("Audio ", colors.dim), (size(total), colors.muted)))
        self.refresh_bindings()

    @property
    def current(self) -> SessionRow | None:
        highlighted = self.query_one(OptionList).highlighted
        return None if highlighted is None or not self.rows else self.rows[highlighted]

    def on_option_list_option_highlighted(self, _: OptionList.OptionHighlighted) -> None:
        self.refresh_bindings()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        row = self.current
        if action == "open":
            if row is None:
                return False
            return row.can_process if parameters == ("process",) else row.state == "transcribed"
        if action == "delete":
            return row is not None and row.can_delete_audio
        return True

    def action_open(self, action: Action) -> None:
        if (row := self.current) is not None:
            self.dismiss((action, row.path))

    def action_delete(self) -> None:
        row = self.current
        if row is None or not row.can_delete_audio:
            return
        self.app.push_screen(ConfirmDelete(row), lambda yes: self._deleted(row) if yes else None)

    def _deleted(self, row: SessionRow) -> None:
        freed = self._delete_audio(row.path)
        self._load()
        self.notify(f"Audio deleted: {size(freed)}", timeout=6)

    def action_back(self) -> None:
        self.dismiss(None)


class ConfirmDelete(ModalScreen[bool]):
    DEFAULT_CSS = """
    ConfirmDelete { align: center middle; background: $background 60%; }
    ConfirmDelete > Vertical { width: 50; height: auto; background: $panel; border: round $error; padding: 1 3; }
    ConfirmDelete .title { text-style: bold; color: $foreground; }
    ConfirmDelete .body { padding: 1 0; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("y", "answer(True)", "Delete", priority=True),
        Binding("n,escape", "answer(False)", "Cancel", priority=True),
    ]

    def __init__(self, row: SessionRow) -> None:
        super().__init__()
        self.row = row

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static("Delete audio?", classes="title")
            yield Static(
                Text.assemble(
                    (title(self.row), colors.foreground), ("   ", ""), (size(self.row.audio_size), colors.muted)
                ),
                classes="body",
            )
            yield Static(keys(("y", "delete"), ("n", "cancel")))

    def action_answer(self, yes: bool) -> None:
        self.dismiss(yes)


def _head() -> Text:
    return Text.assemble(
        ("  " + "Started".ljust(STARTED), colors.dim),
        ("Title".ljust(TITLE), colors.dim),
        ("Length".ljust(LENGTH), colors.dim),
        ("State".ljust(STATE), colors.dim),
        ("Audio".rjust(AUDIO), colors.dim),
        ("   Delete", colors.dim),
    )


def _row(row: SessionRow, today: date) -> Text:
    label, tone = STATES[row.state]
    started = row.created.strftime("%a %d %b %H:%M") if row.created else row.path.name
    named = row.title is not None
    return Text.assemble(
        "  ",
        (started.ljust(STARTED), colors.foreground),
        (_fit(title(row), TITLE), colors.foreground if named else colors.dim),
        ((clock(row.duration) if row.duration else "").ljust(LENGTH), colors.muted),
        (label.ljust(STATE), getattr(colors, tone)),
        _audio(row),
        ("   " + _delete(row, today), colors.muted),
    )


def _audio(row: SessionRow) -> tuple[str, str]:
    if row.audio_deleted and not row.audio_size:
        return "Deleted".rjust(AUDIO), colors.dim
    return (size(row.audio_size) if row.audio_size else "").rjust(AUDIO), colors.muted


def _delete(row: SessionRow, today: date) -> str:
    if not row.audio_size:
        return ""
    if row.keep_audio:
        return "Keep"
    if row.delete_after is None:
        return ""
    return "Today" if row.delete_after <= today else row.delete_after.strftime("%d %b")


def _fit(text: str, width: int) -> str:
    return (text if len(text) < width else text[: width - 2] + "…").ljust(width)


def title(row: SessionRow) -> str:
    if row.title:
        return row.title
    return "Voice note" if row.voice_note else "Meeting"


def size(count: int) -> str:
    if count >= 1e9:
        return f"{count / 1e9:.1f} GB"
    return f"{count / 1e6:.0f} MB"
