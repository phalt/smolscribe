"""The items that Smol finds in sessions (D62). The file never holds the hash or the words."""

import hashlib
import json
import os
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from smolscribe.config import MASCOT_ITEMS
from smolscribe.store.events import split_lines
from smolscribe.store.fields import Fields, FormatError
from smolscribe.store.session import Session

FINDS_NAME = "smol-finds.jsonl"
ONE_SESSION_IN = 4
WEIGHTS = {
    "sprout": 20,
    "bow": 20,
    "scarf": 16,
    "headphones": 12,
    "sunglasses": 10,
    "party_hat": 8,
    "mushroom_cap": 6,
    "santa_hat": 4,
    "crown": 3,
    "wizard_hat": 1,
}


@dataclass(frozen=True)
class Find:
    item: str
    session: str
    found: date


def read_finds(sessions: Path) -> list[Find]:
    path = sessions / FINDS_NAME
    if not path.is_file():
        return []
    return [_parse(data, where) for data, where in split_lines(path.read_bytes(), str(path))]


def found_items(sessions: Path) -> list[str]:
    try:
        found = {find.item for find in read_finds(sessions)}
    except (OSError, FormatError):
        return []
    return [item for item in MASCOT_ITEMS if item in found]


def claim_item(session: Session, today: date) -> str | None:
    """Adds the item that this session gives to the file. Each session gives one item at most, and no item comes
    twice. An error never stops the note, so it gives None.
    """
    folder = session.path.parent
    try:
        finds = read_finds(folder)
        if any(find.session == session.id for find in finds):
            return None
        words = "\n".join(utterance.raw for utterance in session.read_transcript())
        item = roll(session.id, words, {find.item for find in finds})
        if item is not None:
            _write(folder / FINDS_NAME, [*finds, Find(item, session.id, today)])
    except (OSError, FormatError):
        return None
    return item


def roll(session_id: str, words: str, found: Collection[str]) -> str | None:
    left = {item: weight for item, weight in WEIGHTS.items() if item not in found}
    number = int.from_bytes(hashlib.sha256(f"{session_id}\n{words}".encode()).digest()[:8])
    if not words.strip() or not left or number % ONE_SESSION_IN:
        return None
    pick = number // ONE_SESSION_IN % sum(left.values())
    for item, weight in left.items():
        if pick < weight:
            return item
        pick -= weight
    raise AssertionError("pick is less than the sum of the weights")


def _parse(data: object, where: str) -> Find:
    fields = Fields(data, where)
    day = fields.text("found")
    try:
        found = date.fromisoformat(day)
    except ValueError as error:
        raise FormatError(where, f"'found' is not a date: {day}") from error
    find = Find(fields.choice("item", tuple(WEIGHTS)), fields.text("session"), found)
    fields.done()
    return find


def _write(path: Path, finds: list[Find]) -> None:
    lines = [json.dumps({"item": f.item, "session": f.session, "found": f.found.isoformat()}) + "\n" for f in finds]
    temp = path.with_name(f".{path.name}.tmp")
    temp.write_text("".join(lines), encoding="utf-8")
    os.replace(temp, path)
