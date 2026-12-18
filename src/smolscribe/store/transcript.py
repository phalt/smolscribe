"""The process stage writes the whole file on each run, so every line must parse."""

import json
from collections.abc import Iterable

from smolscribe.model import CHANNELS, Utterance
from smolscribe.store.fields import Fields, FormatError


def utterance_to_json(utterance: Utterance) -> dict[str, object]:
    return {
        "id": utterance.id,
        "start": utterance.start,
        "end": utterance.end,
        "channel": utterance.channel,
        "speaker": utterance.speaker,
        "text": utterance.text,
        "raw": utterance.raw,
        "edited": utterance.edited,
    } | ({"voice": utterance.voice} if utterance.voice is not None else {})


def utterance_from_json(data: object, where: str) -> Utterance:
    fields = Fields(data, where)
    utterance = Utterance(
        id=fields.text("id"),
        start=fields.number("start", non_negative=True),
        end=fields.number("end", non_negative=True),
        channel=fields.choice("channel", CHANNELS),
        speaker=fields.opt_text("speaker"),
        text=fields.text("text"),
        raw=fields.text("raw"),
        edited=fields.flag("edited"),
        voice=fields.opt_text("voice"),
    )
    fields.done()
    if utterance.end < utterance.start:
        raise FormatError(where, f"'end' {utterance.end} is before 'start' {utterance.start}")
    return utterance


def encode_transcript(utterances: Iterable[Utterance]) -> bytes:
    return b"".join(json.dumps(utterance_to_json(u), ensure_ascii=False).encode() + b"\n" for u in utterances)


def parse_transcript(content: bytes, source: str) -> list[Utterance]:
    utterances = []
    for number, line in enumerate(content.split(b"\n"), start=1):
        if not line.strip():
            continue
        where = f"{source}:{number}"
        try:
            data = json.loads(line.decode())
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise FormatError(where, f"not valid JSON: {error}") from error
        utterances.append(utterance_from_json(data, where))
    return utterances
