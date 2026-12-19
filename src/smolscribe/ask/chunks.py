"""Splits a vault note into short chunks for the Ask index (D57). A chunk never crosses a heading."""

import re
from dataclasses import dataclass

MAX_CHARS = 900
"""About 10 transcript lines. Short chunks find one decision, and six of them fit a small context."""

_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_BLOCK_ID = re.compile(r"\^([A-Za-z0-9-]+)\s*$", re.MULTILINE)
_CLOCK = re.compile(r"`(\d{1,2}:\d{2}(?::\d{2})?)`")
_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})\b")
_FRONT_KEY = re.compile(r"^(title|date):\s*(.*)$")


@dataclass(frozen=True)
class Chunk:
    path: str
    title: str
    date: str
    """From the front matter, or from a heading that starts with a date, as in a running note."""
    heading: str
    """The headings above the chunk, joined with ` › `. A running note's session heading comes first."""
    anchor: str
    """`^block-id` of the first block in the chunk, else the heading. Empty for text before the first heading."""
    clock: str
    """The first transcript clock in the chunk, for example `00:14`, or empty."""
    text: str


def split_note(path: str, content: str) -> list[Chunk]:
    front, body = _title_and_date(content)
    title = front.get("title") or path.rsplit("/", 1)[-1].removesuffix(".md")
    date = front.get("date", "")
    chunks: list[Chunk] = []
    for headings, paragraphs in _sections(body):
        heading = " › ".join(headings)
        dated = next((m.group(1) for m in map(_DATE.match, headings) if m), date)
        for text in _pack(paragraphs):
            block = _BLOCK_ID.search(text)
            clock = _CLOCK.search(text)
            chunks.append(
                Chunk(
                    path=path,
                    title=title,
                    date=dated,
                    heading=heading,
                    anchor=f"^{block.group(1)}" if block else (headings[-1] if headings else ""),
                    clock=clock.group(1) if clock else "",
                    text=text,
                )
            )
    return chunks


def _title_and_date(content: str) -> tuple[dict[str, str], str]:
    if not content.startswith("---\n"):
        return {}, content
    end = content.find("\n---", 4)
    if end < 0:
        return {}, content
    found: dict[str, str] = {}
    for line in content[4:end].splitlines():
        match = _FRONT_KEY.match(line)
        if match:
            found[match.group(1)] = match.group(2).strip().strip('"').replace('\\"', '"')
    return found, content[end + 4 :].lstrip("\n")


def _sections(body: str) -> list[tuple[list[str], list[str]]]:
    sections: list[tuple[list[str], list[str]]] = [([], [])]
    stack: list[tuple[int, str]] = []
    paragraph: list[str] = []

    def flush() -> None:
        text = "\n".join(paragraph).strip()
        if text:
            sections[-1][1].append(text)
        paragraph.clear()

    for line in body.splitlines():
        heading = _HEADING.match(line)
        if heading:
            flush()
            level = len(heading.group(1))
            stack = [*(h for h in stack if h[0] < level), (level, heading.group(2))]
            sections.append(([text for _, text in stack], []))
        elif line.strip():
            paragraph.append(line)
        else:
            flush()
    flush()
    return [(heading, paragraphs) for heading, paragraphs in sections if paragraphs]


def _pack(paragraphs: list[str]) -> list[str]:
    """Joins paragraphs up to MAX_CHARS. A longer paragraph is a chunk of its own."""
    packed: list[str] = []
    current: list[str] = []
    size = 0
    for paragraph in paragraphs:
        if current and size + len(paragraph) > MAX_CHARS:
            packed.append("\n\n".join(current))
            current, size = [], 0
        current.append(paragraph)
        size += len(paragraph) + 2
    if current:
        packed.append("\n\n".join(current))
    return packed
