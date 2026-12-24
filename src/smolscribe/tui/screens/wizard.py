from dataclasses import replace
from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Center, Middle, Vertical
from textual.screen import Screen
from textual.widget import Widget
from textual.widgets import Footer, Input, Static

from smolscribe.tui.backend import WrapUp
from smolscribe.tui.screens.picker import Picker
from smolscribe.tui.theme import clock, colors
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.wrapup import Choices

LABEL_WIDTH = 12


class Row(Static, can_focus=True):
    """One wizard field that is not typed: Enter opens a picker or flips the value."""

    DEFAULT_CSS = """
    Row { height: 1; padding: 0 1; }
    Row:focus { background: $panel; }
    """

    def __init__(self, key: str, label: str) -> None:
        super().__init__(id=key)
        self.label = label

    def show(self, value: str, *, empty: bool = False) -> None:
        style = f"bold {colors.accent}" if self.has_focus else colors.muted
        self.update(
            Text.assemble((self.label.ljust(LABEL_WIDTH), style), (value, colors.dim if empty else colors.foreground))
        )


class WizardScreen(Screen[Choices | None]):
    """After stop (handoff §11.1). Returns the choices, or None for "later". Each change goes to `meta.toml`,
    so a quit here loses nothing.
    """

    DEFAULT_CSS = """
    WizardScreen { background: $background; }
    WizardScreen #card { width: 72; height: auto; border: round $primary; padding: 1 2; background: $background; }
    WizardScreen #title-row { height: 1; padding: 0 1; }
    WizardScreen #title-row.focused { background: $panel; }
    WizardScreen #title-label { width: 12; }
    WizardScreen Input, WizardScreen Input:focus {
        border: none; padding: 0; height: 1; width: 1fr; background: transparent;
    }
    WizardScreen #go { margin: 1 0 0 0; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("down", "app.focus_next", "Move", key_display="↑↓", priority=True),
        Binding("up", "app.focus_previous", "Move", show=False, priority=True),
        Binding("enter", "change", "Change"),
        Binding("ctrl+s", "go", "Process", priority=True),
        Binding("escape", "later", "Later"),
    ]

    def __init__(self, wrap: WrapUp) -> None:
        super().__init__()
        self.wrap = wrap
        self.choices = wrap.defaults()

    def compose(self) -> ComposeResult:
        yield TopBar("smolscribe · Wrap up", Text(clock(self.wrap.duration), colors.muted))
        with Middle(), Center(), Vertical(id="card"):
            yield Row("profile", "Profile")
            with _TitleRow(id="title-row"):
                yield Static(Text("Title".ljust(LABEL_WIDTH), colors.muted), id="title-label")
                yield Input(self.choices.title, placeholder=self._placeholder, id="name")
            yield Row("note", "Note")
            yield Row("folder", "Folder")
            yield Row("audio", "Audio")
            yield Row("summary", "Summary")
            yield Row("voices", "Voices")
            yield Row("go", "")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#audio").display = self.wrap.ask_keep_audio
        self.query_one("#summary").display = self.wrap.summary_ready
        self.query_one("#voices").display = self.wrap.voices
        self.query_one("#name", Input).focus()
        self.refresh_rows()

    @property
    def _profile(self):
        return next(p for p in self.wrap.profiles if p.name == self.choices.profile)

    @property
    def _placeholder(self) -> str:
        return "Auto" if self.choices.summary and self.wrap.auto_title else self._profile.label

    def refresh_rows(self) -> None:
        c, profile = self.choices, self._profile
        self.query_one("#profile", Row).show(profile.label)
        note = self.query_one("#note", Row)
        note.display = profile.append
        note.show(c.note or "Pick a note", empty=not c.note)
        self.query_one("#folder", Row).show(c.folder or "/")
        days = self.wrap.retention_days
        self.query_one("#audio", Row).show("Keep" if c.keep_audio else f"Delete in {days} days")
        self.query_one("#summary", Row).show("On" if c.summary else "Off")
        self.query_one("#name", Input).placeholder = self._placeholder
        self.query_one("#voices", Row).show("On" if c.voices else "Off")
        go = self.query_one("#go", Row)
        style = f"bold {colors.accent}" if go.has_focus else colors.accent
        go.update(Text("▶ Process", style))
        title = self.query_one("#title-row")
        title.set_class(self.query_one("#name", Input).has_focus, "focused")
        label = self.query_one("#title-label", Static)
        label.update(
            Text("Title".ljust(LABEL_WIDTH), f"bold {colors.accent}" if title.has_class("focused") else colors.muted)
        )

    def on_input_changed(self, event: Input.Changed) -> None:
        self._set(title=event.value.strip())

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.app.action_focus_next()

    def on_descendant_focus(self) -> None:
        self.refresh_rows()

    def on_descendant_blur(self) -> None:
        self.refresh_rows()

    def action_change(self) -> None:
        focused = self.focused
        if not isinstance(focused, Row):
            return
        match focused.id:
            case "profile":
                labels = {p.name: p.label for p in self.wrap.profiles}
                self.app.push_screen(
                    Picker("Profile", list(labels), self.choices.profile, labels=labels), self._picked_profile
                )
            case "note":
                notes = self.wrap.notes(self.choices.folder)
                self.app.push_screen(Picker("Note", notes, self.choices.note or "", new=True), self._picked_note)
            case "folder":
                self.app.push_screen(
                    Picker("Folder", self.wrap.folders(), self.choices.folder, new=True), self._picked_folder
                )
            case "audio":
                self._set(keep_audio=not self.choices.keep_audio)
            case "summary":
                self._set(summary=not self.choices.summary)
            case "voices":
                self._set(voices=not self.choices.voices)
            case "go":
                self.action_go()

    def _picked_profile(self, name: str | None) -> None:
        if name is None or name == self.choices.profile:
            return
        profile = next(p for p in self.wrap.profiles if p.name == name)
        self._set(profile=name, folder=profile.folder, note=None, summary=profile.summary and self.wrap.summary_ready)

    def _picked_note(self, note: str | None) -> None:
        if note:
            self._set(note=note)

    def _picked_folder(self, folder: str | None) -> None:
        if folder is not None:
            self._set(folder=folder.strip("/"), note=None)

    def _set(self, **changes) -> None:
        self.choices = replace(self.choices, **changes)
        self.wrap.save(self.choices)
        self.refresh_rows()

    def action_go(self) -> None:
        # A priority key runs before the input handles the keys typed just before it, so wait for the input.
        self.query_one("#name", Input).call_later(self._go)

    def _go(self) -> None:
        if not self.is_current:
            return
        self._set(title=self.query_one("#name", Input).value.strip())
        if self._profile.append and not self.choices.note:
            self.query_one("#note").focus()
            self.notify("Pick a note", severity="warning")
            return
        self.dismiss(self.choices)

    def action_later(self) -> None:
        self.wrap.save(self.choices)
        self.dismiss(None)


class _TitleRow(Widget):
    DEFAULT_CSS = "_TitleRow { layout: horizontal; }"
