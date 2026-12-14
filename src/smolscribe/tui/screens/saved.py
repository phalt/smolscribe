from pathlib import Path
from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Middle, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Static

from smolscribe.tui.theme import ACCENT, DIM, FOREGROUND, MUTED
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
            yield Static(Text("✓ Recording saved", f"bold {ACCENT}"))
            yield Static(Text.assemble(("\nSession folder\n", MUTED), (_short(self.path), FOREGROUND)))
            yield Static(
                Text.assemble(
                    ("\nTo make the note, run this in a terminal:\n", MUTED),
                    (f"smolscribe process {self.path.name}", f"bold {FOREGROUND}"),
                )
            )
            yield Static(Text("\nThe app makes the note itself in a later version.", DIM))
        yield Footer()

    def action_done(self) -> None:
        self.dismiss(None)


def _short(path: Path) -> str:
    try:
        return f"~/{path.relative_to(Path.home())}"
    except ValueError:
        return str(path)
