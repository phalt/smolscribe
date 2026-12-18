from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.screen import ModalScreen, Screen
from textual.widgets import Footer, OptionList
from textual.widgets.option_list import Option

from smolscribe.model import Bookmark, Note
from smolscribe.review import Deleted, Labelled, Line
from smolscribe.tui.backend import Editor, Review
from smolscribe.tui.screens import add_words
from smolscribe.tui.screens.dialogs import Confirm, Help, TextPrompt
from smolscribe.tui.screens.review_rows import Done, Entry, flatten, people, place, row, same, who_width
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar

KEYS = [
    ("↑ ↓", "Move between lines"),
    ("enter", "Edit the text of the line (offers new dictionary words)"),
    ("l", "Label the speaker of the line"),
    ("⇧L", "Label the speaker of the line and its neighbours"),
    ("v", "Label the lines of this voice"),
    ("a", "Add a note after the line"),
    ("m", "Move the note to a different line"),
    ("d", "Delete the line, note or bookmark"),
    ("u", "Undo the last label or delete"),
    ("r", "Transcribe again (asks first)"),
    ("w", "Write the note"),
    ("esc", "Leave the session for later"),
    ("⇧?", "Show this help"),
]


@dataclass
class Moving:
    annotation: Note | Bookmark
    after: int


