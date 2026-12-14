from dataclasses import replace
from pathlib import Path

import pytest
from textual.widgets import Input, Static

from smolscribe.tui.screens.dialogs import Confirm, TextPrompt
from smolscribe.tui.screens.picker import Picker
from smolscribe.tui.screens.settings import SettingsScreen
from smolscribe.tui.screens.templates import TemplatesScreen
from smolscribe.tui.widgets.field import Field
from tests.tui import scenes
from tests.tui.fakes import FakeBackend
from tests.tui.test_app import run
from tests.tui.test_settings import TEMPLATES, open_section, status, text


@pytest.fixture
def backend(tmp_path: Path) -> FakeBackend:
    backend = FakeBackend(tmp_path)
    scenes.settings(backend.editor)
    return backend


async def open_templates(pilot) -> None:
    await open_section(pilot, TEMPLATES)
    await pilot.press("down", "down", "enter")
    await pilot.pause()


def preview(app) -> str:
    return text(app.screen.query_one("#preview", Static))


def test_the_preview_shows_the_template_with_the_sample_session(backend: FakeBackend):
    async def steps(pilot, app):
        await open_templates(pilot)
        assert isinstance(app.screen, TemplatesScreen)
        assert 'title: "Sprint planning"' in preview(app)
        await pilot.press("down", "a")
        assert "## 2026-12-21 Sprint planning" in preview(app)
        await pilot.press("down")
        assert preview(app) == "standup.md line 4: unexpected '}'"

    run(backend, steps)


def test_write_puts_the_preview_in_the_picked_vault_folder(backend: FakeBackend):
    async def steps(pilot, app):
        await open_templates(pilot)
        await pilot.press("a", "w")
        assert isinstance(app.screen, Picker)
        await pilot.press(*"People", "enter")
        await app.workers.wait_for_complete()

    run(backend, steps)
    assert backend.editor.written == [("default.md", "People", True)]


def test_seed_updates_the_unsaved_settings_and_keeps_other_edits(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, 0)
        await pilot.press("down", "down", "down", "down", "down", "enter")
        await pilot.press("left", *["down"] * TEMPLATES, "enter", "down", "down", "enter")
        await pilot.pause()
        await pilot.press("s")
        assert isinstance(app.screen, TextPrompt)
        await pilot.press("enter")
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, SettingsScreen)
        assert screen.draft.general.templates_dir == "~/Vault/Templates"
        assert screen.draft.profiles["meeting"].template == "default.md"
        assert screen.draft.general.ask_keep_audio is False
        assert status(app) == "Unsaved"

    run(backend, steps)
    assert backend.editor.seeded == ["~/Vault/Templates"]


def test_the_seed_row_seeds_the_folder_after_a_question(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, TEMPLATES)
        await pilot.press("down", "enter")
        assert isinstance(app.screen, Confirm)
        await pilot.press("y")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, SettingsScreen)
        assert screen.draft.profiles["meeting"].template == "default.md"

    run(backend, steps)
    assert backend.editor.seeded == ["~/Vault/Templates"]


def test_a_path_field_completes_folders_with_tab(backend: FakeBackend, tmp_path: Path):
    (tmp_path / "Vault" / "Templates").mkdir(parents=True)

    async def steps(pilot, app):
        await open_section(pilot, TEMPLATES)
        await pilot.press("enter")
        assert isinstance(app.screen, TextPrompt)
        field = app.screen.query_one(Input)
        field.value = f"{tmp_path}/Va"
        field.cursor_position = len(field.value)
        await pilot.pause(0.3)
        await pilot.press("tab")
        await pilot.pause(0.3)
        await pilot.press("tab")
        assert field.value == f"{tmp_path}/Vault/Templates/"

    run(backend, steps)


def test_a_long_folder_shows_its_end_on_one_line(backend: FakeBackend):
    general = replace(backend.editor.settings.general, templates_dir="~/Documents/main/templates/transcriptions")
    backend.editor.settings = replace(backend.editor.settings, general=general)

    async def steps(pilot, app):
        await open_section(pilot, TEMPLATES)
        folder = app.screen.query(Field).first()
        assert folder.render().plain.rstrip().endswith("templates/transcriptions")
        assert folder.render().cell_len <= folder.content_size.width

    run(backend, steps)
