"""Smol, the mascot (D17, D40). A pixel creature drawn with half-blocks that acts out what smolscribe does."""

from collections.abc import Callable
from datetime import date, datetime
from typing import Literal

from rich.cells import cell_len
from rich.style import Style
from rich.text import Text
from textual.color import Color
from textual.widgets import Static

from smolscribe.config import MascotConfig
from smolscribe.tui.theme import THEMES
from smolscribe.tui.widgets import surprises
from smolscribe.tui.widgets.items import dress
from smolscribe.tui.widgets.sprites import BODIES, HEADROOM, MINI_BODIES, PAD_Y, SPRITES, Grid, eye_rows, tall

Script = list[tuple[str, int]]
Action = Literal["idle", "listening", "sleeping", "writing", "thinking", "done"]

FRAME_S = 0.1
SURPRISE_AFTER_TICKS = 30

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
FIXED = {
    "1": MOCHA_COLOURS["red"],
    "2": MOCHA_COLOURS["yellow"],
    "3": MOCHA_COLOURS["green"],
    "4": MOCHA_COLOURS["blue"],
    "5": "#ffffff",
    "7": MOCHA_COLOURS["pink"],
    "8": "#9399b2",
    "9": MOCHA_COLOURS["teal"],
}
"""The colours of items and surprises. They do not follow the colour of Smol."""

look = MascotConfig()
clock: Callable[[], datetime] = datetime.now
_last_slot = ""


def use_mascot(mascot: MascotConfig) -> None:
    global look
    look = mascot


def claim_surprise() -> str | None:
    """Gives the surprise of a time slot only one time."""
    global _last_slot
    slot = surprises.slot(clock())
    if slot == _last_slot:
        return None
    _last_slot = slot
    return surprises.surprise_in(slot)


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


def palette(colour: str | None = None) -> dict[str, str]:
    mocha = THEMES["catppuccin-mocha"]
    body = Color.parse(MOCHA_COLOURS[colour or look.colour])
    ink = Color.parse("#11111b")
    return FIXED | {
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


def render(grid: Grid, colour: str | None = None) -> Text:
    """Two pixels per cell: the top pixel is the foreground of `▀`, the bottom one its background."""
    pal = palette(colour)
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
    """`item` is what Smol wears, else the item in the config. With `day`, Smol does surprises and has gold days."""

    def __init__(self, action: Action = "idle", *, item: str | None = None, day: date | None = None) -> None:
        super().__init__()
        self._action: Action = action
        self._item = item
        self._day = day
        self._tick = 0
        self._surprise: list[Grid] = []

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

    @property
    def item(self) -> str | None:
        item = self._item or look.item
        return None if item == "none" or look.size == "mini" else item

    @property
    def gold(self) -> bool:
        return look.animate and self._day is not None and surprises.is_gold(self._day)

    def _advance(self) -> None:
        if look.animate:
            self._tick += 1
            self._surprise = self._surprise[1:] or self._next_surprise()
        self.redraw()

    def _next_surprise(self) -> list[Grid]:
        if self._day is None or self._tick < SURPRISE_AFTER_TICKS or not self.screen.is_current:
            return []
        name = claim_surprise()
        return surprises.SURPRISES[name](self._pose()) if name else []

    def _pose(self) -> surprises.Pose:
        body = _body()
        top = HEADROOM + PAD_Y
        mouth = next(y for y, row in enumerate(body) if "EE" in row)
        frames = [self._frame(name) for name in ("idle", "blink", "happy")]
        return surprises.Pose(*frames, eyes=top + eye_rows(body)[-1], mouth=top + mouth)

    def _frame(self, name: str) -> Grid:
        grid = SPRITES[look.body, look.size][name]
        if self.item is None and self._day is None:
            return grid
        return dress(tall(grid), name, look.body, self.item) if self.item else tall(grid)

    def redraw(self) -> None:
        grid = self._surprise[0] if self._surprise else self._frame(frame_at(self._action, self._tick))
        if self.gold and not self._surprise:
            grid = surprises.sparkle(grid, self._tick)
        self.styles.width, self.styles.height = len(grid[0]), len(grid) // 2
        self.update(render(grid, "yellow" if self.gold else None))


def _body() -> Grid:
    return (MINI_BODIES if look.size == "mini" else BODIES)[look.body]
