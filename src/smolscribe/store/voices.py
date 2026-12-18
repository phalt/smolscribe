"""`voices.jsonl`: the parts of the call channel in each voice (D54)."""

import json
from collections.abc import Iterable

from smolscribe.model import VoiceSpan
from smolscribe.store.events import split_lines
from smolscribe.store.fields import Fields, FormatError


def encode_voices(spans: Iterable[VoiceSpan]) -> bytes:
    return b"".join(json.dumps({"start": s.start, "end": s.end, "voice": s.voice}).encode() + b"\n" for s in spans)


def parse_voices(content: bytes, source: str) -> list[VoiceSpan]:
    return [_span(data, where) for data, where in split_lines(content, source)]


def _span(data: object, where: str) -> VoiceSpan:
    fields = Fields(data, where)
    span = VoiceSpan(
        start=fields.number("start", non_negative=True),
        end=fields.number("end", non_negative=True),
        voice=fields.text("voice"),
    )
    fields.done()
    if span.end < span.start:
        raise FormatError(where, f"'end' {span.end} is before 'start' {span.start}")
    return span
