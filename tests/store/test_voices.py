import pytest

from smolscribe.model import VoiceSpan
from smolscribe.store.fields import FormatError
from smolscribe.store.voices import encode_voices, parse_voices

SPANS = [VoiceSpan(1.25, 3.5, "A"), VoiceSpan(4.0, 9.75, "B")]


def test_spans_round_trip():
    content = encode_voices(SPANS)
    assert content.decode().splitlines()[0] == '{"start": 1.25, "end": 3.5, "voice": "A"}'
    assert parse_voices(content, "voices.jsonl") == SPANS


def test_an_end_before_the_start_is_an_error():
    with pytest.raises(FormatError, match="voices.jsonl:1"):
        parse_voices(b'{"start": 4.0, "end": 3.0, "voice": "A"}\n', "voices.jsonl")
