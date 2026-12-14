"""Drives the real app twice with the same keys: in process, to learn what each row means to show and where,
and in a pseudo-terminal, to see what the terminal shows at that place.
"""

import asyncio
from dataclasses import dataclass

from textual.widget import Widget

from smolscribe import wrapup
from smolscribe.tui.app import SmolscribeApp
from smolscribe.tui.widgets.field import LABEL_WIDTH, Field


@dataclass(frozen=True)
class Row:
    where: str
    label: str
    value: str
    y: int
    x: int
    width: int


@dataclass(frozen=True)
class Step:
    """Keys to press, a name for what they show, and text that is on the screen when they are done."""

    keys: tuple[str, ...]
    name: str
    wait: str


def intended(size: tuple[int, int], steps: list[Step]) -> list[tuple[str, list[Row]]]:
    """After each step: the screen class, and each `Field` row that is in view, as the app means to draw it."""

    async def run() -> list[tuple[str, list[Row]]]:
        found: list[tuple[str, list[Row]]] = []
        app = SmolscribeApp(wrapup.Backend())
        async with app.run_test(size=size) as pilot:
            await pilot.pause(0.2)
            for step in steps:
                await pilot.press(*step.keys)
                await pilot.pause(0.2)
                rows = [_row(step.name, f) for f in app.screen.query(Field) if _in_view(f)]
                found.append((type(app.screen).__name__, rows))
        return found

    return asyncio.run(run())


def _in_view(field: Field) -> bool:
    region = field.content_region
    parent = field.parent
    return bool(region.height) and isinstance(parent, Widget) and parent.region.contains_region(region)


def _row(where: str, field: Field) -> Row:
    region = field.content_region
    return Row(where, field.label, field.value, region.y, region.x, region.width)


def row_problems(lines: list[str], rows: list[Row]) -> list[str]:
    """Each row whose label or value is not where the app put it on the screen."""
    problems = []
    for row in rows:
        line = lines[row.y] if row.y < len(lines) else ""
        where = f"{row.where} › {row.label}"
        if row.label not in line:
            problems.append(f"{where}: the row is not on screen line {row.y}: {line!r}")
            continue
        shown = line[row.x : row.x + row.width][LABEL_WIDTH:].strip()
        if row.value and not shown:
            problems.append(f"{where}: should show {row.value!r}, shows nothing")
        elif row.value and not all(piece.strip() in row.value for piece in shown.split("…")):
            problems.append(f"{where}: should show {row.value!r}, shows {shown!r}")
    return problems
