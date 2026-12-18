from collections import Counter
from datetime import date, timedelta

from rich.text import Text
from textual.color import Color
from textual.widget import Widget

from smolscribe.tui.theme import colors

EIGHTHS = " ▁▂▃▄▅▆▇█"
BAR = 3
GAP = 1
CELL = "■ "
DAY_LABEL_WIDTH = 4
DAY_LABELS = {0: "Mon", 2: "Wed", 4: "Fri"}


def blend(a: str, b: str, t: float) -> str:
    return Color.parse(a).blend(Color.parse(b), t).hex


def duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes}m"
    return f"{minutes // 60}h {minutes % 60:02}m"


def title(text: str) -> Text:
    return Text.assemble((text, f"bold {colors.muted}"))


def bar_cell(value: float, top: float, row: int, height: int) -> str:
    eighths = round(value / top * height * 8) if top else 0
    if value and not eighths:
        eighths = 1
    return EIGHTHS[max(0, min(8, eighths - row * 8))]


class WeekBars(Widget):
    DEFAULT_CSS = "WeekBars { height: 6; }"

    def __init__(self, days: list[float], today: date, id: str | None = None) -> None:
        super().__init__(id=id)
        self.days = days
        self.today = today

    def render(self) -> Text:
        height = max(1, self.content_size.height - 2)
        top = max(self.days)
        text = title("Recorded time, last 7 days")
        old = blend(colors.background, colors.accent, 0.55)
        for row in range(height - 1, -1, -1):
            text.append("\n")
            for i, value in enumerate(self.days):
                text.append(bar_cell(value, top, row, height) * BAR, colors.accent if i == 6 else old)
                text.append(" " * GAP)
        text.append("\n")
        for i in range(7):
            day = self.today - timedelta(days=6 - i)
            text.append(day.strftime("%a")[0].center(BAR), colors.accent if i == 6 else colors.dim)
            text.append(" " * GAP)
        return text


class NoteMap(Widget):
    DEFAULT_CSS = "NoteMap { height: 9; }"

    def __init__(self, notes: Counter[date], today: date, id: str | None = None) -> None:
        super().__init__(id=id)
        self.notes = notes
        self.today = today

    def weeks(self) -> int:
        return max(1, min(53, (self.content_size.width - DAY_LABEL_WIDTH) // len(CELL)))

    def render(self) -> Text:
        weeks = self.weeks()
        start = self.today - timedelta(days=self.today.weekday(), weeks=weeks - 1)
        shades = [colors.panel, *(blend(colors.panel, colors.accent, t) for t in (0.35, 0.6, 0.8, 1.0))]
        text = title("Notes per day")
        text.append("\n" + " " * DAY_LABEL_WIDTH + months(start, weeks), colors.dim)
        for weekday in range(7):
            text.append("\n" + DAY_LABELS.get(weekday, "").ljust(DAY_LABEL_WIDTH), colors.dim)
            for week in range(weeks):
                day = start + timedelta(weeks=week, days=weekday)
                if day > self.today:
                    break
                text.append(CELL, shades[min(self.notes[day], 4)])
        if self.content_size.height >= 11:
            text.append("\n\n" + " " * DAY_LABEL_WIDTH + "0 ", colors.dim)
            for shade in shades:
                text.append("■", shade)
            text.append(" 4+", colors.dim)
            count = self.notes[self.today]
            text.append("    Today  ", colors.dim)
            text.append(f"{count} {'note' if count == 1 else 'notes'}", colors.foreground)
        return text


def months(start: date, weeks: int) -> str:
    line = [" "] * (weeks * len(CELL))
    last = start.month
    free = 0
    for week in range(weeks):
        day = start + timedelta(weeks=week)
        at = week * len(CELL)
        if week == 0 or day.month != last:
            name = day.strftime("%b")
            if at >= free and at + len(name) <= len(line):
                line[at : at + len(name)] = name
                free = at + len(name) + 1
            last = day.month
    return "".join(line).rstrip()
