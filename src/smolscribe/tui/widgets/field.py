from rich.text import Text
from textual.widget import Widget

from smolscribe.tui.theme import ACCENT, DIM, FOREGROUND, MUTED

LABEL_WIDTH = 20


class Field(Widget, can_focus=True):
    """One settings value on one line. Enter changes it. `kind` says how."""

    DEFAULT_CSS = """
    Field { height: 1; padding: 0 1; }
    Field:focus { background: $panel; }
    """

    def __init__(self, key: str, label: str, kind: str = "text") -> None:
        super().__init__()
        self.key = key
        self.label = label
        self.kind = kind
        self.value = ""
        self.empty = False

    def show(self, value: str, *, empty: bool = False) -> None:
        self.value, self.empty = value, empty
        self.refresh()

    def render(self) -> Text:
        style = f"bold {ACCENT}" if self.has_focus else MUTED
        value = (self.value, DIM if self.empty else FOREGROUND)
        return Text.assemble((self.label.ljust(LABEL_WIDTH), style), value)
