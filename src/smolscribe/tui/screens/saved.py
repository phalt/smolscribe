from pathlib import Path
from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Middle, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Static

from smolscribe.tui.theme import ACCENT, FOREGROUND, MUTED
from smolscribe.tui.widgets.bar import TopBar


class SavedScreen(Screen[None]):
    """After stop, until the wizard and processing screens arrive (P10)."""

    DEFAULT_CSS = """
    SavedScreen { background: $background; }
    SavedScreen #card { width: 70; height: auto; border: round $primary; padding: 1 3; background: $background; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [Binding("enter", "done", "New recording")]

    def __init__(self, path: Path) -> None:
        super().__init__()
        self.path = path

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe", Text("✓ saved", ACCENT))
        with Middle(), Center(), Vertical(id="card"):
            yield Static(Text("✓ Saved", f"bold {ACCENT}"))
            yield Static(Text(f"\n{_short(self.path)}", FOREGROUND))
            yield Static(Text(f"\nsmolscribe process {self.path.name}", MUTED))
        yield Footer()

    def action_done(self) -> None:
        self.dismiss(None)


def _short(path: Path) -> str:
    try:
        return f"~/{path.relative_to(Path.home())}"
    except ValueError:
        return str(path)
