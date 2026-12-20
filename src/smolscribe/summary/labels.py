import json
import re
from collections.abc import Iterable

from smolscribe.model import Labels
from smolscribe.summary.base import Prompt, SummaryError

MAX_TAGS = 5
MAX_TITLE = 80
MAX_KNOWN_TAGS = 200

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "tags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "tags"],
}

INSTRUCTIONS = f"""You name a note about a recorded session. The user gives you the summary of the session.

Answer with JSON that has two keys:
- "title": a short title for the note, 2 to 6 words, in sentence case. Name the main subject. Do not use the date, \
the session type or the word "meeting".
- "tags": 1 to {MAX_TAGS} tags for the subjects of the session. A tag is lowercase, with "-" between words, for \
example "pricing" or "release-plan". Use a known tag when one fits. Make a new tag only when no known tag fits.

Use only facts from the summary."""

# Obsidian allows letters, digits, "_", "-" and "/" in a tag, and a tag must have one character that is not a digit.
_NOT_IN_TAGS = re.compile(r"[^\w/-]+")


def build_labels_prompt(summary: str, *, profile_label: str, title: str | None, known_tags: Iterable[str]) -> Prompt:
    header = [f"Session type: {profile_label}"]
    if title:
        header.append(f"The user named the session: {title}")
    known = list(known_tags)[:MAX_KNOWN_TAGS]
    header.append(f"Known tags: {', '.join(known)}" if known else "Known tags: none yet")
    return Prompt(system=INSTRUCTIONS, user="\n".join(header) + f"\n\nSummary:\n{summary.strip()}\n")


def parse_labels(reply: str) -> Labels:
    try:
        data = json.loads(reply)
    except ValueError as error:
        raise SummaryError(f"The title and tags reply is not JSON: {reply[:200]!r}") from error
    if not isinstance(data, dict):
        raise SummaryError(f"The title and tags reply is not a JSON object: {reply[:200]!r}")
    title = data.get("title")
    tags = data.get("tags")
    return Labels(
        title=clean_title(title) if isinstance(title, str) else None,
        tags=clean_tags(tags if isinstance(tags, list) else []),
    )


def clean_title(title: str) -> str | None:
    text = " ".join(title.split()).strip("\"'`*#. ")
    if len(text) > MAX_TITLE:
        text = text[:MAX_TITLE].rsplit(" ", 1)[0]
    return text or None


def clean_tags(tags: Iterable[object]) -> tuple[str, ...]:
    cleaned: list[str] = []
    for tag in tags:
        if not isinstance(tag, str):
            continue
        text = _NOT_IN_TAGS.sub("-", tag.strip().lstrip("#").casefold()).strip("-/")
        text = re.sub(r"-{2,}", "-", text)
        if text and not text.isdigit() and text not in cleaned:
            cleaned.append(text)
    return tuple(cleaned[:MAX_TAGS])


def known_tags(labels: Iterable[Labels]) -> list[str]:
    counts: dict[str, int] = {}
    for found in labels:
        for tag in found.tags:
            counts[tag] = counts.get(tag, 0) + 1
    return sorted(counts, key=lambda tag: (-counts[tag], tag))
