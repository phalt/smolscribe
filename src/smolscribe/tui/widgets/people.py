from rich.text import Text
from textual.widget import Widget

from smolscribe.sessions import Person
from smolscribe.tui.screens.sessions import fit
from smolscribe.tui.theme import colors, person
from smolscribe.tui.widgets.charts import duration, title

HEADING = "People, last 30 days"
NAME = 10
MIN_NAME = 6
COUNT = 4
TALK = 7
MIN_BAR = 3
MAX_BAR = 30
PARTS = " ▏▎▍▌▋▊▉"


class People(Widget):
    def __init__(self, people: list[Person], id: str | None = None) -> None:
        super().__init__(id=id)
        self.people = people

    def render(self) -> Text:
        width = self.content_size.width
        rows = max(0, self.content_size.height - 1)
        shown = self.people[:rows]
        text = title(HEADING if width >= len(HEADING) else "People")
        if not shown:
            text.append("\nNo named speakers", colors.dim)
            return text
        top = max(p.seconds for p in shown) or 1
        wide = width >= MIN_NAME + COUNT + TALK + MIN_BAR
        name = min(NAME, width - COUNT - (TALK + MIN_BAR if wide else 0))
        bar = min(MAX_BAR, width - name - COUNT - TALK)
        for i, p in enumerate(shown):
            text.append("\n")
            text.append(fit(p.name, name), person(i))
            if wide:
                text.append(_bar(p.seconds / top, bar), person(i))
            text.append(f"{p.sessions:>{COUNT - 1}} ", colors.muted)
            if wide:
                text.append(duration(p.seconds).rjust(TALK), colors.dim)
        return text


def _bar(share: float, width: int) -> str:
    eighths = max(1, round(share * width * 8))
    full, part = divmod(eighths, 8)
    return ("█" * full + (PARTS[part] if part else "")).ljust(width)
