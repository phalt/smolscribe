from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Horizontal, Middle, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Input, OptionList, Static
from textual.widgets.option_list import Option

from smolscribe.config import DictionaryConfig
from smolscribe.tui.backend import Editor
from smolscribe.tui.screens.dialogs import TextPrompt
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar

SOURCE_WIDTH = 16


class DictionaryScreen(Screen[tuple[DictionaryConfig, bool]]):
    """Terms and replacements, with a test sentence. Returns the dictionary, and True for `ctrl+s` (save now).
    Esc keeps the changes as unsaved settings.
    """

    DEFAULT_CSS = """
    DictionaryScreen { background: $background; }
    DictionaryScreen #card { width: 88; height: 22; border: round $primary; padding: 1 2; background: $background; }
    DictionaryScreen #lists { height: 1fr; }
    DictionaryScreen #lists > Vertical { width: 1fr; }
    DictionaryScreen #lists > Vertical#right { width: 2fr; margin: 0 0 0 2; }
    DictionaryScreen .heading { color: $text-muted; padding: 0 1; }
    DictionaryScreen OptionList, DictionaryScreen OptionList:focus {
        height: 1fr; border: none; background: $background; padding: 0;
    }
    DictionaryScreen OptionList > .option-list--option { padding: 0 1; background: $background; }
    DictionaryScreen OptionList > .option-list--option-highlighted { background: $background; text-style: none; }
    DictionaryScreen OptionList:focus > .option-list--option-highlighted { background: $panel; text-style: none; }
    DictionaryScreen #test-row { height: 1; margin: 1 0 0 0; padding: 0 1; }
    DictionaryScreen #test-label { width: 8; color: $text-muted; }
    DictionaryScreen Input, DictionaryScreen Input:focus {
        border: none; padding: 0; height: 1; width: 1fr; background: transparent;
    }
    DictionaryScreen #result { height: 2; padding: 0 1 0 9; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("tab", "app.focus_next", "Switch", key_display="tab"),
        Binding("enter", "edit", "Edit", priority=True),
        Binding("a", "add", "Add"),
        Binding("x", "delete", "Delete"),
        Binding("ctrl+s", "save", "Save", priority=True),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, editor: Editor, dictionary: DictionaryConfig) -> None:
        super().__init__()
        self.editor = editor
        self.terms = list(dictionary.terms)
        self.replace = dict(dictionary.replace)
        self.original = dictionary

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Dictionary")
        with Middle(), Center(), Vertical(id="card"):
            with Horizontal(id="lists"):
                with Vertical():
                    yield Static("Terms", classes="heading")
                    yield OptionList(id="terms", classes="thin-scroll")
                with Vertical(id="right"):
                    yield Static("Replacements", classes="heading")
                    yield OptionList(id="replace", classes="thin-scroll")
            with Horizontal(id="test-row"):
                yield Static("Test", id="test-label")
                yield Input(placeholder="Type a sentence", id="test")
            yield Static(id="result")
        yield Footer()

    def on_mount(self) -> None:
        self._fill()
        self.query_one("#terms", OptionList).focus()

    @property
    def dictionary(self) -> DictionaryConfig:
        return DictionaryConfig(tuple(self.terms), dict(self.replace))

    def _fill(self) -> None:
        terms = self.query_one("#terms", OptionList)
        keep = terms.highlighted
        terms.clear_options()
        terms.add_options([Option(Text(term, colors.foreground), term) for term in self.terms] or [_none()])
        terms.highlighted = min(keep or 0, terms.option_count - 1)

        replace = self.query_one("#replace", OptionList)
        keep = replace.highlighted
        broad = set(self.editor.one_word_sources(self.replace))
        replace.clear_options()
        replace.add_options([Option(_replacement(s, t, s in broad), s) for s, t in self.replace.items()] or [_none()])
        replace.highlighted = min(keep or 0, replace.option_count - 1)
        self._test()
        dirty = self.dictionary != self.original
        self.query_one(TopBar).set_status(Text("Unsaved", colors.warning) if dirty else "")

    def on_input_changed(self, event: Input.Changed) -> None:
        self._test()

    def _test(self) -> None:
        text = self.query_one("#test", Input).value
        parts = self.editor.test_sentence(self.replace, text)
        result = Text.assemble(*((part, f"bold {colors.accent}" if hit else colors.foreground) for part, hit in parts))
        self.query_one("#result", Static).update(result)

    def _list(self) -> OptionList | None:
        focused = self.focused
        return focused if isinstance(focused, OptionList) else None

    def _selected(self) -> str | None:
        options = self._list()
        if options is None or options.highlighted is None:
            return None
        return options.get_option_at_index(options.highlighted).id

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action in ("edit", "add", "delete"):
            return self._list() is not None
        return True

    def action_add(self) -> None:
        self._prompt(None)

    def action_edit(self) -> None:
        self._prompt(self._selected())

    def _prompt(self, current: str | None) -> None:
        options = self._list()
        if options is None:
            return
        if options.id == "terms":
            prompt = TextPrompt("Term", "Name or word", value=current or "")
            self.app.push_screen(prompt, lambda text: self._term_set(current, text))
        else:
            value = f"{current} = {self.replace[current]}" if current else ""
            prompt = TextPrompt("Replacement", "heard = correct", value=value)
            self.app.push_screen(prompt, lambda text: self._replace_set(current, text))

    def _term_set(self, old: str | None, text: str | None) -> None:
        if not text:
            return
        if old in self.terms:
            self.terms[self.terms.index(old)] = text
        elif text not in self.terms:
            self.terms.append(text)
        self._fill()

    def _replace_set(self, old: str | None, text: str | None) -> None:
        if not text:
            return
        source, _, target = (part.strip() for part in text.partition("="))
        if not source or not target:
            self.notify("Use: heard = correct", severity="error")
            return
        if old is not None:
            self.replace = {(source if k == old else k): (target if k == old else v) for k, v in self.replace.items()}
        else:
            self.replace[source] = target
        self._fill()

    def action_delete(self) -> None:
        options, selected = self._list(), self._selected()
        if options is None or selected is None:
            return
        if options.id == "terms":
            self.terms.remove(selected)
        else:
            del self.replace[selected]
        self._fill()

    def action_save(self) -> None:
        self.dismiss((self.dictionary, True))

    def action_back(self) -> None:
        self.dismiss((self.dictionary, False))


def _none() -> Option:
    return Option(Text("None", colors.dim), disabled=True)


def _replacement(source: str, target: str, broad: bool) -> Text:
    return Text.assemble(
        (source.ljust(SOURCE_WIDTH), colors.muted),
        ("→ ", colors.dim),
        (target, colors.foreground),
        ("  ⚠ one word" if broad else "", colors.warning),
    )
