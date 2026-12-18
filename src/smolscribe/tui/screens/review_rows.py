from dataclasses import replace
from typing import Literal

from rich.table import Table
from rich.text import Text

from smolscribe.model import Bookmark, Note
from smolscribe.review import Line, Paused, Timeline
from smolscribe.tui.theme import clock, colors, person
from smolscribe.tui.widgets.events import SYSTEM_SPEAKER

Entry = Line | Note | Bookmark | Paused
Done = Literal["write", "rerun"]
WHO_MIN = 7
WHO_MAX = 16


def flatten(timeline: Timeline) -> list[Entry]:
    return [*timeline.before, *timeline.entries]


def place(entries: list[Entry], note: Note | Bookmark, after: int) -> tuple[list[Entry], int]:
    rest = list(entries)
    rest.remove(note)
    if after < 0:
        return [replace(note, t=0.0), *rest], 0
    line = [e for e in rest if isinstance(e, Line)][after]
    at = rest.index(line) + 1
    return [*rest[:at], replace(note, t=line.utterance.start), *rest[at:]], at


def same(a: Entry, b: Entry) -> bool:
    if isinstance(a, Line) and isinstance(b, Line):
        return a.utterance.id == b.utterance.id
    return a == b


def who(line: Line, suggestions: dict[str, str]) -> str:
    """An unlabelled call line with a voice shows the voice, and its suggested name when it has one (D54):
    "A · Jeremy?", or "C".
    """
    voice = line.utterance.voice
    if voice is None or line.utterance.speaker is not None:
        return line.speaker
    suggested = suggestions.get(voice)
    return f"{voice} · {suggested}?" if suggested else voice


def who_width(entries: list[Entry], suggestions: dict[str, str]) -> int:
    names = [len(who(e, suggestions)) for e in entries if isinstance(e, Line)]
    return max(WHO_MIN, min(WHO_MAX, max(names, default=0)))


def people(entries: list[Entry]) -> dict[tuple[str, str], str]:
    """A colour per name and per unlabelled voice, in the order that they first speak."""
    keys = dict.fromkeys(key for e in entries if isinstance(e, Line) and (key := _person(e)) is not None)
    return {key: person(i) for i, key in enumerate(keys)}


def _person(line: Line) -> tuple[str, str] | None:
    u = line.utterance
    if u.channel == "mic":
        return None
    if u.speaker is None and u.voice is not None:
        return ("voice", u.voice)
    return None if line.speaker == SYSTEM_SPEAKER else ("name", line.speaker)


def row(entry: Entry, width: int, suggestions: dict[str, str], colours: dict[tuple[str, str], str]) -> Table:
    table = Table.grid(padding=(0, 2))
    table.add_column(width=8, no_wrap=True)
    table.add_column(width=width, no_wrap=True)
    table.add_column(ratio=1)
    match entry:
        case Line(utterance=u):
            text = Text(u.text, colors.foreground)
            if u.edited:
                text.append("  edited", colors.dim)
            name = Text(who(entry, suggestions), _style(entry, colours))
            table.add_row(Text(clock(u.start), colors.dim), name, text)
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


def _style(line: Line, colours: dict[tuple[str, str], str]) -> str:
    """A label is bold. A voice without a label is not, because its name is only a guess."""
    if line.utterance.channel == "mic":
        return f"bold {colors.accent}"
    key = _person(line)
    if key is None:
        return f"bold {colors.muted}"
    return colours[key] if key[0] == "voice" else f"bold {colours[key]}"
