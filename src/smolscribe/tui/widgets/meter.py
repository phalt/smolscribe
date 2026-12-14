from collections import deque

from rich.text import Text

from smolscribe.tui.theme import colors

BARS = "▁▂▃▄▅▆▇█"
WIDTH = 8


class Meter:
    """The last few levels of one channel, drawn as a small bar graph."""

    def __init__(self, label: str, colour: str) -> None:
        self.label = label
        self.colour = colour
        self._levels: deque[float] = deque([0.0] * WIDTH, maxlen=WIDTH)

    def add(self, level: float) -> None:
        self._levels.append(min(1.0, max(0.0, level)))

    def render(self) -> Text:
        bars = "".join(BARS[round(level * (len(BARS) - 1))] for level in self._levels)
        return Text.assemble((f"{self.label} ", colors.dim), (bars, self.colour))
