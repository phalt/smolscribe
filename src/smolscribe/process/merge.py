"""Places notes, bookmarks and pauses into the utterance timeline (handoff §7.4, D12)."""

from bisect import bisect_right
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from smolscribe.model import Bookmark, Channel, Event, Note, Pause, SpeakerMark, Utterance

DEFAULT_OTHER_NAME = "Them"


@dataclass(frozen=True)
class Line:
    utterance: Utterance
    speaker: str


@dataclass(frozen=True)
class Paused:
    """`end` is None when the recording stopped during the pause."""

    start: float
    end: float | None


Annotation = Note | Bookmark | Paused
Entry = Line | Annotation


@dataclass(frozen=True)
class Timeline:
    """`before` holds the annotations that come before the first utterance."""

    before: tuple[Annotation, ...]
    entries: tuple[Entry, ...]


def merge(
    utterances: Iterable[Utterance],
    events: Iterable[Event],
    *,
    user_name: str,
    other_name: str = DEFAULT_OTHER_NAME,
) -> Timeline:
    """An annotation at time t goes after the last utterance whose start is at or before t.

    Each utterance gets its own speaker if review set one. If not, it gets the last speaker mark on its channel
    at or before its start. If there is no mark, mic is `user_name` and system is `other_name`.
    """
    ordered = sorted(utterances, key=lambda u: u.start)
    timed = sorted(events, key=lambda e: e.t)
    marks = [e for e in timed if isinstance(e, SpeakerMark)]
    annotations = sorted(
        [e for e in timed if isinstance(e, Note | Bookmark)] + _pair_pauses(timed),
        key=_start,
    )

    starts = [u.start for u in ordered]
    after: dict[int, list[Annotation]] = {}
    for annotation in annotations:
        after.setdefault(bisect_right(starts, _start(annotation)) - 1, []).append(annotation)

    defaults: Mapping[Channel, str] = {"mic": user_name, "system": other_name}
    entries: list[Entry] = []
    for index, utterance in enumerate(ordered):
        entries.append(Line(utterance, _speaker(utterance, marks, defaults)))
        entries.extend(after.get(index, ()))
    return Timeline(before=tuple(after.get(-1, ())), entries=tuple(entries))


def _start(annotation: Annotation) -> float:
    return annotation.start if isinstance(annotation, Paused) else annotation.t


def _pair_pauses(events: list[Event]) -> list[Paused]:
    pauses: list[Paused] = []
    opened: float | None = None
    for event in events:
        if not isinstance(event, Pause):
            continue
        if event.action == "start" and opened is None:
            opened = event.t
        elif event.action == "end" and opened is not None:
            pauses.append(Paused(opened, event.t))
            opened = None
    if opened is not None:
        pauses.append(Paused(opened, None))
    return pauses


def _speaker(utterance: Utterance, marks: list[SpeakerMark], defaults: Mapping[Channel, str]) -> str:
    if utterance.speaker is not None:
        return utterance.speaker
    speaker = defaults[utterance.channel]
    for mark in marks:
        if mark.t > utterance.start:
            break
        if mark.channel == utterance.channel:
            speaker = mark.speaker
    return speaker
