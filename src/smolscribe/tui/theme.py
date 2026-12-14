from textual.theme import Theme

BACKGROUND = "#1e1e2e"
SURFACE = "#181825"
PANEL = "#313244"
FOREGROUND = "#cdd6f4"
MUTED = "#a6adc8"
DIM = "#6c7086"
ACCENT = "#cba6f7"
ACCENT_LIGHT = "#b4befe"
REC = "#f38ba8"
BOOKMARK = "#f9e2af"
SPEAKER = "#74c7ec"
WARNING = "#f9e2af"

THEME = Theme(
    name="smolscribe",
    primary=ACCENT,
    secondary=ACCENT_LIGHT,
    accent=ACCENT,
    warning=WARNING,
    error=REC,
    success="#a6e3a1",
    foreground=FOREGROUND,
    background=BACKGROUND,
    surface=SURFACE,
    panel=PANEL,
    dark=True,
)


def clock(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02}"
