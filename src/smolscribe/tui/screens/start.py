from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Horizontal, Middle, Vertical
from textual.screen import Screen
from textual.widgets import Footer, OptionList, Static
from textual.widgets.option_list import Option

from smolscribe import __version__
from smolscribe.tui.backend import Mode, Status
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.widgets.mochi import Mochi


def _option(key: str, title: str) -> Text:
    """A blank line above and below makes each option three rows tall."""
    return Text.assemble("\n", (f"{key}  ", f"bold {colors.accent}"), (title, f"bold {colors.foreground}"), "\n")


class StartScreen(Screen[Mode]):
    """Picks a meeting or a voice note (D21). The app pushes the next screen."""

    DEFAULT_CSS = """
    StartScreen { background: $background; }
    StartScreen #card { width: 64; height: auto; border: round $primary; padding: 2 3; background: $background; }
    StartScreen #ask { text-style: bold; padding: 0 2 1 2; }
    StartScreen OptionList, StartScreen OptionList:focus {
        height: auto; border: none; background: $background; padding: 0;
    }
    StartScreen OptionList > .option-list--option { padding: 0 2; background: $background; }
    StartScreen OptionList > .option-list--option-highlighted,
    StartScreen OptionList:focus > .option-list--option-highlighted { background: $panel; text-style: none; }
    StartScreen OptionList > .option-list--separator { color: $background; }
    StartScreen #live { width: 64; padding: 1 3 0 3; }
    StartScreen #todo { width: 64; padding: 0 3; }
    StartScreen #corner { height: auto; align-horizontal: right; }
    StartScreen Mochi { margin-right: 2; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("m", "pick('meeting')", "Meeting"),
        Binding("v", "pick('voice_note')", "Voice note"),
        Binding("d", "app.doctor", "Doctor"),
        Binding("s", "app.models", "Models"),
        Binding("l", "app.sessions", "Sessions"),
        Binding("c", "app.settings", "Settings"),
    ]

    def __init__(self, live: Status, unprocessed: int = 0) -> None:
        super().__init__()
        self.live = live
        self.unprocessed = unprocessed

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe", Text(f"v{__version__}", colors.dim))
        with Middle(), Center():
            with Vertical(id="card"):
                yield Static("What do you want to record?", id="ask")
                yield OptionList(
                    Option(_option("m", "Meeting"), "meeting"),
                    None,
                    Option(_option("v", "Voice note"), "voice_note"),
                )
            yield Static(live_hint(self.live), id="live")
            yield Static(
                Text.assemble(("○ ", colors.warning), (f"{self.unprocessed} not processed", colors.warning)), id="todo"
            )
        with Horizontal(id="corner"):
            yield Mochi("idle")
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


def live_hint(live: Status) -> Text:
    """A model icon and the model name, or why there is no live text."""
    match live.state:
        case "on":
            return Text.assemble(("◆ ", colors.accent), (live.message, colors.muted))
        case "loading":
            return Text.assemble(("◇ ", colors.accent), ("Loading model", colors.muted))
        case _:
            return Text.assemble(("○ ", colors.warning), (live.message, colors.warning))
