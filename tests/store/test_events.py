import json

import pytest

from smolscribe.model import Bookmark, Mute, Note, Pause, SpeakerMark
from smolscribe.store.events import encode_event, parse_events
from smolscribe.store.fields import FormatError

EVENTS = [
    Note(t=14.32, text="Check quarterly targets"),
    Bookmark(t=52.1, label="Decision on pricing"),
    SpeakerMark(t=96.0, speaker="Sam", channel="system"),
    Pause(t=310.55, action="start"),
    Pause(t=330.9, action="end"),
    Mute(t=340.0, action="start"),
    Mute(t=352.5, action="end"),
    Note(t=331.0, text="Café ☕ — naïve"),
]


def log(*events: object) -> bytes:
    return b"".join(json.dumps(e).encode() + b"\n" for e in events)


def test_every_event_type_round_trips():
    content = b"".join(encode_event(e) for e in EVENTS)
    assert parse_events(content, "events.jsonl") == EVENTS


def test_encoding_matches_the_handoff_example():
    line = encode_event(SpeakerMark(t=96.0, speaker="Sam", channel="system"))
    assert line == b'{"t": 96.0, "type": "speaker_mark", "speaker": "Sam", "channel": "system"}\n'


def test_integer_times_load_as_floats():
    [event] = parse_events(log({"t": 3, "type": "note", "text": "x"}), "events.jsonl")
    assert event == Note(t=3.0, text="x")
    assert isinstance(event.t, float)


def test_a_log_cut_at_any_byte_loads_every_complete_event_before_the_cut():
    content = b"".join(encode_event(e) for e in EVENTS)
    ends = [i + 1 for i, byte in enumerate(content) if byte == ord("\n")]
    for cut in range(len(content) + 1):
        complete = sum(1 for end in ends if end <= cut)
        loaded = parse_events(content[:cut], "events.jsonl")
        # A cut that drops only the final newline still leaves a whole event, which loads.
        assert loaded in (EVENTS[:complete], EVENTS[: complete + 1]), cut
        assert len(loaded) >= complete


def test_a_cut_inside_a_multibyte_character_is_skipped():
    content = encode_event(Note(t=1.0, text="ok")) + encode_event(Note(t=2.0, text="☕"))
    cut = content.index("☕".encode()) + 1
    assert parse_events(content[:cut], "events.jsonl") == [Note(t=1.0, text="ok")]


def test_blank_lines_are_skipped():
    content = b"\n" + encode_event(EVENTS[0]) + b"  \n" + encode_event(EVENTS[1])
    assert parse_events(content, "events.jsonl") == EVENTS[:2]


def test_a_broken_line_before_the_last_fails_with_its_line_number():
    content = encode_event(EVENTS[0]) + b'{"t": 1.0, "ty\n' + encode_event(EVENTS[1])
    with pytest.raises(FormatError, match=r"events.jsonl:2: not valid JSON"):
        parse_events(content, "events.jsonl")


@pytest.mark.parametrize(
    ("event", "message"),
    [
        ({"t": 1.0, "type": "shout", "text": "x"}, r"'type' must be one of note, bookmark, speaker_mark, pause"),
        ({"t": 1.0, "type": "note"}, r"'text' is missing"),
        ({"type": "note", "text": "x"}, r"'t' is missing"),
        ({"t": True, "type": "note", "text": "x"}, r"'t' must be a number, got bool"),
        ({"t": "1.0", "type": "note", "text": "x"}, r"'t' must be a number, got str"),
        ({"t": -0.5, "type": "note", "text": "x"}, r"'t' must not be negative"),
        ({"t": 1.0, "type": "note", "text": "x", "colour": "red"}, r"unknown keys: colour"),
        ({"t": 1.0, "type": "speaker_mark", "speaker": "Sam", "channel": "left"}, r"'channel' must be one of mic"),
        ({"t": 1.0, "type": "pause", "action": "stop"}, r"'action' must be one of start, end"),
        ([1, 2], r"expected a table or object, got list"),
    ],
)
def test_a_wrong_event_fails_with_the_reason(event: object, message: str):
    with pytest.raises(FormatError, match=message):
        parse_events(log(event), "events.jsonl")


def test_a_non_finite_time_fails():
    with pytest.raises(FormatError, match=r"'t' must be a finite number"):
        parse_events(b'{"t": NaN, "type": "note", "text": "x"}\n', "events.jsonl")
