"""The pixels of Smol: the bodies, and the frames that the actions use (D17, D40)."""

Grid = list[str]

# Each letter is a palette key. "." is empty.
# O outline, B body, H highlight, S shade, E eyes and mouth, R blush,
# C paper, Y pencil and sparkle, T pencil tip, L marks (sound, ink, zzz, dots).
# A digit is a fixed colour for an item or a surprise. See FIXED in smol.py.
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
PENCIL = ["....T", "...Y.", "..Y..", ".Y...", "E...."]
ZED = ["LLLL", "..L.", ".L..", "LLLL"]
SPARKLE = [".Y.", "YLY", ".Y."]
PAD_X, PAD_Y = 5, 3
HEADROOM = 4
"""The extra rows at the top of a tall frame, for a hat or a surprise."""
WIDTH = len(BODIES["blob"][0]) + 2 * PAD_X
HEIGHT = len(BODIES["blob"]) + PAD_Y + 1


def paste(base: Grid, top: Grid, y: int, x: int) -> Grid:
    rows = [list(row) for row in base]
    for dy, line in enumerate(top):
        for dx, ch in enumerate(line):
            if ch != "." and 0 <= y + dy < len(rows) and 0 <= x + dx < len(rows[0]):
                rows[y + dy][x + dx] = ch
    return ["".join(row) for row in rows]


def _dots(base: Grid, ch: str, points: list[tuple[int, int]]) -> Grid:
    for y, x in points:
        base = paste(base, [ch], y, x)
    return base


def eye_rows(body: Grid) -> list[int]:
    return [i for i, row in enumerate(body) if "E" in row and "EE" not in row]


def closed_eyes(body: Grid) -> Grid:
    """A flat line on the lowest eye row. A mini body has one eye row, so its eyes turn to shade."""
    rows = eye_rows(body)
    out = list(body)
    if len(rows) == 1:
        out[rows[0]] = body[rows[0]].replace("E", "S")
    for row in rows[:-1]:
        out[row] = body[row].replace("E", "B")
    return out


def happy_eyes(body: Grid) -> Grid:
    rows = eye_rows(body)
    cols = [i for i, ch in enumerate(body[rows[0]]) if ch == "E"]
    out = list(body)
    for row in rows:
        out[row] = body[row].replace("E", "B")
    out = _dots(out, "E", [(rows[0], c) for c in cols])
    return _dots(out, "E", [(rows[0] + 1, c + d) for c in cols for d in (-1, 1)])


def _squash(body: Grid) -> Grid:
    mid = len(body) // 2 + 1
    return ["." * len(body[0]), *body[:mid], *body[mid + 1 :]]


def box(body: Grid) -> tuple[int, int]:
    return len(body[0]) + 2 * PAD_X, len(body) + PAD_Y + 1


def stage(body: Grid, dy: int = 0) -> Grid:
    width, height = box(body)
    return paste(["." * width] * height, body, PAD_Y + dy, PAD_X)


def tall(grid: Grid) -> Grid:
    return ["." * len(grid[0])] * HEADROOM + grid


def _arcs(grid: Grid, top: int, right: int, outer: bool) -> Grid:
    left = PAD_X
    inner = [(top, right + 1), (top + 1, right + 2), (top + 2, right + 2), (top + 3, right + 1)]
    points = inner + [(y, left + right - 1 - x) for y, x in inner]
    if outer:
        far = [(top - 1, right + 3), *[(top + i, right + 4) for i in range(4)], (top + 4, right + 3)]
        points += far + [(y, left + right - 1 - x) for y, x in far]
    return _dots(grid, "L", points)


def _frames(body: Grid, octopus: bool = False) -> dict[str, Grid]:
    width, height = box(body)
    base = stage(body)
    asleep = stage(closed_eyes(body))
    eyes = PAD_Y + eye_rows(body)[0]
    right, bottom = PAD_X + len(body[0]), height - 1
    paper = paste(["." * width] * height, ["C" * (PAD_X + 2)], bottom, right - 2)
    frames = {
        "idle": base,
        "blink": asleep,
        "happy": stage(happy_eyes(body)),
        "squash": stage(_squash(body)),
        "listen1": _arcs(base, eyes, right, outer=False),
        "listen2": _arcs(base, eyes, right, outer=True),
        "sleep1": paste(asleep, ZED, 0, right - 1),
        "sleep2": paste(asleep, ZED, 1, right + 1),
        "cheer": paste(paste(stage(happy_eyes(body), dy=-2), SPARKLE, 1, PAD_X - 4), SPARKLE, 3, right + 1),
    }
    if octopus and len(body) > len(OCTOPUS_SQUASH) + 4:
        frames["squash"] = paste(base, OCTOPUS_SQUASH, PAD_Y + len(body) - 2, PAD_X)
    for n in range(1, 4):
        frames[f"think{n}"] = _dots(base, "L", [(1, right - 3 + 2 * i) for i in range(n)])
        inked = _dots(paper, "L", [(bottom, right - 1 + i) for i in range(2 * n)])
        frames[f"write{n}"] = paste(paste(inked, base, 0, 0), PENCIL, bottom - 5, right - 4 + n % 2)
    return frames


SPRITES = {(name, "normal"): _frames(body, name == "octopus") for name, body in BODIES.items()}
SPRITES |= {(name, "mini"): _frames(body) for name, body in MINI_BODIES.items()}
FRAMES = SPRITES["blob", "normal"]
