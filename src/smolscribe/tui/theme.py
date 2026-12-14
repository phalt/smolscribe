"""Colours from D17: Tailwind 400 tones on #08090b, with violet as the accent."""

from textual.theme import Theme

BACKGROUND = "#08090b"
SURFACE = "#0e1013"
PANEL = "#121418"
FOREGROUND = "#eceef1"
MUTED = "#a3a9b3"
DIM = "#6b717c"
ACCENT = "#a78bfa"
ACCENT_LIGHT = "#c4b5fd"
REC = "#fb7185"
BOOKMARK = "#fbbf24"
SPEAKER = "#38bdf8"
WARNING = "#fbbf24"

THEME = Theme(
    name="smolscribe",
    primary=ACCENT,
    secondary=ACCENT_LIGHT,
    accent=ACCENT,
    warning=WARNING,
    error=REC,
    success="#34d399",
    foreground=FOREGROUND,
    background=BACKGROUND,
    surface=SURFACE,
    panel=PANEL,
    dark=True,
)


def clock(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02}"
