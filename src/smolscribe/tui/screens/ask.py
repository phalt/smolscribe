"""Ask your notes (D57). Smol answers a question from the notes in the profile folders, with numbered sources."""

from collections.abc import Callable
from datetime import date
from typing import ClassVar, Literal

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Input, Static

from smolscribe.ask.answer import CITE
from smolscribe.ask.index import Hit
from smolscribe.ask.service import Answer, AskError, Source
from smolscribe.tui.backend import Asker
from smolscribe.tui.screens.sessions import fit
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.widgets.smol import Action, Smol
from smolscribe.tui.workers import call_screen

State = Literal["reading", "ready", "thinking", "answered", "problem"]
SMOL: dict[State, Action] = {
    "reading": "writing",
    "ready": "idle",
    "thinking": "thinking",
    "answered": "done",
    "problem": "sleeping",
}
GREETING = "Ask me about your notes."
NO_NOTES = "No notes yet."
NO_ANSWER = "I can't find that in your notes."


class Stopped(Exception):
    pass


class AskScreen(Screen[None]):
    DEFAULT_CSS = """
    AskScreen { background: $background; }
    AskScreen #body { padding: 1 2 0 2; }
    AskScreen #left { width: 22; align: center top; padding-top: 2; }
    AskScreen.-narrow #left { width: 18; }
    AskScreen #tail { color: $primary; width: 2; padding-top: 3; }
    AskScreen #right { width: 1fr; }
    AskScreen #you { color: $text-muted; padding: 0 1 1 1; }
    AskScreen #bubble { height: auto; max-height: 14; border: round $primary; padding: 1 2; }
    AskScreen #sources { padding: 1 1 0 1; }
    AskScreen Input { margin: 0 2; border: round $panel; }
    AskScreen Input:focus { border: round $primary; }
    """
    HORIZONTAL_BREAKPOINTS = [(0, "-narrow"), (90, "-wide")]
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("enter", "ask", "Ask", priority=True),
        Binding("enter", "open", "Open in Obsidian", priority=True),
        Binding("up", "source(-1)", "Source", key_display="↑↓", priority=True),
        Binding("down", "source(1)", "Source", show=False, priority=True),
        Binding("escape", "stop", "Stop"),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, asker: Asker, today: date | None = None) -> None:
        super().__init__()
        self.asker = asker
        self.today = today or date.today()
        self.state: State = "reading"
        self.question = ""
        self.sources: list[Source] = []
        self.selected = 0
        self.run = 0
        """Each read or question has a new number. A worker from an older run stops at its next call."""
        self._text = ""

    def compose(self) -> ComposeResult:
        yield TopBar("Ask", Text("Reading notes", colors.warning))
        with Horizontal(id="body"):
            with Vertical(id="left"):
                yield Smol("writing")
            yield Static("◀", id="tail")
            with Vertical(id="right"):
                yield Static(id="you")
                yield Static(Text("Reading your notes…", colors.muted), id="bubble")
                yield Sources(id="sources")
        yield Input(placeholder="Ask a question", id="question")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#you").display = False
        self.query_one(Sources).display = False
        self.query_one("#question", Input).focus()
        self._read(self.run)

    @work(thread=True, group="ask")
    def _read(self, run: int) -> None:
        try:
            try:
                self.asker.check()
                notes = self.asker.refresh(lambda done, total: self._call(run, self._reading, done, total))
            except AskError as error:
                self._call(run, self._problem, error)
            else:
                self._call(run, self._ready, notes)
        except Stopped:
            pass

    def _reading(self, done: int, total: int) -> None:
        if total:
            self.query_one(TopBar).set_status(Text(f"Reading notes {done}/{total}", colors.warning))

    def _ready(self, notes: int) -> None:
        self._set("ready")
        self._status(notes)
        self._bubble(Text(GREETING if notes else NO_NOTES, colors.foreground))

    def _status(self, notes: int) -> None:
        self.query_one(TopBar).set_status(Text(f"{notes:,} note{'' if notes == 1 else 's'}", colors.dim))

    def _problem(self, error: AskError) -> None:
        self._set("problem")
        self.query_one(TopBar).set_status(Text(str(error), colors.warning))
        text = Text(str(error), colors.foreground)
        if error.hint:
            text.append(f"\n\n{error.hint}", f"bold {colors.accent}")
        self._bubble(text)

    def action_ask(self) -> None:
        # A priority key runs before the input handles the keys typed just before it, so wait for the input.
        self.query_one("#question", Input).call_later(self._ask)

    def _ask(self) -> None:
        if self.state == "thinking":
            return
        field = self.query_one("#question", Input)
        question = field.value.strip()
        if not question:
            return
        field.value = ""
        self.question, self.sources, self.selected, self._text = question, [], 0, ""
        self.run += 1
        you = self.query_one("#you", Static)
        you.update(Text.assemble(("You  ", f"bold {colors.muted}"), (question, colors.foreground)))
        you.display = True
        self._set("thinking")
        self._bubble(Text("Searching…", colors.muted))
        self._sources()
        self._think(self.run, question)

    @work(thread=True, group="ask")
    def _think(self, run: int, question: str) -> None:
        try:
            try:
                hits = self.asker.search(question)
                if not hits:
                    self._call(run, self._answered, Answer(NO_ANSWER, []))
                    return
                self._call(run, self._searched, hits)
                answer = self.asker.answer(question, hits, lambda part: self._call(run, self._part, part), self.today)
            except AskError as error:
                self._call(run, self._failed, error)
            else:
                self._call(run, self._answered, answer)
        except Stopped:
            pass

    def _searched(self, hits: list[Hit]) -> None:
        notes = len({hit.chunk.path for hit in hits})
        self._bubble(Text(f"Reading {notes} note{'' if notes == 1 else 's'}…", colors.muted))

    def _part(self, text: str) -> None:
        self._text += text
        self._bubble(cited_text(self._text))

    def _answered(self, answer: Answer) -> None:
        self.sources = answer.sources
        self._set("answered")
        self._bubble(cited_text(answer.text))
        self._sources()

    def _failed(self, error: AskError) -> None:
        self._set("ready")
        self._bubble(Text(str(error), colors.warning))

    def _call(self, run: int, callback: Callable[..., None], *args: object) -> None:
        """Calls `callback` on the app thread. Raises Stopped in a worker of an old run, or when the screen has gone,
        so the worker stops its Ollama call.
        """

        def call() -> None:
            if run != self.run:
                raise Stopped
            callback(*args)

        if not call_screen(self, call):
            raise Stopped

    def action_source(self, step: int) -> None:
        if self.sources:
            self.selected = (self.selected + step) % len(self.sources)
            self._sources()

    def action_open(self) -> None:
        if self.sources:
            try:
                self.asker.open_in_obsidian(self.sources[self.selected].hit)
            except (OSError, RuntimeError) as error:
                self.notify(str(error), severity="error", timeout=12)

    def _sources(self) -> None:
        widget = self.query_one(Sources)
        widget.display = bool(self.sources)
        widget.show(self.sources, self.selected)
        self.refresh_bindings()

    def action_stop(self) -> None:
        self.run += 1
        self._set("ready")
        self._bubble(Text("Stopped", colors.muted))

    def action_back(self) -> None:
        self.run += 1
        self.dismiss(None)

    def _set(self, state: State) -> None:
        self.state = state
        self.query_one(Smol).action = SMOL[state]
        self.query_one("#question", Input).disabled = state == "problem"
        self.refresh_bindings()

    def _bubble(self, text: Text) -> None:
        self.query_one("#bubble", Static).update(text)

    def on_input_changed(self, _: Input.Changed) -> None:
        self.refresh_bindings()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        typed = bool(self.query_one("#question", Input).value.strip())
        if action == "ask":
            return self.state in ("ready", "answered") and (typed or not self.sources)
        if action == "open":
            return self.state == "answered" and bool(self.sources) and not typed
        if action == "source":
            return self.state == "answered" and len(self.sources) > 1
        if action == "stop":
            return self.state == "thinking"
        if action == "back":
            return self.state != "thinking"
        return True


