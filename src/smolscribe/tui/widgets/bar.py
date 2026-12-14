from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Static


class TopBar(Horizontal):
    """One line: the title on the left and a status on the right (D17)."""

    DEFAULT_CSS = """
    TopBar { height: 1; padding: 0 2; background: $panel; }
    TopBar > #title { width: 1fr; color: $foreground; }
    TopBar > #status { width: auto; }
    """

    def __init__(self, title: str, status: Text | str = "") -> None:
        super().__init__()
        self._title = title
        self._status = status

    def compose(self) -> ComposeResult:
        yield Static(self._title, id="title")
        yield Static(self._status, id="status")

    def set_status(self, status: Text | str) -> None:
        self.query_one("#status", Static).update(status)
