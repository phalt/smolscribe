from dataclasses import replace

import pytest

from smolscribe.model import Utterance
from smolscribe.store.fields import FormatError
from smolscribe.store.transcript import encode_transcript, parse_transcript

UTTERANCES = [
    Utterance(
        id="u0001",
        start=14.2,
        end=17.8,
        channel="system",
        text="So for Kraken we need to…",
        raw="So for crack end we need to…",
    ),
    Utterance(id="u0002", start=18.0, end=18.0, channel="mic", text="Yes.", raw="Yes.", speaker="Paul", edited=True),
]


def test_utterances_round_trip():
    assert parse_transcript(encode_transcript(UTTERANCES), "transcript.jsonl") == UTTERANCES


def test_encoding_matches_the_handoff_example():
    line = encode_transcript(UTTERANCES[:1]).decode()
    assert line == (
        '{"id": "u0001", "start": 14.2, "end": 17.8, "channel": "system", "speaker": null, '
        '"text": "So for Kraken we need to…", "raw": "So for crack end we need to…", "edited": false}\n'
    )


def test_an_empty_transcript_round_trips():
    assert parse_transcript(encode_transcript([]), "transcript.jsonl") == []


def test_end_before_start_fails():
    content = encode_transcript([UTTERANCES[0]]).replace(b'"end": 17.8', b'"end": 3.0')
    with pytest.raises(FormatError, match=r"transcript.jsonl:1: 'end' 3.0 is before 'start' 14.2"):
        parse_transcript(content, "transcript.jsonl")


def test_a_cut_last_line_fails_because_the_transcript_is_written_whole():
    content = encode_transcript(UTTERANCES)[:-10]
    with pytest.raises(FormatError, match=r"transcript.jsonl:2: not valid JSON"):
        parse_transcript(content, "transcript.jsonl")


def test_a_missing_edited_flag_fails():
    content = encode_transcript([UTTERANCES[0]]).replace(b', "edited": false', b"")
    with pytest.raises(FormatError, match=r"'edited' is missing"):
        parse_transcript(content, "transcript.jsonl")


def test_a_voice_round_trips_and_a_line_without_one_has_no_voice_key():
    voiced = replace(UTTERANCES[0], voice="B")
    assert parse_transcript(encode_transcript([voiced]), "transcript.jsonl") == [voiced]
    assert encode_transcript([voiced]).decode().endswith('"edited": false, "voice": "B"}\n')
    assert '"voice"' not in encode_transcript(UTTERANCES).decode()
