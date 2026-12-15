"""Smol, the mascot (D17). A pixel blob drawn with half-blocks that acts out what smolscribe does."""

from typing import Literal

from rich.cells import cell_len
from rich.style import Style
from rich.text import Text
from textual.color import Color
from textual.widgets import Static

from smolscribe.tui.theme import THEMES

Grid = list[str]
Action = Literal["idle", "listening", "sleeping", "writing", "thinking", "done"]

FRAME_S = 0.1

# Each letter is a palette key. "." is empty.
# O outline, B body, H highlight, S shade, E eyes and mouth, R blush,
# C paper, Y pencil and sparkle, T pencil tip, L marks (sound, ink, zzz, dots).
BODY = [
    "....OOOOOO....",
    "..OOHHBBBBOO..",
    ".OHHBBBBBBBBO.",
    ".OHBBBBBBBBBO.",
    "OBBBEBBBBEBBBO",
    "OBBBEBBBBEBBBO",
    "OBRRBBEEBBRRBO",
    "OBBBBBBBBBBBBO",
    "OSBBBBBBBBBBSO",
    ".OSSBBBBBBSSO.",
    "..OOOOOOOOOO..",
    "...OO....OO...",
]
EYE_ROWS = (4, 5)
EYE_COLS = (4, 9)
PENCIL = ["....T", "...Y.", "..Y..", ".Y...", "E...."]
ZED = ["LLLL", "..L.", ".L..", "LLLL"]
SPARKLE = [".Y.", "YLY", ".Y."]
PAD_X, PAD_Y = 5, 3
WIDTH = len(BODY[0]) + 2 * PAD_X
HEIGHT = len(BODY) + PAD_Y + 1


def _paste(base: Grid, top: Grid, y: int, x: int) -> Grid:
    rows = [list(row) for row in base]
    for dy, line in enumerate(top):
        for dx, ch in enumerate(line):
            if ch != "." and 0 <= y + dy < len(rows) and 0 <= x + dx < len(rows[0]):
                rows[y + dy][x + dx] = ch
    return ["".join(row) for row in rows]


def _dots(base: Grid, ch: str, points: list[tuple[int, int]]) -> Grid:
    for y, x in points:
        base = _paste(base, [ch], y, x)
    return base


def _closed_eyes(body: Grid) -> Grid:
    out = list(body)
    out[EYE_ROWS[0]] = body[EYE_ROWS[0]].replace("E", "B")
    return out


def _happy_eyes(body: Grid) -> Grid:
    out = list(body)
    for row in EYE_ROWS:
        out[row] = body[row].replace("E", "B")
    out = _dots(out, "E", [(EYE_ROWS[0], c) for c in EYE_COLS])
    return _dots(out, "E", [(EYE_ROWS[1], c + d) for c in EYE_COLS for d in (-1, 1)])


def _squash(body: Grid) -> Grid:
    mid = len(body) // 2 + 1
    return ["." * len(body[0]), *body[:mid], *body[mid + 1 :]]


def _stage(body: Grid, dy: int = 0) -> Grid:
    return _paste(["." * WIDTH] * HEIGHT, body, PAD_Y + dy, PAD_X)


def _arcs(grid: Grid, outer: bool) -> Grid:
    top, left, right = PAD_Y + EYE_ROWS[0], PAD_X, PAD_X + len(BODY[0])
    inner = [(top, right + 1), (top + 1, right + 2), (top + 2, right + 2), (top + 3, right + 1)]
    points = inner + [(y, left + right - 1 - x) for y, x in inner]
    if outer:
        far = [(top - 1, right + 3), *[(top + i, right + 4) for i in range(4)], (top + 4, right + 3)]
        points += far + [(y, left + right - 1 - x) for y, x in far]
    return _dots(grid, "L", points)


def _frames() -> dict[str, Grid]:
    base = _stage(BODY)
    asleep = _stage(_closed_eyes(BODY))
    right, bottom = PAD_X + len(BODY[0]), HEIGHT - 1
    paper = _paste(["." * WIDTH] * HEIGHT, ["C" * (PAD_X + 2)], bottom, right - 2)
    frames = {
        "idle": base,
        "blink": asleep,
        "squash": _stage(_squash(BODY)),
        "listen1": _arcs(base, outer=False),
        "listen2": _arcs(base, outer=True),
        "sleep1": _paste(asleep, ZED, 0, right - 1),
        "sleep2": _paste(asleep, ZED, 1, right + 1),
        "cheer": _paste(_paste(_stage(_happy_eyes(BODY), dy=-2), SPARKLE, 1, PAD_X - 4), SPARKLE, 3, right + 1),
    }
    for n in range(1, 4):
        frames[f"think{n}"] = _dots(base, "L", [(1, right - 3 + 2 * i) for i in range(n)])
        inked = _dots(paper, "L", [(bottom, right - 1 + i) for i in range(2 * n)])
        frames[f"write{n}"] = _paste(_paste(inked, base, 0, 0), PENCIL, bottom - 5, right - 4 + n % 2)
    return frames


