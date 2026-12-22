"""Hidden animations on the start screen (D62). A hash of the clock picks them, so nothing is stored."""

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from smolscribe.tui.widgets.sprites import MINI_BODIES, PAD_X, SPARKLE, Grid, paste

SLOT_MINUTES = 10
ONE_SLOT_IN = 6
ONE_DAY_IN = 50

WINGS_OPEN, WINGS_SHUT = ["77.77", "77877", ".787."], [".7.7.", ".787.", "..8.."]
CLOUD = ["...8888...", ".88888888.", "8888888888"]
RINGS = [
    ["9"],
    ["99", "99"],
    [".9.", "9.9", ".9."],
    [".99.", "95.9", "9..9", ".99."],
    [".999.", "95..9", "9...9", "9...9", ".999."],
]
POP = ["9.9", "...", "9.9"]


@dataclass(frozen=True)
class Pose:
    """The tall frames that a surprise draws on, all of one size. `eyes` and `mouth` are rows."""

    base: Grid
    shut: Grid
    happy: Grid
    eyes: int
    mouth: int

    @property
    def height(self) -> int:
        return len(self.base)

    @property
    def width(self) -> int:
        return len(self.base[0])

    @property
    def middle(self) -> int:
        return self.width // 2

    @property
    def top(self) -> int:
        """The first row with a pixel in the two middle columns, so a hat counts."""
        return next(y for y, row in enumerate(self.base) if row[self.middle - 1 : self.middle + 1] != "..")


def _butterfly(p: Pose) -> list[Grid]:
    y, x = max(0, p.top - 3), p.middle - 2
    way_in = [paste(p.base, _wings(i), y + drop, i * x // 8) for i, drop in enumerate((6, 4, 3, 3, 2, 2, 1, 1, 0))]
    sit = [paste(p.happy, _wings(i // 4), y, x) for i in range(24)]
    way_out = [paste(p.base, _wings(i), y - i // 2, x + 2 * i) for i in range(8)]
    return [*_slow(way_in), *sit, *_slow(way_out)]


def _wings(beat: int) -> Grid:
    return WINGS_OPEN if beat % 2 else WINGS_SHUT


def _shooting_star(p: Pose) -> list[Grid]:
    frames = []
    for i in range(p.width // 2 + 3):
        y, x = i // 3, 2 * i
        frames.append(paste(paste(paste(p.base, ["LL", "LL"], y, x), ["Y"], y, x - 2), ["Y"], y, x - 4))
    return [*frames, *[p.happy] * 14]


def _hide(p: Pose) -> list[Grid]:
    peek = p.height - 1 - p.eyes
    down = [_sink(p.base, d) for d in range(2, p.height, 3)]
    gone = _sink(p.base, p.height)
    look = [*[_sink(p.base, peek)] * 6, *[_sink(p.shut, peek)] * 2, *[_sink(p.base, peek)] * 5]
    return [*down, *[gone] * 8, *look, *[gone] * 5, *reversed(down), *[p.happy] * 10]


def _sink(grid: Grid, rows: int) -> Grid:
    return ["." * len(grid[0])] * rows + grid[: len(grid) - rows]


def _bubble(p: Pose) -> list[Grid]:
    x = p.width - PAD_X - 1
    grow = [paste(p.base, ring, p.mouth - len(ring) // 2, x) for ring in RINGS for _ in range(4)]
    top = p.mouth - len(RINGS[-1]) // 2
    rise = [paste(p.base, RINGS[-1], max(0, top - i), x + i // 2 % 2) for i in range(1, 9)]
    pop = [paste(p.base, POP, max(0, top - 8) + 1, x + 1)] * 2
    return [*grow, *_slow(rise), *pop, *[p.shut] * 3]


def _rain(p: Pose) -> list[Grid]:
    left = p.middle - len(CLOUD[0]) // 2
    frames = []
    for i in range(36):
        grid = paste(p.base if i < 9 else p.shut, CLOUD, 0, left)
        if i > 5:
            for n, x in enumerate((1, 4, 7, 9)):
                grid = paste(grid, ["4"], len(CLOUD) + (i + 2 * n) % 4, left + x)
        frames.append(grid)
    return frames


def _tiny_smol(p: Pose) -> list[Grid]:
    tiny = MINI_BODIES["blob"]
    ground = p.height - len(tiny)
    walk = range(-len(tiny[0]), p.width + 1)
    return [paste(p.shut if i % 14 == 13 else p.base, tiny, ground - i // 2 % 2, x) for i, x in enumerate(walk)]


def _slow(frames: list[Grid]) -> list[Grid]:
    return [grid for grid in frames for _ in range(2)]


SURPRISES: dict[str, Callable[[Pose], list[Grid]]] = {
    "butterfly": _butterfly,
    "shooting_star": _shooting_star,
    "hide": _hide,
    "bubble": _bubble,
    "rain": _rain,
    "tiny_smol": _tiny_smol,
}


def slot(now: datetime) -> str:
    return f"{now:%Y-%m-%d %H}:{now.minute // SLOT_MINUTES}"


def surprise_in(slot: str) -> str | None:
    number = _hash(slot)
    if number % ONE_SLOT_IN:
        return None
    return list(SURPRISES)[number // ONE_SLOT_IN % len(SURPRISES)]


def is_gold(day: date) -> bool:
    return _hash(f"gold {day.isoformat()}") % ONE_DAY_IN == 0


def _hash(text: str) -> int:
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:8])


def sparkle(grid: Grid, tick: int) -> Grid:
    bob, height, width = tick // 6 % 2, len(grid), len(grid[0])
    return paste(paste(grid, SPARKLE, height - 14 + bob, 1), SPARKLE, height - 9 - bob, width - 4)
