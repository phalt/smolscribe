from typing import ClassVar

from rich.table import Table
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.suggester import Suggester, SuggestFromList
from textual.widgets import Input, Static

from smolscribe.tui.theme import colors


def keys(*pairs: tuple[str, str]) -> Text:
    parts: list[tuple[str, str]] = []
    for key, action in pairs:
        parts += [(f"{key}: ", f"bold {colors.accent}"), (f"{action}   ", colors.muted)]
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

    def __init__(
        self,
        label: str,
        placeholder: str,
        suggestions: list[str] | None = None,
        *,
        value: str = "",
        suggester: Suggester | None = None,
    ) -> None:
        super().__init__()
        self.label = label
        self.placeholder = placeholder
        self.suggestions = suggestions or []
        self.value = value
        self.suggester = suggester

    def compose(self) -> ComposeResult:
        suggester = self.suggester
        if suggester is None and self.suggestions:
            suggester = SuggestFromList(self.suggestions, case_sensitive=False)
        hints = [("Tab", "complete")] if suggester else []
        with Vertical():
            yield Static(self.label, classes="label")
            yield Input(self.value, placeholder=self.placeholder, suggester=suggester)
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


class Confirm(ModalScreen[bool]):
    DEFAULT_CSS = """
    Confirm { align: center middle; background: $background 60%; }
    Confirm > Vertical {
        width: auto; min-width: 44; max-width: 72; height: auto;
        background: $panel; border: round $primary; padding: 1 3;
    }
    Confirm .title { text-style: bold; color: $foreground; }
    Confirm .body { color: $text-muted; padding: 1 0; }
    Confirm .title.alone { padding: 0 0 1 0; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("y,enter", "answer(True)", "Yes", priority=True),
        Binding("n,escape", "answer(False)", "No", priority=True),
    ]

    def __init__(self, title: str, body: str, yes: str, no: str) -> None:
        super().__init__()
        self.title_text = title
        self.body = body
        self.yes = yes
        self.no = no

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(self.title_text, classes="title" if self.body else "title alone")
            if self.body:
                yield Static(self.body, classes="body")
            yield Static(keys(("y", self.yes), ("n", self.no)))

    def action_answer(self, yes: bool) -> None:
        self.dismiss(yes)


class ConfirmStop(Confirm):
    def __init__(self) -> None:
        super().__init__("Stop recording?", "Save the audio and notes.", "stop", "keep recording")


RECORDING_KEYS = [
    ("n", "Add a note at the session time"),
    ("b", "Add a bookmark with a short label"),
    ("s", "Update who is speaking right now"),
    ("m", "Mute or unmute the mic (call audio continues)"),
    ("p", "Pause or resume"),
    ("space", "Stop the recording (asks first)"),
    ("ctrl+q", "Stop the recording (asks first)"),
    ("⇧?", "Show this help"),
]
RECORDING_HINT = "Live text is a preview. The note uses a full transcript after you stop."


class Help(ModalScreen[None]):
    DEFAULT_CSS = """
    Help { align: center middle; background: $background 60%; }
    Help > Vertical { width: 70; height: auto; background: $panel; border: round $primary; padding: 1 3; }
    Help .title { text-style: bold; padding-bottom: 1; }
    Help .hint { color: $text-muted; padding-top: 1; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape,question_mark,q", "app.pop_screen", "Close")]

    def __init__(
        self, title: str = "Recording keys", rows: list[tuple[str, str]] = RECORDING_KEYS, hint: str = RECORDING_HINT
    ) -> None:
        super().__init__()
        self.title_text = title
        self.rows = rows
        self.hint = hint

    def compose(self) -> ComposeResult:
        table = Table.grid(padding=(0, 3))
        for key, text in self.rows:
            table.add_row(Text(key, style=f"bold {colors.accent}"), Text(text, style=colors.foreground))
        with Vertical():
            yield Static(self.title_text, classes="title")
            yield Static(table)
            if self.hint:
                yield Static(Text(self.hint, colors.muted), classes="hint")
            yield Static(keys(("Esc", "close")), classes="hint")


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

    def __init__(self, heading: str, item: str, item_size: str) -> None:
        super().__init__()
        self.heading = heading
        self.item = item
        self.item_size = item_size

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(self.heading, classes="title")
            yield Static(
                Text.assemble((self.item, colors.foreground), ("   ", ""), (self.item_size, colors.muted)),
                classes="body",
            )
            yield Static(keys(("y", "delete"), ("n", "cancel")))

    def action_answer(self, yes: bool) -> None:
        self.dismiss(yes)
