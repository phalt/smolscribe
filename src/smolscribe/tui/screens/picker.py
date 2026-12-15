from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, OptionList, Static
from textual.widgets.option_list import Option

from smolscribe.tui.fuzzy import matches
from smolscribe.tui.screens.dialogs import keys
from smolscribe.tui.theme import colors

NEW = "\0new"
WIDTH = 64


class Picker(ModalScreen[str | None]):
    """A fuzzy list with a filter input. With `new`, the typed text is also a choice, for a folder or a note
    that does not exist yet.
    """

    DEFAULT_CSS = """
    Picker { align: center middle; background: $background 60%; }
    Picker > Vertical {
        width: 64; max-width: 96%; height: auto; max-height: 24; background: $panel; border: round $primary;
        padding: 1 2;
    }
    Picker .title { text-style: bold; padding: 0 0 1 0; }
    Picker Input, Picker Input:focus { border: none; padding: 0; height: 1; background: $panel; margin: 0 0 1 0; }
    Picker OptionList, Picker OptionList:focus {
        height: auto; max-height: 14; border: none; background: $panel; padding: 0;
    }
    Picker OptionList > .option-list--option-highlighted,
    Picker OptionList:focus > .option-list--option-highlighted { background: $surface; text-style: none; }
    Picker .hint { padding: 1 0 0 0; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "cancel", "Cancel"),
        Binding("down", "move(1)", show=False, priority=True),
        Binding("up", "move(-1)", show=False, priority=True),
    ]

    def __init__(self, title: str, items: list[str], value: str = "", *, new: bool = False, labels=None) -> None:
        super().__init__()
        self.title_text = title
        self.items = _with_current_first(value, items) if new else items
        self.value = value
        self.new = new
        self.labels: dict[str, str] = labels or {}

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(self.title_text, classes="title")
            yield Input(placeholder="Type to filter" if not self.new else "Type to filter or add")
            yield OptionList()
            yield Static(keys(("Enter", "pick"), ("Esc", "cancel")), classes="hint")

    def on_mount(self) -> None:
        longest = max((len(self.labels.get(item, item)) for item in self.items), default=0)
        self.query_one(Vertical).styles.width = max(WIDTH, longest + 6)  # A long PulseAudio mic name, one line.
        self._fill("")
        options = self.query_one(OptionList)
        for index in range(options.option_count):
            if options.get_option_at_index(index).id == self.value:
                options.highlighted = index

    def on_input_changed(self, event: Input.Changed) -> None:
        self._fill(event.value.strip())

    def _fill(self, query: str) -> None:
        options = self.query_one(OptionList)
        options.clear_options()
        by_label = {self.labels.get(item, item): item for item in self.items}
        for label in matches(query, list(by_label)):
            options.add_option(Option(Text(label, colors.foreground), by_label[label]))
        if self.new and query and query not in self.items:
            options.add_option(Option(Text.assemble(("+ ", f"bold {colors.accent}"), (query, colors.foreground)), NEW))
        if not options.option_count:
            options.add_option(Option(Text("No match", colors.muted), disabled=True))
        options.highlighted = 0 if options.option_count else None

    def action_move(self, step: int) -> None:
        options = self.query_one(OptionList)
        if step > 0:
            options.action_cursor_down()
        else:
            options.action_cursor_up()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        options = self.query_one(OptionList)
        if options.highlighted is not None:
            self._pick(options.get_option_at_index(options.highlighted))

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self._pick(event.option)

    def _pick(self, option: Option) -> None:
        if option.disabled:
            return
        if option.id == NEW:
            self.dismiss(self.query_one(Input).value.strip())
        else:
            self.dismiss(option.id)

    def action_cancel(self) -> None:
        self.dismiss(None)


def _with_current_first(value: str, items: list[str]) -> list[str]:
    return [value, *items] if value and value not in items else items
