"""Smol, the mascot (D17, D40). A pixel creature drawn with half-blocks that acts out what smolscribe does."""

from typing import Literal

from rich.cells import cell_len
from rich.style import Style
from rich.text import Text
from textual.color import Color
from textual.widgets import Static

from smolscribe.config import MascotConfig
from smolscribe.tui.theme import THEMES

Grid = list[str]
Script = list[tuple[str, int]]
Action = Literal["idle", "listening", "sleeping", "writing", "thinking", "done"]

FRAME_S = 0.1

# Each letter is a palette key. "." is empty.
# O outline, B body, H highlight, S shade, E eyes and mouth, R blush,
# C paper, Y pencil and sparkle, T pencil tip, L marks (sound, ink, zzz, dots).
BODIES: dict[str, Grid] = {
    "blob": [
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
    ],
    "cat": [
        ".OO........OO.",
        "OHBO......OBBO",
        "OHBBOOOOOOBBBO",
        "OBBBHHBBBBBBBO",
        "OBBBBBBBBBBBBO",
        "OBBBEBBBBEBBBO",
        "OBBBEBBBBEBBBO",
        "OBRRBBEEBBRRBO",
        "OSBBBBBBBBBBSO",
        ".OSSSBBBBSSSO.",
        "..OOOOOOOOOO..",
        "..............",
    ],
    "octopus": [
        ".....OOOO.....",
        "...OOHHBBOO...",
        "..OHHBBBBBBO..",
        ".OHBBBBBBBBBO.",
        ".OBBEBBBBEBBO.",
        "OBBBEBBBBEBBBO",
        "OBRRBBEEBBRRBO",
        "OBBBBBBBBBBBBO",
        "OSBBBBBBBBBBSO",
        "OSBSBSBBSBSBSO",
        "OSOSOSOOSOSOSO",
        ".O.O.O..O.O.O.",
    ],
}
MINI_BODIES: dict[str, Grid] = {
    "blob": ["..OOOO..", ".OHBBBO.", "OBEBBEBO", "ORBEEBRO", ".OSSSSO.", "..O..O.."],
    "cat": [".O....O.", "OHO..OBO", "OBBOOBBO", "OBEBBEBO", "ORBEEBRO", ".OSSSSO."],
    "octopus": ["..OOOO..", ".OHBBBO.", "OBEBBEBO", "ORBEEBRO", "OSBSSBSO", "O.O..O.O"],
}
OCTOPUS_SQUASH = ["OSSOSBSOSBSOSO", ".OO.O.OO.O.OO."]
MOCHA_COLOURS = {
    "mauve": "#cba6f7",
    "pink": "#f5c2e7",
    "red": "#f38ba8",
    "peach": "#fab387",
    "yellow": "#f9e2af",
    "green": "#a6e3a1",
    "teal": "#94e2d5",
    "blue": "#89b4fa",
    "lavender": "#b4befe",
}
PENCIL = ["....T", "...Y.", "..Y..", ".Y...", "E...."]
ZED = ["LLLL", "..L.", ".L..", "LLLL"]
SPARKLE = [".Y.", "YLY", ".Y."]
PAD_X, PAD_Y = 5, 3
WIDTH = len(BODIES["blob"][0]) + 2 * PAD_X
HEIGHT = len(BODIES["blob"]) + PAD_Y + 1

look = MascotConfig()


def use_mascot(mascot: MascotConfig) -> None:
    global look
    look = mascot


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


def _eye_rows(body: Grid) -> list[int]:
    return [i for i, row in enumerate(body) if "E" in row and "EE" not in row]


def _closed_eyes(body: Grid) -> Grid:
    """A flat line on the lowest eye row. A mini body has one eye row, so its eyes turn to shade."""
    rows = _eye_rows(body)
    out = list(body)
    if len(rows) == 1:
        out[rows[0]] = body[rows[0]].replace("E", "S")
    for row in rows[:-1]:
        out[row] = body[row].replace("E", "B")
    return out


def _happy_eyes(body: Grid) -> Grid:
    rows = _eye_rows(body)
    cols = [i for i, ch in enumerate(body[rows[0]]) if ch == "E"]
    out = list(body)
    for row in rows:
        out[row] = body[row].replace("E", "B")
    out = _dots(out, "E", [(rows[0], c) for c in cols])
    return _dots(out, "E", [(rows[0] + 1, c + d) for c in cols for d in (-1, 1)])


def _squash(body: Grid) -> Grid:
    mid = len(body) // 2 + 1
    return ["." * len(body[0]), *body[:mid], *body[mid + 1 :]]


def _size(body: Grid) -> tuple[int, int]:
    return len(body[0]) + 2 * PAD_X, len(body) + PAD_Y + 1


def _stage(body: Grid, dy: int = 0) -> Grid:
    width, height = _size(body)
    return _paste(["." * width] * height, body, PAD_Y + dy, PAD_X)


