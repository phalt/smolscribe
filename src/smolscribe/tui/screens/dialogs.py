from typing import ClassVar

from rich.table import Table
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.suggester import SuggestFromList
from textual.widgets import Input, Static

from smolscribe.tui.theme import ACCENT, FOREGROUND, MUTED


def keys(*pairs: tuple[str, str]) -> Text:
    parts: list[tuple[str, str]] = []
    for key, action in pairs:
        parts += [(f"{key}: ", f"bold {ACCENT}"), (f"{action}   ", MUTED)]
    return Text.assemble(*parts)


class TextPrompt(ModalScreen[str | None]):
    """One line of text at the bottom of the screen. While it is open, every key goes to the input (D25)."""

    DEFAULT_CSS = """
    TextPrompt { align: center bottom; background: $background 40%; }
    TextPrompt > Vertical { height: auto; width: 1fr; background: $panel; padding: 1 2; border-top: tall $primary; }
    TextPrompt .label { color: $primary; text-style: bold; }
    TextPrompt .hint { color: $text-muted; }
    TextPrompt Input, TextPrompt Input:focus { border: none; padding: 0; height: 1; background: $panel; margin: 1 0; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "cancel", "Cancel"),
        Binding("tab", "complete", "Complete", show=False, priority=True),
    ]

    def __init__(self, label: str, placeholder: str, suggestions: list[str] | None = None) -> None:
        super().__init__()
        self.label = label
        self.placeholder = placeholder
        self.suggestions = suggestions or []

    def compose(self) -> ComposeResult:
        suggester = SuggestFromList(self.suggestions, case_sensitive=False) if self.suggestions else None
        hints = [("Tab", "complete")] if self.suggestions else []
        with Vertical():
            yield Static(self.label, classes="label")
            yield Input(placeholder=self.placeholder, suggester=suggester)
            yield Static(keys(*hints, ("Enter", "save"), ("Esc", "cancel")), classes="hint")

    def action_complete(self) -> None:
        """Input takes a suggestion on the right arrow. Tab does the same here."""
        field = self.query_one(Input)
        if field.cursor_at_end:
            field.action_cursor_right()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value.strip() or None)

    def action_cancel(self) -> None:
        self.dismiss(None)


class ConfirmStop(ModalScreen[bool]):
    """`space` is easy to hit, so stop always asks first (D25)."""

    DEFAULT_CSS = """
    ConfirmStop { align: center middle; background: $background 60%; }
    ConfirmStop > Vertical { width: 44; height: auto; background: $panel; border: round $primary; padding: 1 3; }
    ConfirmStop .title { text-style: bold; color: $foreground; }
    ConfirmStop .body { color: $text-muted; padding: 1 0; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("y,enter", "answer(True)", "Stop", priority=True),
        Binding("n,escape", "answer(False)", "Keep recording", priority=True),
    ]

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static("Stop recording?", classes="title")
            yield Static("Save the audio and notes.", classes="body")
            yield Static(keys(("y", "stop"), ("n", "keep recording")))

    def action_answer(self, stop: bool) -> None:
        self.dismiss(stop)


KEYS = [
    ("n", "Add a note at the session time"),
    ("b", "Add a bookmark with a short label"),
    ("s", "Update who is speaking right now"),
    ("p", "Pause or resume"),
    ("space", "Stop the recording (asks first)"),
    ("ctrl+q", "Stop the recording (asks first)"),
    ("?", "Show this help"),
]


class Help(ModalScreen[None]):
    DEFAULT_CSS = """
    Help { align: center middle; background: $background 60%; }
    Help > Vertical { width: 70; height: auto; background: $panel; border: round $primary; padding: 1 3; }
    Help .title { text-style: bold; padding-bottom: 1; }
    Help .hint { color: $text-muted; padding-top: 1; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape,question_mark,q", "app.pop_screen", "Close")]

    def compose(self) -> ComposeResult:
        table = Table.grid(padding=(0, 3))
        for key, text in KEYS:
            table.add_row(Text(key, style=f"bold {ACCENT}"), Text(text, style=FOREGROUND))
        with Vertical():
            yield Static("Recording keys", classes="title")
            yield Static(table)
            yield Static(
                Text("Live text is a preview. The note uses a full transcript after you stop.", MUTED), classes="hint"
            )
            yield Static(keys(("Esc", "close")), classes="hint")
