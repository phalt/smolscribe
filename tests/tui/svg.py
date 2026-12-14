"""Draws the block characters of a Textual SVG screenshot as rectangles.

The docs show each screenshot in an `<img>` tag, so the browser does not load the SVG's web font.
The fallback font draws block characters such as `▀` and `▄` smaller than the cell, and the mascot breaks into stripes.
"""

import re
from typing import NamedTuple

TEXT = re.compile(
    r'<text class="(?P<cls>[\w-]+)" x="(?P<x>[\d.]+)" y="[\d.]+" textLength="(?P<w>[\d.]+)" '
    r'clip-path="url\(#(?P<line>[\w-]+-line-\d+)\)">(?P<chars>[▀▁▂▃▄▅▆▇█]+)</text>'
)
FILL = re.compile(r"\.(?P<cls>[\w-]+) \{[^}]*?fill: (?P<fill>#[0-9a-fA-F]{6})")
LINE = re.compile(
    r'<clipPath id="(?P<line>[\w-]+-line-\d+)">\s*<rect x="[\d.]+" y="(?P<y>[\d.]+)" [^>]*height="(?P<h>[\d.]+)"'
)


class Band(NamedTuple):
    top: float
    height: float


BLOCK_BANDS = {"▀": Band(0.0, 0.5)} | {ch: Band(1 - n / 8, n / 8) for n, ch in enumerate("▁▂▃▄▅▆▇█", start=1)}


def blocks_to_rects(svg: str) -> str:
    fills = {m["cls"]: m["fill"] for m in FILL.finditer(svg)}
    lines = {m["line"]: (float(m["y"]), float(m["h"])) for m in LINE.finditer(svg)}

    def rects(m: re.Match[str]) -> str:
        top, height = lines[m["line"]]
        width = float(m["w"]) / len(m["chars"])
        out = []
        for i, ch in enumerate(m["chars"]):
            band = BLOCK_BANDS[ch]
            x = float(m["x"]) + i * width
            out.append(
                f'<rect fill="{fills.get(m["cls"], "#c5c8c6")}" x="{x:g}" y="{top + band.top * height:g}" '
                f'width="{width:g}" height="{band.height * height:g}" shape-rendering="crispEdges"/>'
            )
        return "".join(out)

    return TEXT.sub(rects, svg)
