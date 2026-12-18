from dataclasses import replace
from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import SelectionList, Static

from smolscribe.config import FormatError
from smolscribe.tui.backend import Editor, Review
from smolscribe.tui.screens.dialogs import TextPrompt, keys
from smolscribe.tui.theme import colors

Pair = tuple[str, str]


class AddWords(ModalScreen[list[Pair]]):
    DEFAULT_CSS = """
    AddWords { align: center middle; background: $background 60%; }
    AddWords > Vertical {
        width: auto; min-width: 44; max-width: 72; height: auto;
        background: $panel; border: round $primary; padding: 1 3;
    }
    AddWords .title { text-style: bold; color: $foreground; padding-bottom: 1; }
    AddWords SelectionList, AddWords SelectionList:focus {
        height: auto; max-height: 10; border: none; background: $panel; padding: 0; margin-bottom: 1;
    }
    AddWords SelectionList > .option-list--option-highlighted,
    AddWords SelectionList:focus > .option-list--option-highlighted { background: $primary 15%; text-style: none; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("enter", "add", "Add", priority=True),
        Binding("e", "edit", "Edit"),
        Binding("escape", "skip", "Skip"),
    ]

    def __init__(self, pairs: list[Pair]) -> None:
        super().__init__()
        self.pairs = pairs

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static("Add to dictionary?", classes="title")
            yield SelectionList[int](*((_label(pair), i, True) for i, pair in enumerate(self.pairs)))
            yield Static(keys(("Space", "pick"), ("e", "edit"), ("Enter", "add"), ("Esc", "skip")))

    def action_edit(self) -> None:
        index = self.query_one(SelectionList).highlighted
        if index is None:
            return
        heard, correct = self.pairs[index]
        prompt = TextPrompt("Replacement", "heard = correct", value=f"{heard} = {correct}")
        self.app.push_screen(prompt, lambda text: self._edited(index, text))

    def _edited(self, index: int, text: str | None) -> None:
        if not text:
            return
        heard, _, correct = (part.strip() for part in text.partition("="))
        if not heard or not correct:
            self.notify("Use: heard = correct", severity="error")
            return
        self.pairs[index] = (heard, correct)
        options = self.query_one(SelectionList)
        picked = options.selected
        options.clear_options()
        options.add_options((_label(pair), i, i in picked) for i, pair in enumerate(self.pairs))
        options.highlighted = index

    def action_add(self) -> None:
        picked = self.query_one(SelectionList).selected
        self.dismiss([pair for i, pair in enumerate(self.pairs) if i in picked])

    def action_skip(self) -> None:
        self.dismiss([])


def _label(pair: Pair) -> Text:
    heard, correct = pair
    label = Text.assemble((heard, colors.foreground), (" = ", colors.dim), (correct, f"bold {colors.accent}"))
    if len(heard.split()) == 1:
        label.append("  ⚠ one word", colors.warning)
    return label


def suggestions(review: Review, editor: Editor, old: str, new: str) -> list[Pair]:
    try:
        settings = editor.load()
    except FormatError:
        return []
    return review.suggest(old, new, settings.dictionary.replace)


def add(review: Review, editor: Editor, pairs: list[Pair]) -> str:
    added = dict(pairs)
    try:
        settings = editor.load()
        dictionary = settings.dictionary
        editor.save(replace(settings, dictionary=replace(dictionary, replace={**dictionary.replace, **added})))
    except FormatError as error:
        return str(error)
    fixed = review.fix(added)
    lines = f", {fixed} more line{'s' if fixed != 1 else ''} fixed" if fixed else ""
    return "Added " + ", ".join(f"{heard} = {correct}" for heard, correct in added.items()) + lines
