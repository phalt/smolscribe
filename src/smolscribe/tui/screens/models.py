from typing import ClassVar

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Middle, Vertical
from textual.screen import Screen
from textual.widgets import Footer, OptionList, ProgressBar, Static
from textual.widgets.option_list import Option

from smolscribe.model import AsrModel
from smolscribe.tui.backend import Download, Models
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar

NAME_WIDTH = 26
LANGUAGES_WIDTH = 14


class ModelsScreen(Screen[bool]):
    """Model setup (D18). Enter uses the highlighted model and downloads it first when it is not on disk. Returns
    True when the model in the config is on disk.
    """

    DEFAULT_CSS = """
    ModelsScreen { background: $background; }
    ModelsScreen #card { width: 72; height: auto; border: round $primary; padding: 1 3; background: $background; }
    ModelsScreen #head { padding: 0 2; }
    ModelsScreen OptionList, ModelsScreen OptionList:focus {
        height: auto; border: none; background: $background; padding: 0;
    }
    ModelsScreen OptionList > .option-list--option { padding: 0 2; background: $background; }
    ModelsScreen OptionList > .option-list--option-highlighted,
    ModelsScreen OptionList:focus > .option-list--option-highlighted { background: $panel; text-style: none; }
    ModelsScreen #download { height: auto; padding: 1 2 0 2; display: none; }
    ModelsScreen #download.on { display: block; }
    ModelsScreen #download.ended ProgressBar, ModelsScreen #download.ended #bytes { display: none; }
    ModelsScreen ProgressBar { width: 1fr; height: 1; margin: 1 0 0 0; }
    ModelsScreen ProgressBar > Horizontal { width: 1fr; }
    ModelsScreen Bar { width: 1fr; }
    ModelsScreen Bar > .bar--bar, ModelsScreen Bar > .bar--complete { color: $primary; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("enter", "use", "Use", priority=True),
        Binding("escape", "back", "Back"),
        Binding("escape", "cancel", "Cancel"),
    ]

    def __init__(self, models: Models) -> None:
        super().__init__()
        self.models = models
        self.download: Download | None = None
        self.downloading: AsrModel | None = None
        self.cancelled = False

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Models")
        with Middle(), Center(), Vertical(id="card"):
            yield Static(_head(), id="head")
            yield OptionList(*self._options())
            with Vertical(id="download"):
                yield Static(id="label")
                yield ProgressBar(show_eta=False, show_percentage=True)
                yield Static(id="bytes")
        yield Footer()

    def _options(self) -> list[Option]:
        return [Option(_row(m, m.repo == self.models.current), m.repo) for m in self.models.options()]

    def _refresh(self) -> None:
        options = self.query_one(OptionList)
        highlighted = options.highlighted
        options.clear_options()
        options.add_options(self._options())
        options.highlighted = highlighted

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if self.download is None:
            self.action_use()

    def action_use(self) -> None:
        options = self.query_one(OptionList)
        if options.highlighted is None:
            return
        repo = options.get_option_at_index(options.highlighted).id
        model = next(m for m in self.models.options() if m.repo == repo)
        if model.installed:
            self._use(model)
        else:
            self._start(model)

    def _use(self, model: AsrModel) -> None:
        self.models.use(model.repo)
        self._refresh()

    def _start(self, model: AsrModel) -> None:
        self.downloading = model
        self.cancelled = False
        self.download = self.models.download(model.repo)
        self.query_one("#label", Static).update(
            Text.assemble(("Downloading ", colors.muted), (model.name, colors.foreground))
        )
        self.query_one(ProgressBar).update(total=model.size or None, progress=0)
        self.query_one("#bytes", Static).update(_bytes(0, model.size))
        self.query_one("#download").set_classes("on")
        self.refresh_bindings()
        self._run(self.download)

    @work(thread=True, exclusive=True)
    def _run(self, download: Download) -> None:
        try:
            for step in download.progress():
                self.app.call_from_thread(self._progress, step.done, step.total)
        except RuntimeError as error:
            self.app.call_from_thread(self._finish, str(error))
        else:
            self.app.call_from_thread(self._finish, None)

    def _progress(self, done: int, total: int) -> None:
        self.query_one(ProgressBar).update(total=total or None, progress=done)
        self.query_one("#bytes", Static).update(_bytes(done, total))

    def _finish(self, error: str | None) -> None:
        model = self.downloading
        self.download = self.downloading = None
        self.refresh_bindings()
        if model is None:
            return
        self.query_one("#download").add_class("ended")
        label = self.query_one("#label", Static)
        if error is not None:
            label.update(Text.assemble(("Download failed ", colors.rec), (model.name, colors.foreground)))
            self.notify(error, severity="error", timeout=20)
        elif self.cancelled:
            label.update(Text.assemble(("Cancelled ", colors.muted), (model.name, colors.foreground)))
        else:
            label.update(Text.assemble(("✓ Downloaded ", colors.accent), (model.name, colors.foreground)))
            self._use(model)

    def action_back(self) -> None:
        self.dismiss(self.models.ready())

    def action_cancel(self) -> None:
        if self.download is not None:
            self.cancelled = True
            self.download.cancel()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        downloading = self.download is not None
        return downloading if action == "cancel" else not downloading


def _head() -> Text:
    return Text.assemble(
        ("  " + "Model".ljust(NAME_WIDTH), colors.dim),
        ("Languages".ljust(LANGUAGES_WIDTH), colors.dim),
        ("Size", colors.dim),
    )


def _row(model: AsrModel, current: bool) -> Text:
    return Text.assemble(
        ("◆ " if current else "  ", colors.accent),
        (model.name.ljust(NAME_WIDTH), f"bold {colors.foreground}" if current else colors.foreground),
        (model.languages.ljust(LANGUAGES_WIDTH), colors.muted),
        (_size(model.size).rjust(6), colors.muted),
        ("   ✓" if model.installed else "", colors.accent),
    )


def _size(size: int) -> str:
    return f"{size / 1e9:.1f} GB" if size else ""


def _bytes(done: int, total: int) -> Text:
    return Text(f"{done / 1e9:.1f} / {total / 1e9:.1f} GB" if total else f"{done / 1e9:.1f} GB", colors.muted)
