from pathlib import Path
from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Horizontal, Middle, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Static

from smolscribe.tui.screens.settings_fields import item_label
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.widgets.smol import Smol
from smolscribe.wrapup import Written


class SavedScreen(Screen[None]):
    """The note in the vault, or the error and the note in the session folder (handoff §13)."""

    DEFAULT_CSS = """
    SavedScreen { background: $background; }
    SavedScreen #card { width: 80; height: auto; border: round $primary; padding: 1 3; background: $background; }
    SavedScreen #card.failed { border: round $error; }
    SavedScreen #corner { height: auto; align-horizontal: right; }
    SavedScreen Smol { margin-right: 2; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [Binding("enter", "done", "Return")]

    def __init__(self, written: Written) -> None:
        super().__init__()
        self.written = written

    def compose(self) -> ComposeResult:
        written = self.written
        failed = written.path is None
        status = Text("✗ not written", colors.rec) if failed else Text("✓ written", colors.accent)
        yield TopBar("smolscribe", status)
        with Middle(), Center(), Vertical(id="card", classes="failed" if failed else ""):
            if written.path is not None:
                yield Static(Text("✓ Written", f"bold {colors.accent}"))
                yield Static(Text(f"\n{short(written.path)}", colors.foreground))
                if written.tags:
                    yield Static(Text(" ".join(f"#{tag}" for tag in written.tags), colors.muted))
            else:
                yield Static(Text("✗ Not written", f"bold {colors.rec}"))
                yield Static(Text(f"\n{written.error}", colors.foreground))
                if written.fallback is not None:
                    yield Static(Text(f"\n{short(written.fallback)}", colors.muted))
            if written.item is not None:
                found = Text.assemble(("✧ ", colors.bookmark), (f"Smol found {_a(written.item)}", colors.foreground))
                yield Static(Text("\n") + found, id="found")
            if written.summary_error:
                yield Static(Text(f"\nNo summary: {written.summary_error}", colors.warning))
            if written.labels_error:
                yield Static(Text(f"\nNo title or tags: {written.labels_error}", colors.warning))
        if not failed:
            with Horizontal(id="corner"):
                yield Smol("done", item=written.item)
        yield Footer()

    def action_done(self) -> None:
        self.dismiss(None)


def _a(item: str) -> str:
    label = item_label(item).lower()
    return label if label.endswith("s") else f"a {label}"


def short(path: Path) -> str:
    try:
        return f"~/{path.relative_to(Path.home())}"
    except ValueError:
        return str(path)
