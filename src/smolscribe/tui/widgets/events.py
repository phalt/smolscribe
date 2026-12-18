"""The main panel of the recording screen: live lines and session events at their session times (D24)."""

import bisect
from dataclasses import dataclass

from rich.console import RenderableType
from rich.table import Table
from rich.text import Text
from textual.containers import VerticalScroll
from textual.widgets import Static

from smolscribe.model import Bookmark, Channel, Event, LiveLine, Mute, Note, Pause, SpeakerMark
from smolscribe.tui.theme import clock, colors, person

SYSTEM_SPEAKER = "Them"


@dataclass(frozen=True)
class Row:
    t: float
    who: Text
    text: Text


class Timeline(VerticalScroll):
    DEFAULT_CSS = """
    Timeline { background: $background; scrollbar-size: 1 1; }
    Timeline > Static { width: 1fr; padding-bottom: 2; }
    """

    def __init__(self, user_name: str, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self.can_focus = False
        self.user_name = user_name
        self._rows: list[Row] = []
        self._drafts: dict[Channel, str] = {}
        self._marks: list[SpeakerMark] = []
        self._body = Static()

    def compose(self):
        yield self._body

    def add_line(self, line: LiveLine) -> None:
        speaker = self._speaker(line.channel, line.start)
        colour = colors.accent if line.channel == "mic" else self._colour(speaker)
        who = Text(speaker, style=f"bold {colour}")
        self._insert(Row(line.start, who, Text(line.text, style=colors.foreground)))

    def add_event(self, event: Event) -> None:
        match event:
            case Note(t=t, text=text):
                row = Row(t, Text("✎ note", style=f"bold {colors.accent}"), Text(text, style=colors.accent))
            case Bookmark(t=t, label=label):
                row = Row(t, Text("★ mark", style=f"bold {colors.bookmark}"), Text(label, style=colors.bookmark))
            case SpeakerMark(t=t, speaker=speaker):
                bisect.insort(self._marks, event, key=lambda mark: mark.t)
                colour = self._colour(speaker)
                row = Row(t, Text("◆ voice", style=f"bold {colour}"), Text(speaker, colour))
            case Pause(t=t, action="start"):
                row = Row(t, Text("‖ pause", style=colors.dim), Text("Paused", colors.dim))
            case Pause(t=t):
                row = Row(t, Text("▶ resume", style=colors.dim), Text("Resumed", colors.dim))
            case Mute(t=t, action="start"):
                row = Row(t, Text("✕ mic", style=colors.dim), Text("Mic muted", colors.dim))
            case Mute(t=t):
                row = Row(t, Text("● mic", style=colors.dim), Text("Mic on", colors.dim))
        self._insert(row)

    def set_drafts(self, drafts: dict[Channel, str]) -> None:
        if drafts != self._drafts:
            self._drafts = dict(drafts)
            self._refresh()

    def _colour(self, speaker: str) -> str:
        """A colour per speaker, in the order of their first speaker mark."""
        if speaker == SYSTEM_SPEAKER:
            return colors.muted
        names = list(dict.fromkeys(mark.speaker for mark in self._marks))
        return person(names.index(speaker)) if speaker in names else colors.speaker

    def _speaker(self, channel: Channel, t: float) -> str:
        if channel == "mic":
            return self.user_name
        before = [mark for mark in self._marks if mark.t <= t]
        return before[-1].speaker if before else SYSTEM_SPEAKER

    def _insert(self, row: Row) -> None:
        bisect.insort(self._rows, row, key=lambda r: r.t)
        self._refresh()

    def _refresh(self) -> None:
        at_end = self.scroll_y >= self.max_scroll_y - 1
        self._body.update(self.content())
        if at_end:
            self.call_after_refresh(self.scroll_end, animate=False)

    def content(self) -> RenderableType:
        if not self._rows and not any(self._drafts.values()):
            return Text("Nothing yet. Speak, or press n to add a note.", style=colors.dim)
        table = Table.grid(padding=(0, 2))
        table.add_column(no_wrap=True)
        table.add_column(no_wrap=True)
        table.add_column(ratio=1)
        for row in self._rows:
            table.add_row(Text(clock(row.t), style=colors.dim), row.who, row.text)
        for channel, words in self._drafts.items():
            if words:
                who = Text(self._speaker(channel, float("inf")), style=colors.dim)
                table.add_row(Text("", style=colors.dim), who, Text(f"{words} …", style=f"italic {colors.dim}"))
        return table
