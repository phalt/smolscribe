import time
from dataclasses import replace
from typing import ClassVar, Literal

from rich.table import Table
from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Horizontal, Middle, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Static
from textual.worker import get_current_worker

from smolscribe.tui.backend import WrapUp
from smolscribe.tui.screens.dialogs import TextPrompt
from smolscribe.tui.theme import clock, colors
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.widgets.smol import Action, Smol
from smolscribe.wrapup import Cancelled, Choices, Step, Summarised, Written

BAR = 30
LABELS: dict[Step, str] = {"mic": "Mic", "system": "Call", "voices": "Voices", "summary": "Summary", "write": "Write"}
WHIMSY: dict[Step, tuple[str, ...]] = {
    "mic": ("Writing down every word you said", "Catching your ums and ahs", "Turning your voice into text"),
    "system": ("Listening back to the call", "Writing down what they said", "Untangling the crosstalk"),
    "voices": ("Learning who sounds like whom", "Sorting voices into little piles", "Telling the voices apart"),
    "summary": ("Asking Ollama for the gist", "Boiling it down to the good bits", "Finding the decisions"),
    "write": ("Writing the note into your vault", "Putting the note on the shelf"),
}
WHIMSY_S = 4.0
TICK_S = 0.1
SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


Stage = Literal["transcribe", "summary", "write"]


class ProcessingScreen(Screen[Written | Summarised | bool | None]):
    DEFAULT_CSS = """
    ProcessingScreen { background: $background; }
    ProcessingScreen #card { width: 72; height: auto; border: round $primary; padding: 1 3; background: $background; }
    ProcessingScreen #name { text-style: bold; padding: 0 0 1 0; }
    ProcessingScreen #whimsy { padding: 1 0 0 0; }
    ProcessingScreen Smol { margin-right: 2; }
    ProcessingScreen #corner { height: auto; align-horizontal: right; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape", "cancel", "Cancel")]

    def __init__(
        self, wrap: WrapUp, choices: Choices, stage: Stage = "transcribe", summarised: Summarised | None = None
    ) -> None:
        super().__init__()
        self.wrap = wrap
        self.choices = choices
        self.stage = stage
        self.summarised = summarised
        transcript: list[Step] = [*wrap.channels]
        if wrap.voices and choices.voices:
            transcript.append("voices")
        steps = list(transcript)
        if choices.summary:
            steps.append("summary")
        steps.append("write")
        self.done: dict[Step, float | None] = dict.fromkeys(steps)
        if stage != "transcribe":
            self.done.update(dict.fromkeys(transcript, 1.0))
        if stage == "write" and choices.summary:
            self.done["summary"] = 1.0
        self.cancelled = False
        self.started = time.monotonic()
        self._ticks = 0

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Processing", Text(clock(0), colors.muted))
        with Middle(), Center(), Vertical(id="card"):
            yield Static(Text(self.choices.title or self.wrap.path.name, colors.foreground), id="name")
            yield Static(id="steps")
            yield Static(id="whimsy")
        with Horizontal(id="corner"):
            yield Smol(self._mood())
        yield Footer()

    def on_mount(self) -> None:
        self.set_interval(TICK_S, self._advance)
        self.tick()
        self.run()

    def _advance(self) -> None:
        self._ticks += 1
        self.tick()

    def tick(self) -> None:
        self.query_one(TopBar).set_status(Text(clock(time.monotonic() - self.started), colors.muted))
        table = Table.grid(padding=(0, 2))
        for step, fraction in self.done.items():
            table.add_row(*_row(step, fraction, self._ticks))
        self.query_one("#steps", Static).update(table)
        self.query_one("#whimsy", Static).update(Text(self._whimsy(), f"italic {colors.muted}"))
        self.query_one(Smol).action = self._mood()

    def _busy(self) -> Step:
        return next((step for step, fraction in self.done.items() if fraction is None or fraction < 1), "write")

    def _mood(self) -> Action:
        return "thinking" if self._busy() == "summary" else "writing"

    def _whimsy(self) -> str:
        lines = WHIMSY[self._busy()]
        return lines[int((time.monotonic() - self.started) / WHIMSY_S) % len(lines)] + " …"

    def show(self, step: Step, fraction: float) -> None:
        self.done[step] = fraction
        self.tick()

    @work(thread=True, exit_on_error=False)
    def run(self) -> None:
        worker = get_current_worker()

        def progress(step: Step, fraction: float) -> None:
            if self.cancelled or worker.is_cancelled:
                raise Cancelled
            self.app.call_from_thread(self.show, step, fraction)

        try:
            if self.stage == "transcribe":
                self.wrap.transcribe(self.choices, progress)
                result: Written | Summarised | bool = True
            elif self.stage == "summary":
                result = self.wrap.summarise(self.choices, progress)
            else:
                result = self.wrap.write(self.choices, progress, self.summarised)
        except Cancelled:
            self.app.call_from_thread(self.dismiss, None)
            return
        if isinstance(result, Summarised) and result.title is not None:
            self.app.call_from_thread(self._ask_title, result)
            return
        self.app.call_from_thread(self.dismiss, result)

    def _ask_title(self, summarised: Summarised) -> None:
        """The suggested title opens in an input, so the user can change it before the write (D59). Esc goes back
        to review.
        """

        def done(title: str | None) -> None:
            self.dismiss(None if title is None else replace(summarised, title=title))

        self.app.push_screen(TextPrompt("Title", "Title", value=summarised.title or ""), done)

    def action_cancel(self) -> None:
        self.cancelled = True
        self.query_one(TopBar).set_status(Text("cancelling", colors.rec))


def _row(step: Step, fraction: float | None, tick: int = 0) -> tuple[Text, Text, Text, Text]:
    if fraction is None:
        icon, label, done = Text("○", colors.dim), Text(LABELS[step], colors.muted), 0.0
    elif fraction >= 1:
        icon, label, done = Text("✓", colors.accent), Text(LABELS[step], colors.foreground), 1.0
    else:
        spin = Text(SPINNER[tick % len(SPINNER)], colors.accent)
        icon, label, done = spin, Text(LABELS[step], f"bold {colors.foreground}"), fraction
    if step not in ("mic", "system", "voices"):
        # Ollama and the writer give no fraction, so these steps show only their state.
        return icon, label, Text(), Text()
    filled = round(done * BAR)
    bar = Text.assemble(("━" * filled, colors.accent), ("─" * (BAR - filled), colors.dim))
    percent = Text("" if fraction is None else f"{int(done * 100)}%".rjust(4), colors.muted)
    return icon, label, bar, percent
