from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import ClassVar, Literal

from rich.table import Table
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.screen import ModalScreen, Screen
from textual.widgets import Footer, OptionList
from textual.widgets.option_list import Option

from smolscribe.model import Bookmark, Note
from smolscribe.review import Deleted, Line, Paused, Timeline
from smolscribe.tui.backend import Editor, Review
from smolscribe.tui.screens import add_words
from smolscribe.tui.screens.dialogs import Confirm, Help, TextPrompt
from smolscribe.tui.theme import clock, colors
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.widgets.events import SYSTEM_SPEAKER

Done = Literal["write", "rerun"]
Entry = Line | Note | Bookmark | Paused
WHO_MIN = 7
WHO_MAX = 16

KEYS = [
    ("↑ ↓", "Move between lines"),
    ("enter", "Edit the text of the line (offers new dictionary words)"),
    ("l", "Label the speaker of the line"),
    ("⇧L", "Label the speaker of the line and its neighbours"),
    ("a", "Add a note after the line"),
    ("m", "Move the note to a different line"),
    ("d", "Delete the line, note or bookmark"),
    ("u", "Undo the last delete"),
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
        self.deleted: list[Deleted] = []
        self.entries: list[Entry] = []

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
        timeline = self.review.timeline()
        self.entries = _flatten(timeline)
        if self.moving is not None:
            self.entries, at = _place(self.entries, self.moving)
            current = self.entries[at]
        self._draw(current)

    def _draw(self, current: Entry | None) -> None:
        options = self.options
        width = _who_width(self.entries)
        index = options.highlighted or 0
        options.clear_options()
        options.add_options(Option(_row(entry, width)) for entry in self.entries)
        if current is not None:
            index = next((i for i, e in enumerate(self.entries) if _same(e, current)), index)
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
        return action != "undo" or bool(self.deleted)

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

    def _ask_label(self, ids: list[str]) -> None:
        label = "Speaker" if len(ids) == 1 else f"Speaker for {len(ids)} lines"
        prompt = TextPrompt(label, "Name", self.review.names())
        self.app.push_screen(prompt, lambda name: self._labelled(ids, name))

    def _labelled(self, ids: list[str], name: str | None) -> None:
        if name:
            self.review.label(ids, name)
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
            self.deleted.append(self.review.delete_line(entry.utterance.id))
        elif isinstance(entry, Note | Bookmark):
            self.deleted.append(self.review.delete_note(entry))
        else:
            return
        self.refresh_bindings()
        self.reload()

    def action_undo(self) -> None:
        if not self.deleted:
            return
        deleted = self.deleted.pop()
        self.review.undo(deleted)
        self.refresh_bindings()
        item = deleted.item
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


def _flatten(timeline: Timeline) -> list[Entry]:
    return [*timeline.before, *timeline.entries]


def _place(entries: list[Entry], moving: Moving) -> tuple[list[Entry], int]:
    rest = list(entries)
    rest.remove(moving.annotation)
    if moving.after < 0:
        return [replace(moving.annotation, t=0.0), *rest], 0
    line = [e for e in rest if isinstance(e, Line)][moving.after]
    at = rest.index(line) + 1
    return [*rest[:at], replace(moving.annotation, t=line.utterance.start), *rest[at:]], at


def _same(a: Entry, b: Entry) -> bool:
    if isinstance(a, Line) and isinstance(b, Line):
        return a.utterance.id == b.utterance.id
    return a == b


def _who_width(entries: list[Entry]) -> int:
    names = [len(e.speaker) for e in entries if isinstance(e, Line)]
    return max(WHO_MIN, min(WHO_MAX, max(names, default=0)))


def _row(entry: Entry, width: int) -> Table:
    table = Table.grid(padding=(0, 2))
    table.add_column(width=8, no_wrap=True)
    table.add_column(width=width, no_wrap=True)
    table.add_column(ratio=1)
    match entry:
        case Line(utterance=u, speaker=speaker):
            text = Text(u.text, colors.foreground)
            if u.edited:
                text.append("  edited", colors.dim)
            table.add_row(Text(clock(u.start), colors.dim), Text(speaker, f"bold {_colour(entry)}"), text)
        case Note(t=t, text=text):
            table.add_row(
                Text(clock(t), colors.dim), Text("✎ note", f"bold {colors.accent}"), Text(text, colors.accent)
            )
        case Bookmark(t=t, label=label):
            table.add_row(
                Text(clock(t), colors.dim), Text("★ mark", f"bold {colors.bookmark}"), Text(label, colors.bookmark)
            )
        case Paused(start=start):
            table.add_row(Text(clock(start), colors.dim), Text("‖ pause", colors.dim), Text("Paused", colors.dim))
    return table


def _colour(line: Line) -> str:
    if line.utterance.channel == "mic":
        return colors.accent
    return colors.muted if line.speaker == SYSTEM_SPEAKER else colors.speaker
