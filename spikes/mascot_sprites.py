"""Sprite data for the mascot spike. Pure data and small grid helpers, no deps.

A sprite is a list of equal-length strings. Each letter is a palette key:
    .  transparent      O  outline        B  body          H  body highlight
    S  body shade       E  eyes, mouth    R  blush         C  paper
    Y  pencil, sparkle  T  pencil tip     L  effect marks (sound, ink, zzz)
"""

Grid = list[str]

# Tailwind 400/300 tones on a near-black background, as on rundot.dev.
# Amber is smolscribe's own colour. Mint is rundot, violet is zoetty.
PALETTES: dict[str, dict[str, str]] = {
    "amber": {
        "O": "#78350f",
        "B": "#fbbf24",
        "H": "#fde68a",
        "S": "#d97706",
        "E": "#1c1917",
        "R": "#fb7185",
        "C": "#fef3c7",
        "Y": "#fcd34d",
        "T": "#f472b6",
        "L": "#fcd34d",
    },
    "mint": {
        "O": "#064e3b",
        "B": "#34d399",
        "H": "#a7f3d0",
        "S": "#059669",
        "E": "#052e16",
        "R": "#fb7185",
        "C": "#ecfdf5",
        "Y": "#fcd34d",
        "T": "#f472b6",
        "L": "#6ee7b7",
    },
    "violet": {
        "O": "#3b0764",
        "B": "#a78bfa",
        "H": "#ddd6fe",
        "S": "#7c3aed",
        "E": "#1e1b4b",
        "R": "#f472b6",
        "C": "#f5f3ff",
        "Y": "#fcd34d",
        "T": "#34d399",
        "L": "#c4b5fd",
    },
    "amber mono": {
        "O": "#451a03",
        "B": "#f59e0b",
        "H": "#fcd34d",
        "S": "#b45309",
        "E": "#1c1917",
        "R": "#d97706",
        "C": "#fef3c7",
        "Y": "#fde68a",
        "T": "#fde68a",
        "L": "#fbbf24",
    },
}

# --- Bodies -------------------------------------------------------------------

