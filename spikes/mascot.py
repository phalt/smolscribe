# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "textual>=8.2",
# ]
# ///
"""Mascot spike: terminal-native pixel blobs drawn with Unicode glyphs.

Throwaway. Nothing here goes into the app. Run it in a truecolor terminal:

    uv run spikes/mascot.py             # simulated recording screen (g: gallery)
    uv run spikes/mascot.py --gallery   # sprite gallery only
    uv run spikes/mascot.py --json   # dump sprites for the mockup page

Sprites live in mascot_sprites.py as grids of palette letters. A renderer
turns a grid into glyphs. Animation is a list of frames swapped on a timer.
"""

import json
import sys
from pathlib import Path
from typing import ClassVar

sys.path.insert(0, str(Path(__file__).parent))

from mascot_sprites import ACTIONS, FACES, PALETTES, SPRITES, Grid
from rich.style import Style
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Center, Middle
from textual.screen import Screen
from textual.theme import Theme
from textual.widgets import Footer, Static

Palette = dict[str, str]

# --- Renderers ---------------------------------------------------------------


def render_halfblock(grid: Grid, pal: Palette) -> Text:
    """2 pixels per cell, top and bottom, each with its own colour."""
    rows = grid if len(grid) % 2 == 0 else [*grid, "." * len(grid[0])]
    text = Text()
    for y in range(0, len(rows), 2):
        for top, bottom in zip(rows[y], rows[y + 1], strict=True):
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


def render_chunky(grid: Grid, pal: Palette) -> Text:
    """1 pixel is 2 columns by 1 row: big and square."""
    text = Text()
    for row in grid:
        for ch in row:
            text.append("  " if ch == "." else "██", Style(color=pal[ch]) if ch != "." else "")
        text.append("\n")
    text.rstrip()
    return text


_QUADS = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"
_BODY = set("OBHSR")


def squeeze(grid: Grid) -> Grid:
    """Merge each pair of rows. Quadrant pixels are twice as tall as wide."""
    out = []
    for y in range(0, len(grid), 2):
        a = grid[y]
        b = grid[y + 1] if y + 1 < len(grid) else "." * len(a)
        out.append("".join("E" if "E" in (p, q) else (p if p != "." else q) for p, q in zip(a, b, strict=True)))
    return out


def render_quadrant(grid: Grid, pal: Palette) -> Text:
    """2x2 pixels per cell, one colour, like the Claude Code logo. Eyes become holes."""
    return _render_cells(squeeze(grid), pal, 2, 2, lambda bits: _QUADS[bits], ((1, 2), (4, 8)), "E")


_BRAILLE = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))


def render_braille(grid: Grid, pal: Palette) -> Text:
    """2x4 dots per cell, one colour. Fine detail, light look."""
    return _render_cells(grid, pal, 2, 4, lambda bits: chr(0x2800 + bits), _BRAILLE, "EH")


def _render_cells(grid, pal, cw, ch, glyph, bitmap, holes) -> Text:
    h, w = len(grid), len(grid[0])
    text = Text()
    for y in range(0, h, ch):
        for x in range(0, w, cw):
            bits, counts = 0, {}
            for dy in range(ch):
                for dx in range(cw):
                    if y + dy >= h or x + dx >= w:
                        continue
                    p = grid[y + dy][x + dx]
                    if p == "." or p in holes:
                        continue
                    bits |= bitmap[dy][dx]
                    key = "B" if p in _BODY else p
                    counts[key] = counts.get(key, 0) + 1
            if bits:
                text.append(glyph(bits), Style(color=pal[max(counts, key=counts.get)]))
            else:
                text.append(" ")
        text.append("\n")
    text.rstrip()
    return text


RENDERERS = {
    "half-block": render_halfblock,
    "chunky": render_chunky,
    "quadrant": render_quadrant,
    "braille": render_braille,
}


def render(sprite: str, frame: str, palette: str, renderer: str) -> Text:
    pal = PALETTES[palette]
    if renderer == "text face":
        return Text(FACES.get(frame, FACES["idle"]), Style(color=pal["B"], bold=True))
    frames = SPRITES[sprite]
    return RENDERERS[renderer](frames.get(frame, frames["idle"]), pal)


def frame_at(action: str, tick: int) -> str:
    script = ACTIONS[action]
    t = tick % sum(n for _, n in script)
    for name, n in script:
        if t < n:
            return name
        t -= n
    return "idle"


# --- Textual demo -------------------------------------------------------------


class GalleryScreen(Screen):
    CSS = """
    GalleryScreen { background: #08090b; }
    #stage { width: auto; height: auto; padding: 1 3; border: round #a78bfa; }
    #label { width: auto; color: #a3a9b3; padding-top: 1; }
    Middle { height: 1fr; }
    """
    BINDINGS: ClassVar = [
        ("m", "next('sprite')", "Mascot"),
        ("c", "next('palette')", "Colour"),
        ("r", "next('renderer')", "Render"),
        ("a", "next('action')", "Action"),
        ("t", "session", "Transcribe"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.choice = {
            "sprite": list(SPRITES),
            "palette": list(PALETTES),
            "renderer": [*RENDERERS, "text face"],
            "action": list(ACTIONS),
        }
        self.index = dict.fromkeys(self.choice, 0)
        self.tick = 0

    def compose(self) -> ComposeResult:
        with Middle():
            with Center():
                yield Static(id="stage")
            with Center():
                yield Static(id="label")
        yield Footer()

    def on_mount(self) -> None:
        self.set_interval(0.1, self._advance)
        self._draw()

    def action_session(self) -> None:
        from mascot_session import SessionScreen

        self.app.push_screen(SessionScreen())

    def pick(self, key: str) -> str:
        return self.choice[key][self.index[key]]

    def action_next(self, key: str) -> None:
        self.index[key] = (self.index[key] + 1) % len(self.choice[key])
        self.tick = 0
        self._draw()

    def _advance(self) -> None:
        self.tick += 1
        self._draw()

    def _draw(self) -> None:
        frame = frame_at(self.pick("action"), self.tick)
        art = render(self.pick("sprite"), frame, self.pick("palette"), self.pick("renderer"))
        self.query_one("#stage", Static).update(art)
        self.query_one("#label", Static).update("  ·  ".join(self.pick(k) for k in self.choice))


# Violet, as on zoetty: Tailwind violet-400 on the rundot near-black.
THEME = Theme(
    name="smolscribe-violet",
    primary="#a78bfa",
    accent="#a78bfa",
    foreground="#eceef1",
    background="#08090b",
    surface="#0e1013",
    panel="#121418",
    dark=True,
)


class MascotDemo(App):
    BINDINGS: ClassVar = [("q", "quit", "Quit")]

    def on_mount(self) -> None:
        self.register_theme(THEME)
        self.theme = THEME.name
        self.push_screen(GalleryScreen())
        if "--gallery" not in sys.argv:
            self.screen.action_session()


def main() -> None:
    if "--json" in sys.argv:
        data = {
            "palettes": PALETTES,
            "sprites": SPRITES,
            "faces": FACES,
            "actions": ACTIONS,
        }
        print(json.dumps(data, ensure_ascii=False))
        return
    MascotDemo().run()


if __name__ == "__main__":
    main()
