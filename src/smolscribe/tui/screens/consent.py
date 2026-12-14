from datetime import datetime
from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Middle, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Static

from smolscribe.model import Consent
from smolscribe.tui.theme import ACCENT, DIM
from smolscribe.tui.widgets.bar import TopBar

QUESTIONS = (
    "Do all participants in this meeting consent to being recorded?",
    "Do you have the right to record this session, under your workplace policy and the law?",
)


class ConsentScreen(Screen[Consent | None]):
    """Two questions (handoff §11.4). A "no" returns None, and nothing records."""

    DEFAULT_CSS = """
    ConsentScreen { background: $background; }
    ConsentScreen #card { width: 64; height: auto; border: round $primary; padding: 1 3; background: $background; }
    ConsentScreen #step { color: $text-muted; }
    ConsentScreen #question { text-style: bold; padding: 1 0; }
    ConsentScreen #answers { padding-bottom: 1; }
    ConsentScreen #why { color: $text-muted; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("y", "answer(True)", "Yes"),
        Binding("n,escape", "answer(False)", "No"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.step = 0

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Meeting", Text("consent", DIM))
        with Middle(), Center(), Vertical(id="card"):
            yield Static(id="step")
            yield Static(id="question")
            yield Static(
                Text.assemble(("y", f"bold {ACCENT}"), "  Yes      ", ("n", f"bold {ACCENT}"), "  No"), id="answers"
            )
            yield Static("If you answer no, smolscribe records nothing.", id="why")
        yield Footer()

    def on_mount(self) -> None:
        self._show()

    def _show(self) -> None:
        self.query_one("#step", Static).update(f"Consent {self.step + 1} of {len(QUESTIONS)}")
        self.query_one("#question", Static).update(QUESTIONS[self.step])

    def action_answer(self, yes: bool) -> None:
        if not yes:
            self.dismiss(None)
        elif self.step + 1 < len(QUESTIONS):
            self.step += 1
            self._show()
        else:
            self.dismiss(Consent(datetime.now().astimezone(), participants_consent=True, self_confirmed=True))
