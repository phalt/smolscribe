import re
from dataclasses import replace
from pathlib import Path
from typing import ClassVar

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Horizontal, Middle, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widget import Widget
from textual.widgets import Footer, OptionList, Static
from textual.widgets.option_list import Option

from smolscribe.config import Config, DictionaryConfig, FormatError, Profile
from smolscribe.tui.backend import Editor, Models
from smolscribe.tui.paths import PathSuggester
from smolscribe.tui.screens.dialogs import Confirm, TextPrompt
from smolscribe.tui.screens.dictionary import DictionaryScreen
from smolscribe.tui.screens.models import ModelsScreen
from smolscribe.tui.screens.picker import Picker
from smolscribe.tui.screens.prompts import PromptScreen
from smolscribe.tui.screens.settings_fields import (
    CHOICES,
    FIELDS,
    HIDDEN,
    PROFILE_FIELDS,
    SECTIONS,
    help_for,
    item_choices,
    shown,
    value_at,
    with_value,
)
from smolscribe.tui.screens.templates import TemplatesScreen, seed, with_templates
from smolscribe.tui.theme import colors, use_theme
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.widgets.field import Field
from smolscribe.tui.widgets.smol import Smol, use_mascot


class SettingsScreen(Screen[None]):
    """Edits a copy of the config. `ctrl+s` checks it with the config parser and saves it with a backup."""

    DEFAULT_CSS = """
    SettingsScreen { background: $background; }
    SettingsScreen #card { width: 88; height: 22; border: round $primary; padding: 1 2; background: $background; }
    SettingsScreen OptionList, SettingsScreen OptionList:focus {
        width: 20; height: 1fr; border: none; background: $background; padding: 0; margin: 0 2 0 0;
    }
    SettingsScreen OptionList > .option-list--option { padding: 0 1; background: $background; }
    SettingsScreen OptionList > .option-list--option-highlighted { background: $background; text-style: bold; }
    SettingsScreen OptionList:focus > .option-list--option-highlighted { background: $panel; text-style: bold; }
    SettingsScreen #right { width: 1fr; height: 1fr; }
    SettingsScreen #fields { height: auto; max-height: 15; }
    SettingsScreen.-medium #card { height: 24; }
    SettingsScreen.-medium #fields { max-height: 17; }
    SettingsScreen #help { padding: 1 1 0 1; color: $text-muted; }
    SettingsScreen .heading { padding: 1 1 0 1; color: $text-muted; }
    SettingsScreen .heading.first { padding: 0 1; }
    SettingsScreen #fields Smol { margin: 1 0 0 1; }
    """
    VERTICAL_BREAKPOINTS = [(0, "-short"), (30, "-medium")]
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("down", "move(1)", "Move", key_display="↑↓", priority=True),
        Binding("up", "move(-1)", "Move", show=False, priority=True),
        Binding("right", "enter_fields", show=False),
        Binding("left", "enter_sections", show=False),
        Binding("enter", "change", "Change"),
        Binding("a", "add_profile", "Add profile"),
        Binding("x", "delete_profile", "Delete profile"),
        Binding("ctrl+s", "save", "Save", priority=True),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, editor: Editor, models: Models, settings: Config) -> None:
        super().__init__()
        self.editor = editor
        self.models = models
        self.saved = settings
        self.draft = settings
        self.themes, _ = editor.themes()
        self.section = "general"
        self.fields: list[Field] = []

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Settings")
        with Middle(), Center(), Horizontal(id="card"):
            yield OptionList(*(Option(label, key) for key, label in SECTIONS.items()))
            with Vertical(id="right"):
                yield VerticalScroll(id="fields", can_focus=False, classes="thin-scroll")
                yield Static(id="help")
        yield Footer()

    def on_descendant_focus(self) -> None:
        focused = self.focused
        self.query_one("#help", Static).update(help_for(focused.key) if isinstance(focused, Field) else "")

    def on_mount(self) -> None:
        self.query_one(OptionList).focus()
        self._build()

    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        if event.option.id and event.option.id != self.section:
            self.section = event.option.id
            self._build()
            self.refresh_bindings()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.action_enter_fields()

    def _build(self) -> None:
        pane = self.query_one("#fields", VerticalScroll)
        pane.remove_children()
        widgets: list[Widget] = []
        if self.section == "profiles":
            for name, profile in self.draft.profiles.items():
                heading = Text.assemble((profile.label, "bold"), (f"  {name}", colors.dim))
                widgets.append(Static(heading, classes="heading" + (" first" if not widgets else "")))
                widgets += [Field(f"profiles.{name}.{key}", label, kind) for key, label, kind in PROFILE_FIELDS]
        else:
            for path, label, kind in FIELDS[self.section]:
                if path is None:
                    widgets.append(Static(label, classes="heading"))
                else:
                    widgets.append(Field(path, label, kind))
        self.fields = [w for w in widgets if isinstance(w, Field)]
        if self.section == "mascot":
            widgets.append(Smol("idle"))
        pane.mount_all(widgets)
        self._show()

    def _show(self) -> None:
        for field in self.fields:
            value, empty = self._text(field)
            field.show(value, empty=empty)
        dirty = self.draft != self.saved
        self.query_one(TopBar).set_status(Text("Unsaved", colors.warning) if dirty else "")

    def _get(self, key: str) -> object:
        return value_at(self.draft, key)

    def _set(self, key: str, value: object, **more: object) -> None:
        self.draft = with_value(self.draft, key, value, **more)
        use_mascot(self.draft.mascot)
        for pet in self.query(Smol):
            pet.redraw()
        self._show()

    def _text(self, field: Field) -> tuple[str, bool]:
        match field.kind:
            case "dictionary":
                d = self.draft.dictionary
                return str(len(d.terms) if field.label == "Terms" else len(d.replace)), False
            case "prompt":
                return home_relative(self.editor.prompt_file(self.draft)), False
            case "templates":
                return str(len(self.editor.template_list(self.draft))), False
            case "seed":
                return "Copy into Folder", False
            case "theme":
                name = str(self._get(field.key))
                return (self.themes[name].label if name in self.themes else name), False
        return shown(field.kind, self._get(field.key))

    def action_move(self, step: int) -> None:
        focused = self.focused
        if isinstance(focused, OptionList):
            focused.action_cursor_down() if step > 0 else focused.action_cursor_up()
            return
        fields = self.fields
        if isinstance(focused, Field) and focused in fields:
            index = min(max(fields.index(focused) + step, 0), len(fields) - 1)
            fields[index].focus()
            fields[index].scroll_visible()

    def action_enter_fields(self) -> None:
        fields = self.fields
        if fields and isinstance(self.focused, OptionList):
            fields[0].focus()

    def action_enter_sections(self) -> None:
        self.query_one(OptionList).focus()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action in ("add_profile", "delete_profile"):
            return self.section == "profiles"
        return True

    def action_change(self) -> None:
        focused = self.focused
        if isinstance(focused, OptionList):
            self.action_enter_fields()
            return
        if not isinstance(focused, Field):
            return
        key, label, value = focused.key, focused.label, self._get(focused.key)
        match focused.kind:
            case "flag":
                self._set(key, not value)
            case "mascot_recording":
                self._set(key, not value)
            case "mascot_size":
                self._set(key, "normal" if value == "mini" else "mini")
            case "mascot_body" | "mascot_colour":
                picker = Picker(label, list(CHOICES[focused.kind]), str(value), labels=CHOICES[focused.kind])
                self.app.push_screen(picker, lambda picked: self._picked(key, picked))
            case "mascot_item":
                labels = item_choices(self.editor.found_items(self.draft))
                found = sum(not item.startswith(HIDDEN) for item in labels) - 1
                picker = Picker(f"{label}  {found}/{len(labels) - 1}", list(labels), str(value), labels=labels)
                self.app.push_screen(picker, lambda picked: self._item_picked(key, picked))
            case "summary":
                if value or self.draft.llm.model:
                    self._set(key, not value)
                else:
                    self._pick_ollama("llm.model")
            case "write":
                self._set(key, "new" if value == "append" else "append")
            case "text":
                self._ask(key, label, str(value), str)
            case "path" | "file":
                suggester = PathSuggester(self.editor.config_folder(), files=focused.kind == "file")
                self._ask(key, label, str(value), str, suggester)
            case "seed":
                self._seed()
            case "days" | "days_off" | "count":
                self._ask(key, label, str(value), int)
            case "seconds":
                self._ask(key, label, f"{value:g}", float)
            case "folder":
                folders = self.editor.folders(self.draft)
                picker = Picker(label, folders, str(value), new=True)
                self.app.push_screen(picker, lambda picked: self._picked(key, picked))
            case "mic":
                picker = Picker(label, ["default", *self.editor.mics()], str(value), labels={"default": "Default"})
                self.app.push_screen(picker, lambda picked: self._picked(key, picked))
            case "theme":
                self._pick_theme(label, str(value))
            case "template":
                picker = Picker(label, self.editor.templates(self.draft), str(value))
                self.app.push_screen(picker, lambda picked: self._picked(key, picked))
            case "ollama":
                self._pick_ollama(key)
            case "asr_model":
                self.app.push_screen(ModelsScreen(self.models), self._model_set)
            case "dictionary":
                screen = DictionaryScreen(self.editor, self.draft.dictionary)
                self.app.push_screen(screen, self._dictionary_set)
            case "prompt":
                self.app.push_screen(PromptScreen(self.editor, self.draft))
            case "templates":
                self.app.push_screen(TemplatesScreen(self.editor, self.draft), self._seeded)

    def _picked(self, key: str, picked: str | None) -> None:
        if picked is not None:
            self._set(key, picked.strip("/"))

    def _item_picked(self, key: str, picked: str | None) -> None:
        if picked is not None and not picked.startswith(HIDDEN):
            self._set(key, picked)

    def _pick_theme(self, label: str, current: str) -> None:
        self.themes, errors = self.editor.themes()
        labels = {name: palette.label for name, palette in self.themes.items()}
        self.app.push_screen(Picker(label, list(self.themes), current, labels=labels), self._theme_picked)
        for error in errors.values():
            self.notify(str(error), severity="warning", timeout=20, markup=False)

    def _theme_picked(self, name: str | None) -> None:
        if name is not None:
            use_theme(self.app, name, self.themes)
            self._set("ui.theme", name)

    def _ask(self, key: str, label: str, value: str, convert: type, suggester: PathSuggester | None = None) -> None:
        def done(text: str | None) -> None:
            if text is None:
                return
            try:
                self._set(key, convert(text))
            except ValueError:
                self.notify(f"{label}: not a number", severity="error")

        self.app.push_screen(TextPrompt(label, "", value=value, suggester=suggester), done)

    @work(thread=True, exclusive=True)
    def _pick_ollama(self, key: str) -> None:
        try:
            names = self.editor.ollama_models(self.draft)
        except RuntimeError as error:
            self.app.call_from_thread(self.notify, str(error), severity="warning")
            names = []
        current = str(self._get(key) or "")
        picker = Picker("Ollama model", names, current, new=True)
        self.app.call_from_thread(self.app.push_screen, picker, lambda name: self._ollama_set(key, name))

    def _ollama_set(self, key: str, name: str | None) -> None:
        if name:
            self._set(key, name, **({"enabled": True} if key == "llm.model" else {}))

    def _model_set(self, _: bool | None) -> None:
        current = self.models.current
        self.saved = replace(self.saved, asr=replace(self.saved.asr, model=current))
        self._set("asr.model", current)

    def _seed(self) -> None:
        folder = self.draft.general.templates_dir

        def done(yes: bool | None) -> None:
            if yes:
                self._seeded(seed(self, self.editor, folder))

        self.app.push_screen(Confirm(f"Seed {folder}?", "", "seed", "cancel"), done)

    def _seeded(self, saved: Config | None) -> None:
        if saved is not None:
            self.saved = saved
            self.draft = with_templates(self.draft, saved)
            self._show()

    def _dictionary_set(self, result: tuple[DictionaryConfig, bool] | None) -> None:
        if result is None:
            return
        dictionary, save = result
        self.draft = replace(self.draft, dictionary=dictionary)
        self._show()
        if save:
            self.action_save()

    def action_add_profile(self) -> None:
        def done(label: str | None) -> None:
            if not label:
                return
            name = re.sub(r"[^a-z0-9]+", "_", label.casefold()).strip("_") or "profile"
            if name in self.draft.profiles:
                self.notify(f"Profile {name} exists", severity="error")
                return
            folder = self.draft.general.default_folder
            profile = Profile(name, label, "default.md.j2", folder, summary=False)
            self.draft = replace(self.draft, profiles={**self.draft.profiles, name: profile})
            self._build()

        self.app.push_screen(TextPrompt("New profile", "Label"), done)

    def action_delete_profile(self) -> None:
        focused = self.focused
        if not isinstance(focused, Field) or not focused.key.startswith("profiles."):
            return
        name = focused.key.split(".")[1]
        if len(self.draft.profiles) == 1:
            self.notify("Keep one profile", severity="error")
            return

        def done(yes: bool | None) -> None:
            if yes:
                profiles = {k: v for k, v in self.draft.profiles.items() if k != name}
                self.draft = replace(self.draft, profiles=profiles)
                self._build()

        label = self.draft.profiles[name].label
        self.app.push_screen(Confirm(f"Delete profile {label}?", "", "delete", "keep"), done)

    def action_save(self) -> None:
        try:
            self.editor.save(self.draft)
        except FormatError as error:
            self.notify(str(error), severity="error", timeout=20)
            return
        self.saved = self.draft
        self._show()
        self.notify("Saved")

    def _discard(self, yes: bool | None) -> None:
        if yes:
            use_theme(self.app, self.saved.ui.theme, self.themes)
            use_mascot(self.saved.mascot)
            self.dismiss(None)

    def action_back(self) -> None:
        if self.draft == self.saved:
            self.dismiss(None)
            return
        self.app.push_screen(Confirm("Discard changes?", "", "discard", "keep editing"), self._discard)


def home_relative(path: Path) -> str:
    home = Path.home()
    return f"~/{path.relative_to(home).as_posix()}" if path.is_relative_to(home) else str(path)
