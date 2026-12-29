from typing import ClassVar

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Footer, Static, TextArea

from smolscribe.config import Config
from smolscribe.tui.backend import Editor
from smolscribe.tui.screens.dialogs import Confirm
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.workers import call_screen


class PromptScreen(Screen[None]):
    """Edits the summary prompt file. The preview shows the message that goes with it, from the newest session
    with a transcript.
    """

    DEFAULT_CSS = """
    PromptScreen { background: $background; }
    PromptScreen #panes { height: 1fr; padding: 1 2 0 2; }
    PromptScreen #panes > Vertical { width: 1fr; }
    PromptScreen #panes > Vertical#right { margin: 0 0 0 2; }
    PromptScreen .heading { color: $text-muted; padding: 0 1; }
    PromptScreen TextArea {
        height: 1fr; border: round $panel; background: $background; padding: 0 1;
    }
    PromptScreen TextArea:focus { border: round $primary; }
    PromptScreen VerticalScroll { height: 1fr; border: round $panel; padding: 0 1; }
    PromptScreen VerticalScroll:focus { border: round $primary; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("ctrl+s", "save", "Save", priority=True),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, editor: Editor, settings: Config) -> None:
        super().__init__()
        self.editor = editor
        self.settings = settings
        self.saved = editor.prompt(settings)

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Prompt", Text(str(self.editor.prompt_file(self.settings)), colors.dim))
        with Horizontal(id="panes"):
            with Vertical():
                yield Static("Prompt", classes="heading")
                yield TextArea(self.saved, soft_wrap=True, tab_behavior="focus", classes="thin-scroll")
            with Vertical(id="right"):
                yield Static("Preview", id="preview-heading", classes="heading")
                with VerticalScroll(classes="thin-scroll"):
                    yield Static(id="preview")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one(TextArea).focus()
        self._preview(self.saved)

    @property
    def text(self) -> str:
        return self.query_one(TextArea).text

    def on_text_area_changed(self) -> None:
        dirty = self.text != self.saved
        path = Text(str(self.editor.prompt_file(self.settings)), colors.dim)
        self.query_one(TopBar).set_status(Text("Unsaved", colors.warning) if dirty else path)
        self._preview(self.text)

    @work(thread=True, exclusive=True)
    def _preview(self, text: str) -> None:
        found = self.editor.preview(self.settings, text)
        call_screen(self, self._show_preview, found)

    def _show_preview(self, found: tuple[str, str] | None) -> None:
        heading = self.query_one("#preview-heading", Static)
        body = self.query_one("#preview", Static)
        if found is None:
            heading.update("Preview")
            body.update(Text("No session with a transcript", colors.muted))
            return
        title, user = found
        heading.update(Text.assemble(("Preview  ", colors.muted), (title, colors.dim)))
        body.update(Text(user, colors.foreground))

    def action_save(self) -> None:
        # A priority key runs before the text area handles the keys typed just before it, so wait for the text area.
        self.query_one(TextArea).call_later(self._save)

    def _save(self) -> None:
        try:
            self.editor.save_prompt(self.settings, self.text)
        except OSError as error:
            self.notify(str(error), severity="error", timeout=20)
            return
        self.saved = self.text
        self.on_text_area_changed()
        self.notify("Saved")

    def _discard(self, yes: bool | None) -> None:
        if yes:
            self.dismiss(None)

    def action_back(self) -> None:
        if self.text == self.saved:
            self.dismiss(None)
            return
        self.app.push_screen(Confirm("Discard changes?", "", "discard", "keep editing"), self._discard)
