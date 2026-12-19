"""The prompt that asks Ollama to answer from the notes, and the parts of the answer (D57)."""

import re
from datetime import date

from smolscribe.ask.index import Hit
from smolscribe.summary.base import Prompt

SYSTEM = """You are Smol, the small helper in smolscribe, a meeting note app. Answer the question from the numbered \
notes only. Put the note number in square brackets after each fact, such as [1]. Answer in one to four short \
sentences, in plain text, with no headings or lists. Speak to the user as "you". If the notes do not answer the \
question, say that you cannot find it in the notes. Today is {today}."""

CITE = re.compile(r"\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]")
"""`[1]`, and `[1, 2]` as some models write it."""
_WORD = re.compile(r"[a-z0-9£$€%']{3,}")
_MARKUP = re.compile(r"\*\*|`")


def build_prompt(question: str, hits: list[Hit], today: date) -> Prompt:
    notes = "\n\n".join(
        f"[{hit.number}] {hit.chunk.title}, {hit.chunk.date or 'no date'}, {hit.chunk.heading}\n{hit.chunk.text}"
        for hit in hits
    )
    return Prompt(SYSTEM.format(today=today.isoformat()), f"Notes:\n\n{notes}\n\nQuestion: {question.strip()}")


FALLBACK_GAP = 0.1
"""With no citation, the sources are the hits within this score of the best one."""


def cited(answer: str, hits: list[Hit]) -> list[Hit]:
    """The hits that the answer cites, in number order. A small model can forget to cite: then the sources are the
    best hits, up to three.
    """
    numbers = {int(n) for group in CITE.findall(answer) for n in group.split(",")}
    found = [hit for hit in hits if hit.number in numbers]
    if found or not hits:
        return found
    return [hit for hit in hits[:3] if hit.score >= hits[0].score - FALLBACK_GAP]


def quote(hit: Hit, question: str, answer: str) -> str:
    wanted = set(_WORD.findall(f"{question} {CITE.sub('', answer)}".casefold()))
    lines = [_plain(line) for line in hit.chunk.text.splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        return ""
    return max(lines, key=lambda line: len(wanted & set(_WORD.findall(line.casefold()))))


def _plain(line: str) -> str:
    line = line.strip()
    if line.startswith(">"):
        line = line.lstrip("> ").strip()
    if line.startswith("[!") or line.startswith("^") or line.startswith("---"):
        return ""
    line = re.sub(r"^\*\*[^*]+\*\* `[\d:]+`: ", "", line)
    line = re.sub(r"\[\[#\^[^|\]]+\|([^\]]+)\]\]", r"\1", line)
    return _MARKUP.sub("", line.lstrip("- ")).strip()
