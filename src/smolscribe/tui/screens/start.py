from datetime import date
from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Footer, OptionList, Static
from textual.widgets.option_list import Option

from smolscribe import __version__
from smolscribe.sessions import SessionRow, Stats, people, stats
from smolscribe.tui.backend import Mode, Status
from smolscribe.tui.screens.sessions import fit, title
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.widgets.charts import NoteMap, WeekBars, duration
from smolscribe.tui.widgets.people import People
from smolscribe.tui.widgets.smol import Smol


def _option(key: str, title: str) -> Text:
    return Text.assemble((f"{key}  ", f"bold {colors.accent}"), (title, f"bold {colors.foreground}"))


class StartScreen(Screen[Mode]):
    DEFAULT_CSS = """
    StartScreen { background: $background; }
    StartScreen #body { padding: 0 2; }
    StartScreen #left { width: 38; }
    StartScreen.-narrow #left { width: 30; }
    StartScreen.-tiny #left { width: 26; }
    StartScreen.-tiny #words { display: none; }
    StartScreen #card { height: auto; border: round $primary; padding: 1 2; background: $background; }
    StartScreen #ask { text-style: bold; color: $text-muted; padding-bottom: 1; }
    StartScreen OptionList, StartScreen OptionList:focus {
        height: auto; border: none; background: $background; padding: 0;
    }
    StartScreen OptionList > .option-list--option { padding: 0; background: $background; }
    StartScreen OptionList > .option-list--option-highlighted,
    StartScreen OptionList:focus > .option-list--option-highlighted { background: $panel; text-style: none; }
    StartScreen #live { padding: 1 1 0 1; }
    StartScreen #todo { padding: 1 1 0 1; }
    StartScreen #mascot { height: 1fr; align: center middle; }
    StartScreen.-short Smol { offset-y: -1; }
    StartScreen #right { width: 1fr; padding-left: 2; }
    StartScreen #tiles { height: 5; }
    StartScreen .tile { width: 1fr; height: 5; border: round $panel; padding: 0 1; text-wrap: nowrap; }
    StartScreen #trends { height: auto; margin-top: 1; }
    StartScreen WeekBars { width: 30; height: 6; }
    StartScreen.-tall WeekBars { height: 11; }
    StartScreen People { width: 1fr; height: 6; margin-left: 2; }
    StartScreen.-tall People { height: 11; }
    StartScreen.-tiny People { display: none; }
    StartScreen #recent { margin-top: 1; height: 5; }
    StartScreen.-tall #recent { height: 7; }
    StartScreen NoteMap { margin-top: 1; height: 9; }
    StartScreen.-tall NoteMap { height: 11; }
    StartScreen.-short NoteMap { display: none; }
    """
    HORIZONTAL_BREAKPOINTS = [(0, "-tiny"), (80, "-narrow"), (100, "-wide")]
    VERTICAL_BREAKPOINTS = [(0, "-short"), (30, "-medium"), (40, "-tall")]
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("m", "pick('meeting')", "Meeting"),
        Binding("v", "pick('voice_note')", "Voice note"),
        Binding("d", "app.doctor", "Doctor"),
        Binding("s", "app.models", "Models"),
        Binding("l", "app.sessions", "Sessions"),
        Binding("a", "app.ask", "Ask"),
        Binding("c", "app.settings", "Settings"),
    ]

    def __init__(
        self, live: Status, rows: list[SessionRow] | None = None, today: date | None = None, user_name: str = ""
    ) -> None:
        super().__init__()
        self.live = live
        self.rows = rows or []
        self.today = today or date.today()
        self.user_name = user_name
        self.unprocessed = sum(row.can_process for row in self.rows)

    def compose(self) -> ComposeResult:
        totals = stats(self.rows, self.today)
        yield TopBar("smolscribe", Text(f"v{__version__}", colors.dim))
        with Horizontal(id="body"):
            with Vertical(id="left"):
                with Vertical(id="card"):
                    yield Static("Record", id="ask")
                    yield OptionList(
                        Option(_option("m", "Meeting"), "meeting"),
                        Option("", disabled=True),
                        Option(_option("v", "Voice note"), "voice_note"),
                    )
                yield Static(live_hint(self.live), id="live")
                yield Static(
                    Text.assemble(("○ ", colors.warning), (f"{self.unprocessed} not processed", colors.warning)),
                    id="todo",
                )
                with Vertical(id="mascot"):
                    yield Smol("idle", day=self.today)
            with Vertical(id="right"):
                with Horizontal(id="tiles"):
                    yield Static(_tile("Week", duration(totals.week), _change(totals)), classes="tile")
                    yield Static(_tile("Sessions", f"{totals.sessions:,}"), classes="tile")
                    yield Static(_tile("Words", _count(totals.words)), classes="tile", id="words")
                with Horizontal(id="trends"):
                    yield WeekBars(totals.last_7_days, self.today)
                    yield People(people(self.rows, self.today, self.user_name))
                yield Recent(self.rows, self.today, id="recent")
                yield NoteMap(totals.notes_per_day, self.today)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#todo").display = self.unprocessed > 0

    def set_live(self, live: Status) -> None:
        self.live = live
        self.query_one("#live", Static).update(live_hint(live))

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.action_pick(event.option.id or "meeting")

    def action_pick(self, mode: str) -> None:
        self.dismiss("voice_note" if mode == "voice_note" else "meeting")


class Recent(Static):
    def __init__(self, rows: list[SessionRow], today: date, id: str | None = None) -> None:
        super().__init__(id=id)
        self.rows = [row for row in rows if row.state not in ("empty", "broken")][:RECENT]
        self.today = today

    def render(self) -> Text:
        width = self.content_size.width
        name_width = max(10, min(30, width - 2 - 7 - (10 if width >= 48 else 0)))
        text = Text.assemble(("Recent", f"bold {colors.muted}"))
        for row in self.rows:
            text.append("\n")
            text.append("◇ " if row.voice_note else "◆ ", colors.accent)
            text.append(fit(title(row), name_width), colors.foreground)
            text.append(_when(row, self.today).rjust(7), colors.dim)
            if width >= 48:
                text.append((duration(row.duration) if row.duration else "").rjust(10), colors.muted)
        return text


RECENT = 6


def _tile(label: str, value: str, change: Text | None = None) -> Text:
    text = Text.assemble((label + "\n", colors.dim), (value, f"bold {colors.foreground}"))
    if change is not None:
        text.append("\n")
        text.append_text(change)
    return text


def _change(totals: Stats) -> Text | None:
    delta = totals.week - totals.previous_week
    if abs(delta) < 60:
        return None
    if delta > 0:
        return Text(f"▲ {duration(delta)}", colors.success)
    return Text(f"▼ {duration(-delta)}", colors.dim)


def _count(words: int) -> str:
    if words >= 1_000_000:
        return f"{words / 1e6:.1f}M"
    if words >= 1000:
        return f"{words / 1000:.1f}k"
    return str(words)


def _when(row: SessionRow, today: date) -> str:
    if row.created is None:
        return ""
    day = row.created.date()
    if day == today:
        return row.created.strftime("%H:%M")
    if 0 < (today - day).days < 7:
        return row.created.strftime("%a")
    return row.created.strftime("%d %b")


def live_hint(live: Status) -> Text:
    """A model icon and the model name, or why there is no live text."""
    match live.state:
        case "on":
            return Text.assemble(("◆ ", colors.accent), (live.message, colors.muted))
        case "loading":
            return Text.assemble(("◇ ", colors.accent), ("Loading model", colors.muted))
        case _:
            return Text.assemble(("○ ", colors.warning), (live.message, colors.warning))
