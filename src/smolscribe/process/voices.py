"""Voices on the call channel (D54): the voice split, a voice per call line, and a suggested name per voice.

The voice split writes `voices.jsonl`. `assign_voices` reads it and puts a voice letter on each call line in
`transcript.jsonl`, so a new transcript gets its voices again without a new split. Suggestions come from the files
each time, and never go into the note: only a label that the user gives does.
"""

import re
import string
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import replace

from smolscribe.asr.audio import load_16k
from smolscribe.asr.base import Splitter, VoicePart
from smolscribe.model import Event, SpeakerMark, Utterance, VoiceSpan
from smolscribe.store.session import Session

DIGITS = 3
MARK_LEAD_S = 1.0
MARK_REACH_S = 15.0
"""A speaker mark names the first call line that starts from MARK_LEAD_S before it to MARK_REACH_S after it. The
lead allows for a mark that the user types just after the voice starts.
"""
GROUP_NAMES = {"all", "everyone", "them", "others", "room"}
"""Speaker marks that name more than one person."""
INTRODUCTION = re.compile(r"\b(?:I'm|I am|[Mm]y name is|[Mm]y name's|[Tt]his is)\s+([A-Z][a-z]+)\b")


def update_voices(
    session: Session, open_splitter: Callable[[], Splitter] | None, progress: Callable[[float], None] | None = None
) -> bool:
    """After a new transcript: the voices from `voices.jsonl` when it exists, else a new split when `open_splitter`
    is given. Returns True when the call lines have voices.
    """
    if not session.system_wav.is_file() and not session.voices_path.is_file():
        return False
    if session.voices_path.is_file():
        assign_voices(session)
    elif open_splitter is not None and not one_person(session.read_events()):
        split_voices(session, open_splitter(), progress)
    else:
        return False
    if progress is not None:
        progress(1.0)
    return True


def split_voices(session: Session, splitter: Splitter, progress: Callable[[float], None] | None = None) -> None:
    """The count of people in the speaker marks, when there are any, sets the count of voices."""
    if not session.system_wav.is_file():
        return
    capture = session.read_meta().capture
    offset = (capture.system_offset_s if capture else None) or 0.0
    parts = splitter.split(load_16k(session.system_wav), people(session.read_events()), progress)
    session.write_voices(spans(parts, offset))
    assign_voices(session)


def assign_voices(session: Session) -> None:
    found = session.read_voices()
    if found is not None:
        session.write_transcript(with_voices(session.read_transcript(), found))


def people(events: Iterable[Event]) -> int | None:
    names = {e.speaker.casefold() for e in events if isinstance(e, SpeakerMark) and e.channel == "system"}
    return len(names - GROUP_NAMES) or None


def one_person(events: Iterable[Event]) -> bool:
    """The speaker marks name one person, so the call has one voice and the split has nothing to do."""
    return people(events) == 1


def spans(parts: Iterable[VoicePart], offset: float) -> list[VoiceSpan]:
    """Voice letters in the order of first speech: A, B, C."""
    letters: dict[int, str] = {}
    found = []
    for part in sorted(parts, key=lambda p: p.start):
        letter = letters.setdefault(part.voice, _letter(len(letters)))
        found.append(VoiceSpan(round(offset + part.start, DIGITS), round(offset + part.end, DIGITS), letter))
    return found


def with_voices(utterances: Iterable[Utterance], found: list[VoiceSpan]) -> list[Utterance]:
    return [replace(u, voice=_most_overlap(u, found) if u.channel == "system" else None) for u in utterances]


def suggestions(utterances: list[Utterance], events: Iterable[Event]) -> dict[str, str]:
    """A name per voice, from the speaker marks and from "I'm Henry". A mark votes for the voice of the first call
    line near it. Each voice takes the name with the most votes.
    """
    calls = [u for u in utterances if u.channel == "system" and u.voice is not None]
    votes: dict[str, Counter[str]] = {}
    for mark in events:
        if not isinstance(mark, SpeakerMark) or mark.channel != "system" or mark.speaker.casefold() in GROUP_NAMES:
            continue
        line = next((u for u in calls if mark.t - MARK_LEAD_S <= u.start <= mark.t + MARK_REACH_S), None)
        if line is not None and line.voice is not None:
            votes.setdefault(line.voice, Counter())[mark.speaker] += 1
    for line in calls:
        assert line.voice is not None
        for match in INTRODUCTION.finditer(line.text):
            votes.setdefault(line.voice, Counter())[match.group(1)] += 1
    return {voice: counter.most_common(1)[0][0] for voice, counter in sorted(votes.items())}


def _most_overlap(utterance: Utterance, found: list[VoiceSpan]) -> str | None:
    overlap: dict[str, float] = {}
    for span in found:
        seconds = min(utterance.end, span.end) - max(utterance.start, span.start)
        if seconds > 0:
            overlap[span.voice] = overlap.get(span.voice, 0.0) + seconds
    return max(overlap, key=overlap.__getitem__) if overlap else None


def _letter(index: int) -> str:
    """A to Z, then AA, AB."""
    letters = string.ascii_uppercase
    return letters[index] if index < len(letters) else _letter(index // len(letters) - 1) + letters[index % 26]