FRAMES = _frames()

# Each action is a list of (frame, ticks), one tick per FRAME_S.
ACTIONS: dict[Action, list[tuple[str, int]]] = {
    "idle": [("idle", 25), ("blink", 2), ("idle", 6), ("squash", 3), ("idle", 3), ("squash", 3)],
    "listening": [("listen1", 4), ("listen2", 4), ("idle", 3), ("blink", 1)],
    "writing": [("write1", 3), ("write2", 3), ("write3", 3), ("write2", 2)],
    "thinking": [("think1", 5), ("think2", 5), ("think3", 6), ("idle", 3)],
    "sleeping": [("sleep1", 8), ("sleep2", 8)],
    "done": [("cheer", 4), ("idle", 3), ("cheer", 4), ("squash", 3)],
}

# The status bar face. Each action is a list of (face, ticks), one tick per recording screen tick (0.25 s).
FACES: dict[Action, list[tuple[str, int]]] = {
    "idle": [("(˘ᵕ˘)", 16), ("(-ᵕ-)", 1)],
    "listening": [("(˘ᵕ˘)♪", 2), ("(˘ᵕ˘)♫", 2), ("(˘ᵕ˘)♪", 2), ("(-ᵕ-)♫", 1), ("(˘ᵕ˘)♫", 1)],
    "sleeping": [("(-ᵕ-)z", 4), ("(-ᵕ-)zZ", 4), ("(-ᵕ-)zZz", 4)],
    "writing": [("(˘ᵕ˘)✎", 1)],
    "thinking": [("(˘ᵕ˘)…", 1)],
    "done": [("(^ᵕ^)✧", 1)],
}
FACE_WIDTH = max(cell_len(text) for script in FACES.values() for text, _ in script)


def frame_at(action: Action, tick: int) -> str:
    return _at(ACTIONS[action], tick)


def _at(script: list[tuple[str, int]], tick: int) -> str:
    t = tick % sum(n for _, n in script)
    for name, n in script:
        if t < n:
            return name
        t -= n
    return script[0][0]


def palette() -> dict[str, str]:
    """Smol is always Catppuccin Mocha Mauve, whatever the theme (Paul, 2026-12-14)."""
    mocha = THEMES["catppuccin-mocha"]
    body = Color.parse(mocha.accent)
    ink = Color.parse("#11111b")
    return {
        "O": body.blend(ink, 0.65).hex,
        "B": body.hex,
        "H": body.blend(Color(255, 255, 255), 0.55).hex,
        "S": body.blend(ink, 0.3).hex,
        "E": ink.hex,
        "R": mocha.rec,
        "C": mocha.foreground,
        "Y": mocha.bookmark,
        "T": mocha.success,
        "L": mocha.accent_light,
    }


def render(frame: str) -> Text:
    """Two pixels per cell: the top pixel is the foreground of `▀`, the bottom one its background."""
    pal = palette()
    grid = FRAMES[frame]
    text = Text()
    for y in range(0, len(grid), 2):
        for top, bottom in zip(grid[y], grid[y + 1], strict=True):
            fg, bg = pal.get(top), pal.get(bottom)
            if fg is None and bg is None:
                text.append(" ")
            elif fg is None:
                text.append("▄", Style(color=bg))
            else:
                text.append("▀", Style(color=fg, bgcolor=bg))
        text.append("\n")
    text.rstrip()
    return text


def face(action: Action, tick: int = 0) -> Text:
    """A fixed width, so the meters after the face do not move when the face changes."""
    text = _at(FACES[action], tick)
    pad = " " * (FACE_WIDTH - cell_len(text))
    return Text(text + pad, Style(color=THEMES["catppuccin-mocha"].accent, bold=True))


class Smol(Static):
    DEFAULT_CSS = f"""
    Smol {{ width: {WIDTH}; height: {HEIGHT // 2}; }}
    """

    def __init__(self, action: Action = "idle", id: str | None = None) -> None:
        super().__init__(id=id)
        self._action: Action = action
        self._tick = 0

    def on_mount(self) -> None:
        self.set_interval(FRAME_S, self._advance)
        self._draw()

    @property
    def action(self) -> Action:
        return self._action

    @action.setter
    def action(self, action: Action) -> None:
        if action != self._action:
            self._action, self._tick = action, 0
            self._draw()

    def _advance(self) -> None:
        self._tick += 1
        self._draw()

    def _draw(self) -> None:
        self.update(render(frame_at(self._action, self._tick)))
