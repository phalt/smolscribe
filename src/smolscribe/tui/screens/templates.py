from dataclasses import replace
from typing import ClassVar

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Footer, OptionList, Static
from textual.widgets.option_list import Option

from smolscribe.config import Config, FormatError
from smolscribe.tui.backend import Editor
from smolscribe.tui.paths import PathSuggester
from smolscribe.tui.screens.dialogs import TextPrompt
from smolscribe.tui.screens.picker import Picker
from smolscribe.tui.theme import colors
from smolscribe.tui.widgets.bar import TopBar


class TemplatesScreen(Screen[Config | None]):
    """Lists the templates and shows the highlighted one with a sample session. Gives back the saved config after
    a seed, so the settings screen can take the new folder and profiles.
    """

    DEFAULT_CSS = """
    TemplatesScreen { background: $background; }
    TemplatesScreen #panes { height: 1fr; padding: 1 2 0 2; }
    TemplatesScreen #left { width: 30; background: $background; }
    TemplatesScreen #right { width: 1fr; margin: 0 0 0 2; background: $background; }
    TemplatesScreen .heading { color: $text-muted; padding: 0 1; }
    TemplatesScreen OptionList, TemplatesScreen OptionList:focus {
        height: 1fr; border: round $primary; background: $background; padding: 0;
    }
    TemplatesScreen OptionList > .option-list--option { padding: 0 1; }
    TemplatesScreen OptionList > .option-list--option-highlighted { background: $panel; text-style: bold; }
    TemplatesScreen VerticalScroll { height: 1fr; border: round $panel; padding: 0 1; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("a", "append", "Append"),
        Binding("w", "write", "Write"),
        Binding("s", "seed", "Seed"),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, editor: Editor, settings: Config) -> None:
        super().__init__()
        self.editor = editor
        self.settings = settings
        self.append = False
        self.seeded: Config | None = None

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Templates", Text(self.settings.general.templates_dir, colors.dim))
        with Horizontal(id="panes"):
            with Vertical(id="left"):
                yield Static("Templates", classes="heading")
                yield OptionList()
            with Vertical(id="right"):
                yield Static(id="preview-heading", classes="heading")
                with VerticalScroll(classes="thin-scroll"):
                    yield Static(id="preview")
        yield Footer()

    def on_mount(self) -> None:
        self._fill()
        self.query_one(OptionList).focus()

    def _fill(self, keep: str | None = None) -> None:
        options = self.query_one(OptionList)
        options.clear_options()
        for name, own in self.editor.template_list(self.settings):
            label = Text(name) if own else Text.assemble(name, ("  built-in", colors.dim))
            options.add_option(Option(label, name))
        names = [o.id for o in options.options]
        options.highlighted = names.index(keep) if keep in names else 0
        self._preview()

    @property
    def template(self) -> str | None:
        options = self.query_one(OptionList)
        return None if options.highlighted is None else options.get_option_at_index(options.highlighted).id

    def on_option_list_option_highlighted(self, _: OptionList.OptionHighlighted) -> None:
        self._preview()

    def _preview(self) -> None:
        name = self.template
        if name is None:
            return
        heading = "Preview · append" if self.append else "Preview"
        self.query_one("#preview-heading", Static).update(heading)
        try:
            text = Text(self.editor.render_template(self.settings, name, append=self.append))
        except ValueError as error:
            text = Text(str(error), colors.rec)
        self.query_one("#preview", Static).update(text)

    def action_append(self) -> None:
        self.append = not self.append
        self._preview()

    def action_write(self) -> None:
        name = self.template
        if name is None:
            return
        folders = self.editor.folders(self.settings)
        picker = Picker("Write preview to", folders, self.settings.general.default_folder, new=True)

        def picked(folder: str | None) -> None:
            if folder is not None:
                self._write(name, folder)

        self.app.push_screen(picker, picked)

    @work(thread=True, exclusive=True)
    def _write(self, name: str, folder: str) -> None:
        try:
            path = self.editor.write_template(self.settings, name, folder.strip("/"), append=self.append)
        except (ValueError, OSError) as error:
            self.app.call_from_thread(self.notify, str(error), severity="error", timeout=20)
            return
        self.app.call_from_thread(self.notify, f"Wrote {path}")

    def action_seed(self) -> None:
        general = self.settings.general
        folder = general.templates_dir
        if folder == "templates":
            folder = f"{general.vault.rstrip('/')}/Templates"
        suggester = PathSuggester(self.editor.config_folder())
        prompt = TextPrompt("Seed templates", "Folder", value=folder, suggester=suggester)
        self.app.push_screen(prompt, self._seed)

    def _seed(self, folder: str | None) -> None:
        saved = seed(self, self.editor, folder) if folder else None
        if saved is None:
            return
        self.seeded = saved
        self.settings = with_templates(self.settings, saved)
        self.query_one(TopBar).set_status(Text(saved.general.templates_dir, colors.dim))
        self._fill(keep=self.template)

    def action_back(self) -> None:
        self.dismiss(self.seeded)


def with_templates(draft: Config, saved: Config) -> Config:
    general = replace(draft.general, templates_dir=saved.general.templates_dir)
    profiles = {
        name: replace(p, template=saved.profiles[name].template) if name in saved.profiles else p
        for name, p in draft.profiles.items()
    }
    return replace(draft, general=general, profiles=profiles)


def seed(screen: Screen, editor: Editor, folder: str) -> Config | None:
    """Seeds `folder` and tells the result. Returns the saved config, or None after an error."""
    try:
        seeded, saved = editor.seed_templates(folder)
    except (FormatError, OSError) as error:
        screen.notify(str(error), severity="error", timeout=20)
        return None
    screen.notify(f"Copied {len(seeded.copied)}  Kept {len(seeded.skipped)}")
    return saved
