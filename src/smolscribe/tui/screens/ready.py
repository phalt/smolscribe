from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Middle, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Static

from smolscribe.tui.screens.dialogs import keys
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar


class ReadyScreen(Screen[bool]):

    DEFAULT_CSS = """
    ReadyScreen { background: $background; }
    ReadyScreen #card { width: 64; height: auto; border: round $primary; padding: 1 3; background: $background; }
    ReadyScreen #ready { text-style: bold; padding: 0 0 1 0; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("enter", "dismiss(True)", "Record"),
        Binding("escape", "dismiss(False)", "Cancel"),
    ]

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Meeting", Text("ready", colors.dim))
        with Middle(), Center(), Vertical(id="card"):
            yield Static("Ready?", id="ready")
            yield Static(keys(("Enter", "record"), ("Esc", "cancel")))
        yield Footer()