class ReviewScreen(Screen[Done | None]):
    DEFAULT_CSS = """
    ReviewScreen { background: $background; }
    ReviewScreen OptionList, ReviewScreen OptionList:focus {
        height: 1fr; border: none; background: $background; padding: 1 1 0 1; scrollbar-size: 1 1;
    }
    ReviewScreen OptionList > .option-list--option { padding: 0 1; }
    ReviewScreen OptionList > .option-list--option-highlighted,
    ReviewScreen OptionList:focus > .option-list--option-highlighted { background: $primary 15%; text-style: none; }
    ReviewScreen.moving OptionList > .option-list--option-highlighted { background: $primary 35%; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("up", "cursor(-1)", "Move", key_display="↑↓", priority=True),
        Binding("down", "cursor(1)", "Move", show=False, priority=True),
        Binding("enter", "edit", "Edit", priority=True),
        Binding("l", "label", "Label"),
        Binding("L", "label_run", "Label all", key_display="⇧L"),
        Binding("a", "note", "Note"),
        Binding("m", "move_note", "Move"),
        Binding("d", "delete", "Delete"),
        Binding("u", "undo", "Undo"),
        Binding("v", "label_voice", "Voice"),
        Binding("w", "write", "Write"),
        Binding("r", "rerun", "Re-run", show=False),
        Binding("escape", "later", "Later"),
        Binding("question_mark", "help", "Help", key_display="⇧?"),
    ]

    def __init__(self, review: Review, title: str, editor: Editor) -> None:
        super().__init__()
        self.review = review
        self.editor = editor
        self.title_text = title
        self.moving: Moving | None = None
        self.changes: list[Deleted | Labelled] = []
        self.entries: list[Entry] = []
        self.suggestions: dict[str, str] = {}

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Review", Text(self.title_text, colors.muted))
        yield OptionList()
        yield Footer()

    def on_mount(self) -> None:
        self.reload()

    @property
    def options(self) -> OptionList:
        return self.query_one(OptionList)

    def reload(self, focus: Entry | None = None) -> None:
        current = focus or self.current
        self.suggestions = self.review.suggestions()
        self.entries = flatten(self.review.timeline())
        if self.moving is not None:
            self.entries, at = place(self.entries, self.moving.annotation, self.moving.after)
            current = self.entries[at]
        self._draw(current)

    def _draw(self, current: Entry | None) -> None:
        options = self.options
        width = who_width(self.entries, self.suggestions)
        index = options.highlighted or 0
        options.clear_options()
        colours = people(self.entries)
        options.add_options(Option(row(entry, width, self.suggestions, colours)) for entry in self.entries)
        if current is not None:
            index = next((i for i, e in enumerate(self.entries) if same(e, current)), index)
        if self.entries:
            options.highlighted = min(index, len(self.entries) - 1)

    @property
    def current(self) -> Entry | None:
        index = self.options.highlighted
        return None if index is None or index >= len(self.entries) else self.entries[index]

    @property
    def line_at_cursor(self) -> Line | None:
        """On a note, the line before it."""
        index = self.options.highlighted
        if index is None:
            return None
        return next((e for e in reversed(self.entries[: index + 1]) if isinstance(e, Line)), None)

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "undo":
            return bool(self.changes)
        if action == "label_voice":
            line = self.line_at_cursor
            return line is not None and line.utterance.voice is not None
        return True

    def on_option_list_option_highlighted(self, _: OptionList.OptionHighlighted) -> None:
        self.refresh_bindings()

    def action_cursor(self, step: int) -> None:
        if step > 0:
            self.options.action_cursor_down()
        else:
            self.options.action_cursor_up()

    def move_by(self, step: int) -> None:
        assert self.moving is not None
        lines = [e for e in self.entries if isinstance(e, Line)]
        self.moving.after = max(-1, min(len(lines) - 1, self.moving.after + step))
        self.reload()

    def action_edit(self) -> None:
        line = self.current
        if isinstance(line, Line):
            self.app.push_screen(TextPrompt("Text", "", value=line.utterance.text), self._edited)

    def _edited(self, text: str | None) -> None:
        line = self.current
        if text and isinstance(line, Line):
            self.review.edit(line.utterance.id, text)
            self.reload()
            if pairs := add_words.suggestions(self.review, self.editor, line.utterance.text, text):
                self.app.push_screen(add_words.AddWords(pairs), self._add_words)

    def _add_words(self, pairs: list[add_words.Pair] | None) -> None:
        if pairs:
            self.notify(add_words.add(self.review, self.editor, pairs), timeout=4)
            self.reload()

    def action_label(self) -> None:
        if (line := self.line_at_cursor) is not None:
            self._ask_label([line.utterance.id])

    def action_label_run(self) -> None:
        if (line := self.line_at_cursor) is not None:
            self._ask_label(self.review.run(line.utterance.id))

    def action_label_voice(self) -> None:
        line = self.line_at_cursor
        if line is None or line.utterance.voice is None:
            return
        voice = line.utterance.voice
        ids = self.review.voice_lines(voice, line.utterance.speaker)
        self._ask_label(
            ids, f"Voice {voice}, {len(ids)} line{'' if len(ids) == 1 else 's'}", self.suggestions.get(voice, "")
        )

    def _ask_label(self, ids: list[str], label: str | None = None, value: str = "") -> None:
        label = label or ("Speaker" if len(ids) == 1 else f"Speaker for {len(ids)} lines")
        prompt = TextPrompt(label, "Name", self.review.names(), value=value)
        self.app.push_screen(prompt, lambda name: self._labelled(ids, name))

    def _labelled(self, ids: list[str], name: str | None) -> None:
        if name:
            self.changes.append(self.review.label(ids, name))
            self.refresh_bindings()
            self.reload()

    def action_note(self) -> None:
        if (line := self.line_at_cursor) is not None:
            after = line.utterance.id
            self.app.push_screen(TextPrompt("Note", ""), lambda text: self._noted(after, text))

    def _noted(self, after: str, text: str | None) -> None:
        if text:
            self.reload(self.review.add_note(after, text))

    def action_move_note(self) -> None:
        entry = self.current
        if not isinstance(entry, Note | Bookmark):
            self.notify("Put the cursor on a note.", timeout=4)
            return
        line = self.line_at_cursor
        lines = [e for e in self.entries if isinstance(e, Line)]
        self.moving = Moving(entry, -1 if line is None else lines.index(line))
        self.add_class("moving")
        self.query_one(TopBar).set_status(Text("Moving note", colors.accent))
        self.reload()
        self.app.push_screen(MoveNote(self.move_by), self._dropped)

    def _dropped(self, drop: bool | None) -> None:
        moving = self.moving
        assert moving is not None
        self.moving = None
        self.remove_class("moving")
        self.query_one(TopBar).set_status(Text(self.title_text, colors.muted))
        if drop:
            lines = [e for e in self.entries if isinstance(e, Line)]
            after = None if moving.after < 0 else lines[moving.after].utterance.id
            self.reload(self.review.move_note(moving.annotation, after))
        else:
            self.reload(moving.annotation)

    def action_delete(self) -> None:
        entry = self.current
        if isinstance(entry, Line):
            self.changes.append(self.review.delete_line(entry.utterance.id))
        elif isinstance(entry, Note | Bookmark):
            self.changes.append(self.review.delete_note(entry))
        else:
            return
        self.refresh_bindings()
        self.reload()

    def action_undo(self) -> None:
        if not self.changes:
            return
        change = self.changes.pop()
        self.review.undo(change)
        self.refresh_bindings()
        if isinstance(change, Labelled):
            self.reload()
            return
        item = change.item
        self.reload(item if isinstance(item, Note | Bookmark) else Line(item, ""))

    def action_rerun(self) -> None:
        confirm = Confirm("Transcribe again?", "Labels and edits go to transcript.prev.jsonl.", "transcribe", "keep")
        self.app.push_screen(confirm, self._rerun)

    def _rerun(self, yes: bool | None) -> None:
        if yes:
            self.dismiss("rerun")

    def action_write(self) -> None:
        self.dismiss("write")

    def action_later(self) -> None:
        self.dismiss(None)

    def action_help(self) -> None:
        self.app.push_screen(Help("Review keys", KEYS, ""))


class MoveNote(ModalScreen[bool]):
    DEFAULT_CSS = """
    MoveNote { background: transparent; align: center bottom; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("up", "step(-1)", "Move", key_display="↑↓"),
        Binding("down", "step(1)", "Move", show=False),
        Binding("enter", "dismiss(True)", "Drop"),
        Binding("escape", "dismiss(False)", "Cancel"),
    ]

    def __init__(self, step: Callable[[int], None]) -> None:
        super().__init__()
        self.step = step

    def compose(self) -> ComposeResult:
        yield Footer()

    def action_step(self, step: int) -> None:
        self.step(step)