MOCHI = [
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

INKY = [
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
]

INKY_WIGGLE = [  # the last two rows, feet shifted
    "OSSOSBSOSBSOSO",
    ".OO.O.OO.O.OO.",
]

PIP = [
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
]

MINI = [
    "..OOOO..",
    ".OHBBBO.",
    "OBEBBEBO",
    "ORBEEBRO",
    ".OSSSSO.",
    "..O..O..",
]

BODIES = {"mochi": MOCHI, "inky": INKY, "pip": PIP, "mini": MINI}

# --- Grid helpers -------------------------------------------------------------


def canvas(w: int, h: int) -> Grid:
    return ["." * w for _ in range(h)]


def paste(base: Grid, top: Grid, y: int, x: int) -> Grid:
    """Draw top onto base at (y, x). Transparent pixels in top are skipped."""
    rows = [list(r) for r in base]
    for dy, line in enumerate(top):
        for dx, ch in enumerate(line):
            if ch != "." and 0 <= y + dy < len(rows) and 0 <= x + dx < len(rows[0]):
                rows[y + dy][x + dx] = ch
    return ["".join(r) for r in rows]


def dots(base: Grid, ch: str, points: list[tuple[int, int]]) -> Grid:
    for y, x in points:
        base = paste(base, [ch], y, x)
    return base


def eye_cols(body: Grid) -> list[int]:
    row = next(r for r in body if "E" in r and "EE" not in r)
    return [i for i, ch in enumerate(row) if ch == "E"]


def eye_rows(body: Grid) -> list[int]:
    return [i for i, r in enumerate(body) if "E" in r and "EE" not in r]


def closed_eyes(body: Grid) -> Grid:
    """A flat line on the lower eye row."""
    rows = eye_rows(body)
    out = list(body)
    for i in rows[:-1]:
        out[i] = body[i].replace("E", "B")
    return out


def happy_eyes(body: Grid) -> Grid:
    """^ ^ eyes: peak on the top eye row, feet on the row below."""
    rows, cols = eye_rows(body), eye_cols(body)
    out = list(body)
    for i in rows:
        out[i] = body[i].replace("E", "B")
    out = dots(out, "E", [(rows[0], c) for c in cols])
    return dots(out, "E", [(rows[0] + 1, c + d) for c in cols for d in (-1, 1)])


def squash(body: Grid) -> Grid:
    """One row shorter: drop a row from the middle, pad on top."""
    mid = len(body) // 2 + 1
    return ["." * len(body[0]), *body[:mid], *body[mid + 1 :]]


# --- Actions ------------------------------------------------------------------
# Each action is a list of (frame, ticks). One tick is 0.1 s. The action names
# map to what smolscribe is doing, like a Tamagotchi showing its mood.

PENCIL = ["....T", "...Y.", "..Y..", ".Y...", "E...."]
ZED = ["LLLL", "..L.", ".L..", "LLLL"]
SPARKLE = [".Y.", "YLY", ".Y."]
PAD_X, PAD_Y = 5, 3


def _stage(body: Grid, dy: int = 0) -> tuple[Grid, int, int]:
    h, w = len(body), len(body[0])
    grid = canvas(w + 2 * PAD_X, h + PAD_Y + 1)
    return paste(grid, body, PAD_Y + dy, PAD_X), PAD_Y + dy, PAD_X + w


def _arcs(grid: Grid, top: int, left: int, right: int, outer: bool) -> Grid:
    inner = [
        (top, right + 1),
        (top + 1, right + 2),
        (top + 2, right + 2),
        (top + 3, right + 1),
    ]
    pts = inner + [(y, left + right - 1 - x) for y, x in inner]
    if outer:
        far = [
            (top - 1, right + 3),
            *[(top + i, right + 4) for i in range(4)],
            (top + 4, right + 3),
        ]
        pts += far + [(y, left + right - 1 - x) for y, x in far]
    return dots(grid, "L", pts)


def frames_for(name: str) -> dict[str, Grid]:
    body = BODIES[name]
    base, top, right = _stage(body)
    eye = top + eye_rows(body)[0]
    bottom = len(base) - 1
    paper = paste(
        canvas(len(base[0]), len(base)), ["C" * (PAD_X + 2)], bottom, right - 2
    )
    frames = {
        "idle": base,
        "blink": _stage(closed_eyes(body))[0],
        "squash": _stage(squash(body))[0],
        "listen1": _arcs(base, eye, PAD_X, right, outer=False),
        "listen2": _arcs(base, eye, PAD_X, right, outer=True),
        "sleep1": paste(_stage(closed_eyes(body))[0], ZED, 0, right - 1),
        "sleep2": paste(_stage(closed_eyes(body))[0], ZED, 1, right + 1),
        "cheer": paste(
            paste(_stage(happy_eyes(body), dy=-2)[0], SPARKLE, 1, PAD_X - 4),
            SPARKLE,
            3,
            right + 1,
        ),
    }
    for n in range(1, 4):
        frames[f"think{n}"] = dots(
            base, "L", [(1, right - 3 + 2 * i) for i in range(n)]
        )
        inked = dots(paper, "L", [(bottom, right - 1 + i) for i in range(2 * n)])
        shift = n % 2
        frames[f"write{n}"] = paste(
            paste(inked, base, 0, 0), PENCIL, bottom - 5, right - 4 + shift
        )
    if name == "inky":
        frames["squash"] = (
            base[: top + len(body) - 2] + INKY_WIGGLE + base[top + len(body) :]
        )
    return frames


ACTIONS: dict[str, list[tuple[str, int]]] = {
    "idle": [
        ("idle", 25),
        ("blink", 2),
        ("idle", 6),
        ("squash", 3),
        ("idle", 3),
        ("squash", 3),
    ],
    "listening": [("listen1", 4), ("listen2", 4), ("idle", 3), ("blink", 1)],
    "writing": [("write1", 3), ("write2", 3), ("write3", 3), ("write2", 2)],
    "thinking": [("think1", 5), ("think2", 5), ("think3", 6), ("idle", 3)],
    "sleeping": [("sleep1", 8), ("sleep2", 8)],
    "done": [("cheer", 4), ("idle", 3), ("cheer", 4), ("squash", 3)],
}

SPRITES: dict[str, dict[str, Grid]] = {
    name: frames_for(name) for name in BODIES if name != "mini"
}
SPRITES["mini"] = {"idle": MINI, "blink": closed_eyes(MINI), "squash": squash(MINI)}

# One-line text faces per frame, for a footer or status bar.
FACES = {
    "idle": "(˘ᵕ˘)",
    "blink": "(-ᵕ-)",
    "squash": "(˘ᵕ˘)",
    "listen1": "(˘ᵕ˘)♪",
    "listen2": "(˘ᵕ˘)♫",
    "write1": "(˘ᵕ˘)✎",
    "write2": "(˘ᵕ˘)✎.",
    "write3": "(˘ᵕ˘)✎..",
    "think1": "(˘ᵕ˘).",
    "think2": "(˘ᵕ˘)..",
    "think3": "(˘ᵕ˘)...",
    "sleep1": "(-ᵕ-)z",
    "sleep2": "(-ᵕ-)zZ",
    "cheer": "(^ᵕ^)✧",
}
