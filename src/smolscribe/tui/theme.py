from collections.abc import Mapping
from dataclasses import fields

from textual.app import App
from textual.theme import Theme

from smolscribe.config import DEFAULT_THEME, THEMES, Palette

colors = Palette(**{f.name: getattr(THEMES[DEFAULT_THEME], f.name) for f in fields(Palette)})


def _textual_theme(name: str, p: Palette) -> Theme:
    return Theme(
        name=name,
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


def use_theme(app: App, name: str, themes: Mapping[str, Palette] = THEMES) -> None:
    if name not in themes:
        name, themes = DEFAULT_THEME, THEMES
    palette = themes[name]
    for f in fields(Palette):
        setattr(colors, f.name, getattr(palette, f.name))
    registered = f"smolscribe-{name}"
    app.register_theme(_textual_theme(registered, palette))
    app.theme = registered
    app.mutate_reactive(App.theme)


def person(index: int) -> str:
    return colors.people[index % len(colors.people)]


def clock(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02}"
