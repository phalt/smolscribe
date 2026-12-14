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


THEMES = {
    "catppuccin-mocha": Palette(
        "Catppuccin Mocha", "#1e1e2e", "#181825", "#313244", "#cdd6f4", "#a6adc8", "#6c7086",
        "#cba6f7", "#b4befe", "#f38ba8", "#f9e2af", "#74c7ec", "#f9e2af", "#a6e3a1",
    ),
    "catppuccin-macchiato": Palette(
        "Catppuccin Macchiato", "#24273a", "#1e2030", "#363a4f", "#cad3f5", "#a5adcb", "#6e738d",
        "#c6a0f6", "#b7bdf8", "#ed8796", "#eed49f", "#7dc4e4", "#eed49f", "#a6da95",
    ),
    "catppuccin-frappe": Palette(
        "Catppuccin Frappé", "#303446", "#292c3c", "#414559", "#c6d0f5", "#a5adce", "#737994",
        "#ca9ee6", "#babbf1", "#e78284", "#e5c890", "#85c1dc", "#e5c890", "#a6d189",
    ),
    "catppuccin-latte": Palette(
        "Catppuccin Latte", "#eff1f5", "#e6e9ef", "#ccd0da", "#4c4f69", "#6c6f85", "#9ca0b0",
        "#8839ef", "#7287fd", "#d20f39", "#df8e1d", "#209fb5", "#df8e1d", "#40a02b", dark=False,
    ),
    "rose-pine": Palette(
        "Rosé Pine", "#191724", "#1f1d2e", "#26233a", "#e0def4", "#908caa", "#6e6a86",
        "#c4a7e7", "#ebbcba", "#eb6f92", "#f6c177", "#9ccfd8", "#f6c177", "#31748f",
    ),
    "tokyo-night": Palette(
        "Tokyo Night", "#1a1b26", "#16161e", "#292e42", "#c0caf5", "#a9b1d6", "#565f89",
        "#bb9af7", "#7aa2f7", "#f7768e", "#e0af68", "#7dcfff", "#e0af68", "#9ece6a",
    ),
    "classic": Palette(
        "smolscribe classic", "#08090b", "#0e1013", "#121418", "#eceef1", "#a3a9b3", "#6b717c",
        "#a78bfa", "#c4b5fd", "#fb7185", "#fbbf24", "#38bdf8", "#fbbf24", "#34d399",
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


def clock(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02}"