def cited_text(answer: str) -> Text:
    text = Text(answer, colors.foreground)
    text.highlight_regex(CITE, f"bold {colors.accent}")
    return text


class Sources(Static):
    def __init__(self, id: str | None = None) -> None:
        super().__init__(id=id)
        self.sources: list[Source] = []
        self.selected = 0

    def show(self, sources: list[Source], selected: int) -> None:
        self.sources, self.selected = sources, selected
        self.refresh()

    def render(self) -> Text:
        return sources_text(self.sources, self.selected, self.content_size.width)


def sources_text(sources: list[Source], selected: int, width: int) -> Text:
    """One row for each source: number, title, date and, when it fits, the clock. The quote shows under the
    selected one.
    """
    text = Text.assemble(("Sources", f"bold {colors.muted}"))
    wide = width >= 64
    name_width = max(12, width - 5 - 8 - (10 if wide else 0) - 1)
    for i, source in enumerate(sources):
        chunk = source.hit.chunk
        text.append("\n")
        text.append("▸ " if i == selected else "  ", colors.accent)
        text.append(f"{source.hit.number}  ", f"bold {colors.accent}")
        text.append(fit(chunk.title, name_width), colors.foreground)
        text.append(short_date(chunk.date).rjust(8), colors.dim)
        if wide:
            text.append(chunk.clock.rjust(10), colors.muted)
        if i == selected and source.quote:
            text.append("\n     ")
            text.append(fit(f"“{source.quote}”", width - 5).rstrip(), f"italic {colors.dim}")
    return text


def short_date(iso: str) -> str:
    try:
        return f"{date.fromisoformat(iso):%-d %b}"
    except ValueError:
        return ""
