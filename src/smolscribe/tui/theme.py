from dataclasses import dataclass, fields

from textual.app import App
from textual.theme import Theme


@dataclass
class Palette:
    label: str
    background: str
    surface: str
    panel: str
    foreground: str
    muted: str
    dim: str
    accent: str
    accent_light: str
    rec: str
    bookmark: str
    speaker: str
    warning: str
    success: str
    dark: bool = True
    people: tuple[str, ...] = ()
    """One colour per speaker or voice, in the order that they first speak. Never `accent` (the user) or `muted`."""


THEMES = {
    "catppuccin-mocha": Palette(
        "Catppuccin Mocha", "#1e1e2e", "#181825", "#313244", "#cdd6f4", "#a6adc8", "#6c7086",
        "#cba6f7", "#b4befe", "#f38ba8", "#f9e2af", "#74c7ec", "#f9e2af", "#a6e3a1",
        people=(
            "#74c7ec", "#a6e3a1", "#fab387", "#f5c2e7", "#94e2d5",
            "#eba0ac", "#89b4fa", "#f2cdcd", "#89dceb", "#f9e2af",
        ),
    ),
    "catppuccin-macchiato": Palette(
        "Catppuccin Macchiato", "#24273a", "#1e2030", "#363a4f", "#cad3f5", "#a5adcb", "#6e738d",
        "#c6a0f6", "#b7bdf8", "#ed8796", "#eed49f", "#7dc4e4", "#eed49f", "#a6da95",
        people=(
            "#7dc4e4", "#a6da95", "#f5a97f", "#f5bde6", "#8bd5ca",
            "#ee99a0", "#8aadf4", "#f0c6c6", "#91d7e3", "#eed49f",
        ),
    ),
    "catppuccin-frappe": Palette(
        "Catppuccin Frappé", "#303446", "#292c3c", "#414559", "#c6d0f5", "#a5adce", "#737994",
        "#ca9ee6", "#babbf1", "#e78284", "#e5c890", "#85c1dc", "#e5c890", "#a6d189",
        people=(
            "#85c1dc", "#a6d189", "#ef9f76", "#f4b8e4", "#81c8be",
            "#ea999c", "#8caaee", "#eebebe", "#99d1db", "#e5c890",
        ),
    ),
    "catppuccin-latte": Palette(
        "Catppuccin Latte", "#eff1f5", "#e6e9ef", "#ccd0da", "#4c4f69", "#6c6f85", "#9ca0b0",
        "#8839ef", "#7287fd", "#d20f39", "#df8e1d", "#209fb5", "#df8e1d", "#40a02b", dark=False,
        people=(
            "#209fb5", "#40a02b", "#fe640b", "#ea76cb", "#179299",
            "#e64553", "#1e66f5", "#dd7878", "#04a5e5", "#df8e1d",
        ),
    ),
    "rose-pine": Palette(
        "Rosé Pine", "#191724", "#1f1d2e", "#26233a", "#e0def4", "#908caa", "#6e6a86",
        "#c4a7e7", "#ebbcba", "#eb6f92", "#f6c177", "#9ccfd8", "#f6c177", "#31748f",
        people=("#9ccfd8", "#ebbcba", "#31748f", "#eb6f92", "#f6c177"),
    ),
    "tokyo-night": Palette(
        "Tokyo Night", "#1a1b26", "#16161e", "#292e42", "#c0caf5", "#a9b1d6", "#565f89",
        "#bb9af7", "#7aa2f7", "#f7768e", "#e0af68", "#7dcfff", "#e0af68", "#9ece6a",
        people=(
            "#7dcfff", "#9ece6a", "#ff9e64", "#73daca", "#7aa2f7",
            "#f7768e", "#2ac3de", "#ff007c", "#1abc9c", "#e0af68",
        ),
    ),
    "classic": Palette(
        "smolscribe classic", "#08090b", "#0e1013", "#121418", "#eceef1", "#a3a9b3", "#6b717c",
        "#a78bfa", "#c4b5fd", "#fb7185", "#fbbf24", "#38bdf8", "#fbbf24", "#34d399",
        people=(
            "#38bdf8", "#34d399", "#fb923c", "#f472b6", "#2dd4bf",
            "#fb7185", "#60a5fa", "#a3e635", "#22d3ee", "#fbbf24",
        ),
    ),
}  # fmt: skip
DEFAULT_THEME = "catppuccin-mocha"

colors = Palette(**{f.name: getattr(THEMES[DEFAULT_THEME], f.name) for f in fields(Palette)})


def textual_theme(name: str) -> Theme:
    p = THEMES[name]
    return Theme(
        name=f"smolscribe-{name}",
        primary=p.accent,
        secondary=p.accent_light,
        accent=p.accent,
        warning=p.warning,
        error=p.rec,
        success=p.success,
        foreground=p.foreground,
        background=p.background,
        surface=p.surface,
        panel=p.panel,
        dark=p.dark,
    )


def use_theme(app: App, name: str) -> None:
    palette = THEMES[name]
    for f in fields(Palette):
        setattr(colors, f.name, getattr(palette, f.name))
    app.theme = f"smolscribe-{name}"


def person(index: int) -> str:
    return colors.people[index % len(colors.people)]


def clock(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02}"
