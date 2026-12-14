from rich.text import Text
from textual.widget import Widget

from smolscribe.tui.theme import colors

LABEL_WIDTH = 20


class Field(Widget, can_focus=True):
    DEFAULT_CSS = """
    Field { height: 1; padding: 0 1; text-wrap: nowrap; }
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
        style = f"bold {colors.accent}" if self.has_focus else colors.muted
        text = fit(self.value, self.content_size.width - LABEL_WIDTH)
        value = (text, colors.dim if self.empty else colors.foreground)
        return Text.assemble((self.label.ljust(LABEL_WIDTH), style), value)


def fit(value: str, width: int) -> str:
    """Cuts the start of a long value, so a path keeps its last folders. A wrapped value would be on a hidden line."""
    if width <= 0 or len(value) <= width:
        return value
    return "…" + value[len(value) - width + 1 :]
