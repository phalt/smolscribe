"""`events.jsonl`: the live event log, one JSON object per line.

The recorder appends one line per event and flushes it, so a crash can cut the last line short.
`parse_events` skips a cut-short last line and loads every line before it.
"""

import json

from smolscribe.model import CHANNELS, PAUSE_ACTIONS, Bookmark, Event, Note, Pause, SpeakerMark
from smolscribe.store.fields import Fields, FormatError


def event_to_json(event: Event) -> dict[str, object]:
    match event:
        case Note(t, text):
            return {"t": t, "type": "note", "text": text}
        case Bookmark(t, label):
            return {"t": t, "type": "bookmark", "label": label}
        case SpeakerMark(t, speaker, channel):
            return {"t": t, "type": "speaker_mark", "speaker": speaker, "channel": channel}
        case Pause(t, action):
            return {"t": t, "type": "pause", "action": action}


def event_from_json(data: object, where: str) -> Event:
    fields = Fields(data, where)
    t = fields.number("t", non_negative=True)
    event: Event
    match fields.choice("type", ("note", "bookmark", "speaker_mark", "pause")):
        case "note":
            event = Note(t=t, text=fields.text("text"))
        case "bookmark":
            event = Bookmark(t=t, label=fields.text("label"))
        case "speaker_mark":
            event = SpeakerMark(t=t, speaker=fields.text("speaker"), channel=fields.choice("channel", CHANNELS))
        case "pause":
            event = Pause(t=t, action=fields.choice("action", PAUSE_ACTIONS))
    fields.done()
    return event


def encode_event(event: Event) -> bytes:
    """One complete line, newline included, ready to append."""
    return json.dumps(event_to_json(event), ensure_ascii=False).encode() + b"\n"


def parse_events(content: bytes, source: str) -> list[Event]:
    """Parse a whole log. Blank lines are skipped. Only the last line may be cut short."""
    lines = content.split(b"\n")
    # A complete log ends with a newline, so the last piece is empty. Anything else is a line the writer
    # did not finish: keep it if it still decodes, else drop it.
    last = lines.pop()
    events = [_parse_line(line, f"{source}:{number}") for number, line in enumerate(lines, start=1) if line.strip()]
    if last.strip():
        try:
            data = json.loads(last.decode())
        except (UnicodeDecodeError, json.JSONDecodeError):
            return events
        events.append(event_from_json(data, f"{source}:{len(lines) + 1}"))
    return events


def _parse_line(line: bytes, where: str) -> Event:
    try:
        data = json.loads(line.decode())
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise FormatError(where, f"not valid JSON: {error}") from error
    return event_from_json(data, where)
