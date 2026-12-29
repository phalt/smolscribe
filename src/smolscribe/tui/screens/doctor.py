from collections.abc import Callable
from typing import ClassVar

from rich.table import Table
from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Middle, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Static

from smolscribe.model import Check
from smolscribe.tui.backend import Models
from smolscribe.tui.screens.models import ModelsScreen
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.workers import call_screen

TUI_FIXES = {"ASR model": "m: Models"}
SYMBOLS = {"ok": ("✓", "accent"), "warn": ("!", "warning"), "fail": ("✗", "rec"), "info": ("·", "muted")}


class DoctorScreen(Screen[None]):
    DEFAULT_CSS = """
    DoctorScreen { background: $background; }
    DoctorScreen #card { width: 96; height: auto; border: round $primary; padding: 1 3; background: $background; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("r", "run", "Check again"),
        Binding("m", "models", "Models"),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, run_checks: Callable[[], list[Check]], models: Models) -> None:
        super().__init__()
        self.run_checks = run_checks
        self.models = models
        self.checks: list[Check] | None = None
        self._checking = False

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Doctor")
        with Middle(), Center(), Vertical(id="card"):
            yield Static(Text("Checking", colors.muted), id="checks")
        yield Footer()

    def on_mount(self) -> None:
        self.action_run()

    def action_run(self) -> None:
        if self._checking:
            return
        self._checking = True
        self.query_one("#checks", Static).update(Text("Checking", colors.muted))
        self._check()

    @work(thread=True)
    def _check(self) -> None:
        checks = self.run_checks()
        call_screen(self, self._show, checks)

    def _show(self, checks: list[Check]) -> None:
        self._checking = False
        self.checks = checks
        self.query_one("#checks", Static).update(table(checks))

    def action_models(self) -> None:
        self.app.push_screen(ModelsScreen(self.models), lambda _: self.action_run())

    def action_back(self) -> None:
        self.dismiss(None)


def table(checks: list[Check]) -> Table:
    grid = Table.grid(padding=(0, 2))
    grid.add_column(width=1)
    grid.add_column(no_wrap=True)
    grid.add_column()
    for check in checks:
        symbol, name = SYMBOLS[check.status]
        colour = getattr(colors, name)
        grid.add_row(
            Text(symbol, f"bold {colour}"),
            Text(check.name, f"bold {colors.foreground}"),
            Text(check.value, colors.muted),
        )
        fix = TUI_FIXES.get(check.name, check.fix)
        if fix and check.status != "ok":
            grid.add_row("", "", Text(fix, colors.dim))
    return grid
