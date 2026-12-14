"""Notes and bookmarks after review (D27)."""

from collections.abc import Iterable

from smolscribe.model import Bookmark, Note
from smolscribe.store.events import encode_event, event_from_json, split_lines
from smolscribe.store.fields import FormatError

Annotation = Note | Bookmark


def encode_annotations(annotations: Iterable[Annotation]) -> bytes:
    return b"".join(encode_event(annotation) for annotation in annotations)


def parse_annotations(content: bytes, source: str) -> list[Annotation]:
    if content and not content.endswith(b"\n"):
        line = content.count(b"\n") + 1
        raise FormatError(f"{source}:{line}", "the last line has no newline")
    found: list[Annotation] = []
    for data, where in split_lines(content, source):
        event = event_from_json(data, where)
        if not isinstance(event, Note | Bookmark):
            raise FormatError(where, "only a note or a bookmark can be here")
        found.append(event)
    return found
