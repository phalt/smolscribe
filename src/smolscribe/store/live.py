"""`live.jsonl`: the live text preview (D24). No stage reads it. It is kept so the text up to a crash survives."""

import json

from smolscribe.model import CHANNELS, LiveLine
from smolscribe.store.events import split_lines
from smolscribe.store.fields import Fields, FormatError


def encode_line(line: LiveLine) -> bytes:
    data = {"channel": line.channel, "start": line.start, "end": line.end, "text": line.text}
    return json.dumps(data, ensure_ascii=False).encode() + b"\n"


def parse_live(content: bytes, source: str) -> list[LiveLine]:
    return [_line(data, where) for data, where in split_lines(content, source)]


def _line(data: object, where: str) -> LiveLine:
    fields = Fields(data, where)
    line = LiveLine(
        channel=fields.choice("channel", CHANNELS),
        start=fields.number("start", non_negative=True),
        end=fields.number("end", non_negative=True),
        text=fields.text("text"),
    )
    fields.done()
    if line.end < line.start:
        raise FormatError(where, f"'end' {line.end} is before 'start' {line.start}")
    return line
