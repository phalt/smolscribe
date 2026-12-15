"""The recorder appends and flushes one line per event, so a crash can cut the last line short."""

import json

from smolscribe.model import CHANNELS, PAUSE_ACTIONS, Bookmark, Event, Mute, Note, Pause, SpeakerMark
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
        case Mute(t, action):
            return {"t": t, "type": "mute", "action": action}


def event_from_json(data: object, where: str) -> Event:
    fields = Fields(data, where)
    t = fields.number("t", non_negative=True)
    event: Event
    match fields.choice("type", ("note", "bookmark", "speaker_mark", "pause", "mute")):
        case "note":
            event = Note(t=t, text=fields.text("text"))
        case "bookmark":
            event = Bookmark(t=t, label=fields.text("label"))
        case "speaker_mark":
            event = SpeakerMark(t=t, speaker=fields.text("speaker"), channel=fields.choice("channel", CHANNELS))
        case "pause":
            event = Pause(t=t, action=fields.choice("action", PAUSE_ACTIONS))
        case "mute":
            event = Mute(t=t, action=fields.choice("action", PAUSE_ACTIONS))
    fields.done()
    return event


def encode_event(event: Event) -> bytes:
    return json.dumps(event_to_json(event), ensure_ascii=False).encode() + b"\n"


def parse_events(content: bytes, source: str) -> list[Event]:
    return [event_from_json(data, where) for data, where in split_lines(content, source)]


def split_lines(content: bytes, source: str) -> list[tuple[object, str]]:
    """The JSON of each line of an append-and-flush log, with its place for errors."""
    lines = content.split(b"\n")
    # A complete log ends with a newline, so the last piece is empty. Any other last piece is a line that
    # the writer did not finish. Keep it if it decodes. Drop it if it does not.
    last = lines.pop()
    found = [(_decode(line, f"{source}:{n}"), f"{source}:{n}") for n, line in enumerate(lines, start=1) if line.strip()]
    if last.strip():
        try:
            found.append((json.loads(last.decode()), f"{source}:{len(lines) + 1}"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass
    return found


def _decode(line: bytes, where: str) -> object:
    try:
        return json.loads(line.decode())
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise FormatError(where, f"not valid JSON: {error}") from error
