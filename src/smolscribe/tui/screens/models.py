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
from smolscribe.tui.screens.dialogs import ConfirmDelete
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.workers import call_screen

NAME_WIDTH = 26
LANGUAGES_WIDTH = 14


class ModelsScreen(Screen[bool]):
    """Model setup (D18). Enter uses the highlighted model and downloads it first when it is not on disk. `d` deletes
    a model that is on disk and not in use. Returns True when the model in the config is on disk.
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
        Binding("d", "delete", "Delete"),
        Binding("escape", "back", "Back"),
        Binding("escape", "cancel", "Cancel"),
    ]

    def __init__(self, models: Models) -> None:
        super().__init__()
        self.models = models
        self.download: Download | None = None
        self.downloading: AsrModel | None = None
        self.cancelled = False
        self.rows: list[AsrModel] = []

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

    def on_mount(self) -> None:
        self._status()

    def _options(self) -> list[Option]:
        self.rows = self.models.options()
        return [Option(_row(m, m.repo == self.models.current), m.repo) for m in self.rows]

    def _refresh(self) -> None:
        options = self.query_one(OptionList)
        highlighted = options.highlighted
        options.clear_options()
        options.add_options(self._options())
        options.highlighted = highlighted
        self._status()
        self.refresh_bindings()

    def _status(self) -> None:
        used = sum(m.size for m in self.rows if m.installed)
        self.query_one(TopBar).set_status(
            Text.assemble(("On disk ", colors.dim), (_size(used) or "0 GB", colors.muted))
        )

    @property
    def highlighted(self) -> AsrModel | None:
        highlighted = self.query_one(OptionList).highlighted
        return None if highlighted is None else self.rows[highlighted]

    def on_option_list_option_highlighted(self, _: OptionList.OptionHighlighted) -> None:
        self.refresh_bindings()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if self.download is None:
            self.action_use()

    def action_use(self) -> None:
        model = self.highlighted
        if model is None:
            return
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
                if not call_screen(self, self._progress, step.done, step.total):
                    download.cancel()
        except RuntimeError as error:
            call_screen(self, self._finish, str(error))
        else:
            call_screen(self, self._finish, None)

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

    def action_delete(self) -> None:
        model = self.highlighted
        if model is None or not self._can_delete(model):
            return
        confirm = ConfirmDelete("Delete model?", model.name, _size(model.size))
        self.app.push_screen(confirm, lambda yes: self._delete(model) if yes else None)

    def _delete(self, model: AsrModel) -> None:
        try:
            freed = self.models.delete(model.repo)
        except OSError as error:
            self.notify(str(error), severity="error", timeout=20)
        else:
            self.notify(f"Deleted {model.name}: {_size(freed) or '0 GB'}", timeout=6)
        self._refresh()

    def _can_delete(self, model: AsrModel) -> bool:
        return model.installed and model.repo != self.models.current

    def action_back(self) -> None:
        self.dismiss(self.models.ready())

    def action_cancel(self) -> None:
        if self.download is not None:
            self.cancelled = True
            self.download.cancel()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        downloading = self.download is not None
        if action == "cancel":
            return downloading
        if action == "delete":
            model = None if downloading else self.highlighted
            return model is not None and self._can_delete(model)
        if action == "use":
            model = self.highlighted
            return not downloading and not (model is not None and model.kind == "voices" and model.installed)
        return not downloading


def _head() -> Text:
    return Text.assemble(
        ("  " + "Model".ljust(NAME_WIDTH), colors.dim),
        ("Languages".ljust(LANGUAGES_WIDTH), colors.dim),
        ("Size", colors.dim),
    )


def _row(model: AsrModel, current: bool) -> Text:
    return Text.assemble(
        ("◆ " if current else "  ", colors.accent),
        (
            _fit(model.name, NAME_WIDTH - 1).ljust(NAME_WIDTH),
            f"bold {colors.foreground}" if current else colors.foreground,
        ),
        (model.languages.ljust(LANGUAGES_WIDTH), colors.muted),
        (_size(model.size).rjust(6), colors.muted),
        ("   ✓" if model.installed else "", colors.accent),
    )


def _size(size: int) -> str:
    if not size:
        return ""
    return f"{size / 1e6:.0f} MB" if size < 1e8 else f"{size / 1e9:.1f} GB"


def _bytes(done: int, total: int) -> Text:
    if total and total < 1e8:
        return Text(f"{done / 1e6:.0f} / {total / 1e6:.0f} MB", colors.muted)
    return Text(f"{done / 1e9:.1f} / {total / 1e9:.1f} GB" if total else f"{done / 1e9:.1f} GB", colors.muted)


def _fit(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"