def _arcs(grid: Grid, top: int, right: int, outer: bool) -> Grid:
    left = PAD_X
    inner = [(top, right + 1), (top + 1, right + 2), (top + 2, right + 2), (top + 3, right + 1)]
    points = inner + [(y, left + right - 1 - x) for y, x in inner]
    if outer:
        far = [(top - 1, right + 3), *[(top + i, right + 4) for i in range(4)], (top + 4, right + 3)]
        points += far + [(y, left + right - 1 - x) for y, x in far]
    return _dots(grid, "L", points)


def _frames(body: Grid, octopus: bool = False) -> dict[str, Grid]:
    width, height = _size(body)
    base = _stage(body)
    asleep = _stage(_closed_eyes(body))
    eyes = PAD_Y + _eye_rows(body)[0]
    right, bottom = PAD_X + len(body[0]), height - 1
    paper = _paste(["." * width] * height, ["C" * (PAD_X + 2)], bottom, right - 2)
    frames = {
        "idle": base,
        "blink": asleep,
        "squash": _stage(_squash(body)),
        "listen1": _arcs(base, eyes, right, outer=False),
        "listen2": _arcs(base, eyes, right, outer=True),
        "sleep1": _paste(asleep, ZED, 0, right - 1),
        "sleep2": _paste(asleep, ZED, 1, right + 1),
        "cheer": _paste(_paste(_stage(_happy_eyes(body), dy=-2), SPARKLE, 1, PAD_X - 4), SPARKLE, 3, right + 1),
    }
    if octopus and len(body) > len(OCTOPUS_SQUASH) + 4:
        frames["squash"] = _paste(base, OCTOPUS_SQUASH, PAD_Y + len(body) - 2, PAD_X)
    for n in range(1, 4):
        frames[f"think{n}"] = _dots(base, "L", [(1, right - 3 + 2 * i) for i in range(n)])
        inked = _dots(paper, "L", [(bottom, right - 1 + i) for i in range(2 * n)])
        frames[f"write{n}"] = _paste(_paste(inked, base, 0, 0), PENCIL, bottom - 5, right - 4 + n % 2)
    return frames


SPRITES = {(name, "normal"): _frames(body, name == "octopus") for name, body in BODIES.items()}
SPRITES |= {(name, "mini"): _frames(body) for name, body in MINI_BODIES.items()}
FRAMES = SPRITES["blob", "normal"]

# Each action is a list of (frame, ticks), one tick per FRAME_S.
ACTIONS: dict[Action, Script] = {
    "idle": [("idle", 25), ("blink", 2), ("idle", 6), ("squash", 3), ("idle", 3), ("squash", 3)],
    "listening": [("listen1", 4), ("listen2", 4), ("idle", 3), ("blink", 1)],
    "writing": [("write1", 3), ("write2", 3), ("write3", 3), ("write2", 2)],
    "thinking": [("think1", 5), ("think2", 5), ("think3", 6), ("idle", 3)],
    "sleeping": [("sleep1", 8), ("sleep2", 8)],
    "done": [("cheer", 4), ("idle", 3), ("cheer", 4), ("squash", 3)],
}

FACES: dict[Action, Script] = {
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


def _at(script: Script, tick: int) -> str:
    t = tick % sum(n for _, n in script)
    for name, n in script:
        if t < n:
            return name
        t -= n
    return script[0][0]


def palette() -> dict[str, str]:
    mocha = THEMES["catppuccin-mocha"]
    body = Color.parse(MOCHA_COLOURS[look.colour])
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
        "L": body.blend(Color(255, 255, 255), 0.3).hex,
    }


def render(frame: str) -> Text:
    """Two pixels per cell: the top pixel is the foreground of `▀`, the bottom one its background."""
    pal = palette()
    grid = SPRITES[look.body, look.size][frame]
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


def bar_face(action: Action, tick: int = 0) -> Text:
    text = _at(FACES[action], tick if look.animate else 0)
    pad = " " * (FACE_WIDTH - cell_len(text))
    return Text(text + pad, Style(color=MOCHA_COLOURS[look.colour], bold=True))


class Smol(Static):
    def __init__(self, action: Action = "idle", id: str | None = None) -> None:
        super().__init__(id=id)
        self._action: Action = action
        self._tick = 0

    def on_mount(self) -> None:
        self.set_interval(FRAME_S, self._advance)
        self.redraw()

    @property
    def action(self) -> Action:
        return self._action

    @action.setter
    def action(self, action: Action) -> None:
        if action != self._action:
            self._action, self._tick = action, 0
            self.redraw()

    def _advance(self) -> None:
        if look.animate:
            self._tick += 1
        self.redraw()

    def redraw(self) -> None:
        width, height = _size((MINI_BODIES if look.size == "mini" else BODIES)[look.body])
        self.styles.width, self.styles.height = width, height // 2
        self.update(render(frame_at(self._action, self._tick)))
