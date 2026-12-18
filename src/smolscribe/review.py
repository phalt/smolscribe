"""The review stage (P12, D27, D48, D54). Labels, text edits and deleted lines go to `transcript.jsonl`. Added, moved
and deleted notes go to `annotations.jsonl`. `events.jsonl` never changes.
"""

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, replace

from smolscribe.asr.dictionary import Dictionary, suggest
from smolscribe.model import Bookmark, Note, Utterance
from smolscribe.process.merge import Line, Paused, Timeline, merge
from smolscribe.process.voices import suggestions
from smolscribe.recording import recent_speakers, session_speakers
from smolscribe.store.session import Session

__all__ = ["Deleted", "Labelled", "Line", "Paused", "Review", "Timeline"]

Annotation = Note | Bookmark


@dataclass(frozen=True)
class Deleted:
    """A deleted utterance or note, and its place in its file, so that `Review.undo` can put it back."""

    item: Utterance | Annotation
    index: int


@dataclass(frozen=True)
class Labelled:
    """The speakers of the lines before a label, so that `Review.undo` can put them back."""

    before: dict[str, str | None]


def with_text(utterance: Utterance, text: str) -> Utterance:
    return utterance if utterance.text == text else replace(utterance, text=text)


class Review:
    """Every call reads the session files again."""

    def __init__(self, session: Session, user_name: str) -> None:
        self.session = session
        self.user_name = user_name

    def timeline(self) -> Timeline:
        return merge(self.session.read_transcript(), self.session.read_timeline_events(), user_name=self.user_name)

    def names(self) -> list[str]:
        """Names for the label prompt: this session first, then past sessions, without case duplicates."""
        found: dict[str, str] = {}
        here = [*session_speakers(self.session), self.user_name]
        for name in here + recent_speakers(self.session.path.parent):
            found.setdefault(name.casefold(), name)
        return list(found.values())

    def label(self, ids: Collection[str], speaker: str) -> Labelled:
        wanted = set(ids)
        before = {u.id: u.speaker for u in self.session.read_transcript() if u.id in wanted}
        self._change(ids, lambda u: replace(u, speaker=speaker))
        return Labelled(before)

    def suggestions(self) -> dict[str, str]:
        """A suggested name per voice (D54). A suggestion is never a label."""
        return suggestions(self.session.read_transcript(), self.session.read_events())

    def voice_lines(self, voice: str, speaker: str | None) -> list[str]:
        """Matches `speaker` too, so a voice label keeps other labels."""
        return [u.id for u in self.session.read_transcript() if u.voice == voice and u.speaker == speaker]

    def edit(self, id: str, text: str) -> None:
        self._change([id], lambda u: u if u.text == text else replace(u, text=text, edited=True))

    def suggest(self, old: str, new: str, replace: Mapping[str, str]) -> list[tuple[str, str]]:
        """Dictionary replacements that an edit implies, without the ones in `replace` (D55)."""
        return suggest(old, new, Dictionary(replace=replace))

    def fix(self, replace: Mapping[str, str]) -> int:
        """Applies new replacements to the lines that have no hand edit. Gives the number of changed lines."""
        dictionary = Dictionary(replace=replace)
        utterances = self.session.read_transcript()
        fixed = [u if u.edited else with_text(u, dictionary.apply_text(u.text)) for u in utterances]
        self.session.write_transcript(fixed)
        return sum(a is not b for a, b in zip(utterances, fixed, strict=True))

    def run(self, id: str) -> list[str]:
        """The utterance and its neighbours on the same channel with the same speaker. Lines of the other channel
        between them do not end the run.
        """
        lines = [e for e in self.timeline().entries if isinstance(e, Line)]
        index = next(i for i, line in enumerate(lines) if line.utterance.id == id)
        own = lines[index]
        same = [line for line in lines if line.utterance.channel == own.utterance.channel]
        at = same.index(own)
        first = at
        while first > 0 and same[first - 1].speaker == own.speaker:
            first -= 1
        last = at
        while last < len(same) - 1 and same[last + 1].speaker == own.speaker:
            last += 1
        return [line.utterance.id for line in same[first : last + 1]]

    def add_note(self, after: str, text: str) -> Note:
        note = Note(self._utterance(after).start, text)
        self.session.write_annotations([*self.session.read_annotations(), note])
        return note

    def move_note(self, annotation: Annotation, after: str | None) -> Annotation:
        """Moves the note to after the utterance `after`, or to before the first utterance when `after` is None."""
        t = 0.0 if after is None else self._utterance(after).start
        moved = replace(annotation, t=t)
        annotations = self.session.read_annotations()
        annotations[annotations.index(annotation)] = moved
        self.session.write_annotations(annotations)
        return moved

    def delete_line(self, id: str) -> Deleted:
        utterances = self.session.read_transcript()
        index = next(i for i, u in enumerate(utterances) if u.id == id)
        deleted = Deleted(utterances.pop(index), index)
        self.session.write_transcript(utterances)
        return deleted

    def delete_note(self, annotation: Annotation) -> Deleted:
        annotations = self.session.read_annotations()
        index = annotations.index(annotation)
        deleted = Deleted(annotations.pop(index), index)
        self.session.write_annotations(annotations)
        return deleted

    def undo(self, change: Deleted | Labelled) -> None:
        if isinstance(change, Labelled):
            self._change(change.before, lambda u: replace(u, speaker=change.before[u.id]))
            return
        deleted = change
        if isinstance(deleted.item, Utterance):
            utterances = self.session.read_transcript()
            utterances.insert(deleted.index, deleted.item)
            self.session.write_transcript(utterances)
        else:
            annotations = self.session.read_annotations()
            annotations.insert(deleted.index, deleted.item)
            self.session.write_annotations(annotations)

    def _utterance(self, id: str) -> Utterance:
        return next(u for u in self.session.read_transcript() if u.id == id)

    def _change(self, ids: Collection[str], change: Callable[[Utterance], Utterance]) -> None:
        wanted = set(ids)
        utterances = self.session.read_transcript()
        self.session.write_transcript([change(u) if u.id in wanted else u for u in utterances])
