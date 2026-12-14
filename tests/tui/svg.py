"""Draws the block and box characters of a Textual SVG screenshot as shapes.

The docs show each screenshot in an image tag, so the browser does not load the SVG's web font.
The fallback font draws block characters smaller than the cell and box lines with gaps,
so the mascot breaks into stripes and the borders break into dashes.
"""

import re
from typing import NamedTuple

FILL = re.compile(r"\.(?P<cls>[\w-]+) \{[^}]*?fill: (?P<fill>#[0-9a-fA-F]{6})")
LINE = re.compile(
    r'<clipPath id="(?P<line>[\w-]+-line-\d+)">\s*<rect x="[\d.]+" y="(?P<y>[\d.]+)" [^>]*height="(?P<h>[\d.]+)"'
)
LIGHT, HEAVY = 1.5, 3.0


class Band(NamedTuple):
    top: float
    height: float
    left: float = 0.0
    width: float = 1.0


class Cell(NamedTuple):
    x: float
    top: float
    w: float
    h: float


BLOCK_BANDS = {
    "▀": Band(0.0, 0.5),
    "▔": Band(0.0, 1 / 8),
    "▌": Band(0.0, 1.0, 0.0, 0.5),
    "▐": Band(0.0, 1.0, 0.5, 0.5),
} | {ch: Band(1 - n / 8, n / 8) for n, ch in enumerate("▁▂▃▄▅▆▇█", start=1)}


def _box_path(ch: str, c: Cell) -> str:
    cx, cy, r, right, bottom = c.x + c.w / 2, c.top + c.h / 2, c.w / 2, c.x + c.w, c.top + c.h
    return {
        "─": f"M{c.x:g} {cy:g}H{right:g}",
        "━": f"M{c.x:g} {cy:g}H{right:g}",
        "╸": f"M{c.x:g} {cy:g}H{cx:g}",
        "│": f"M{cx:g} {c.top:g}V{bottom:g}",
        "╭": f"M{right:g} {cy:g}H{cx + r:g}Q{cx:g} {cy:g} {cx:g} {cy + r:g}V{bottom:g}",
        "╮": f"M{c.x:g} {cy:g}H{cx - r:g}Q{cx:g} {cy:g} {cx:g} {cy + r:g}V{bottom:g}",
        "╰": f"M{cx:g} {c.top:g}V{cy - r:g}Q{cx:g} {cy:g} {cx + r:g} {cy:g}H{right:g}",
        "╯": f"M{cx:g} {c.top:g}V{cy - r:g}Q{cx:g} {cy:g} {cx - r:g} {cy:g}H{c.x:g}",
    }[ch]


BOX_WEIGHT = {ch: LIGHT for ch in "─│╭╮╰╯"} | {"━": HEAVY, "╸": HEAVY}
TEXT = re.compile(
    r'<text class="(?P<cls>[\w-]+)" x="(?P<x>[\d.]+)" y="[\d.]+" textLength="(?P<w>[\d.]+)" '
    r'clip-path="url\(#(?P<line>[\w-]+-line-\d+)\)">(?P<chars>[' + "".join([*BLOCK_BANDS, *BOX_WEIGHT]) + r"]+)</text>"
)


def glyphs_to_shapes(svg: str) -> str:
    fills = {m["cls"]: m["fill"] for m in FILL.finditer(svg)}
    lines = {m["line"]: (float(m["y"]), float(m["h"])) for m in LINE.finditer(svg)}

    def shapes(m: re.Match[str]) -> str:
        top, height = lines[m["line"]]
        width = float(m["w"]) / len(m["chars"])
        fill = fills.get(m["cls"], "#c5c8c6")
        out: list[str] = []
        paths: dict[float, list[str]] = {}
        for i, ch in enumerate(m["chars"]):
            cell = Cell(float(m["x"]) + i * width, top, width, height)
            if ch in BOX_WEIGHT:
                paths.setdefault(BOX_WEIGHT[ch], []).append(_box_path(ch, cell))
                continue
            band = BLOCK_BANDS[ch]
            out.append(
                f'<rect fill="{fill}" x="{cell.x + band.left * width:g}" y="{top + band.top * height:g}" '
                f'width="{band.width * width:g}" height="{band.height * height:g}" shape-rendering="crispEdges"/>'
            )
        out += [f'<path d="{"".join(d)}" stroke="{fill}" stroke-width="{w:g}" fill="none"/>' for w, d in paths.items()]
        return "".join(out)

    return TEXT.sub(shapes, svg)
