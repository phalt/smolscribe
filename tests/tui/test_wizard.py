import threading
from pathlib import Path

import pytest
from textual.widgets import Input, Static

from smolscribe.tui.screens.models import ModelsScreen
from smolscribe.tui.screens.picker import Picker
from smolscribe.tui.screens.processing import ProcessingScreen
from smolscribe.tui.screens.review import ReviewScreen
from smolscribe.tui.screens.saved import SavedScreen
from smolscribe.tui.screens.start import StartScreen
from smolscribe.tui.screens.wizard import WizardScreen
from smolscribe.wrapup import Written
from tests.tui import scenes
from tests.tui.fakes import FakeBackend, FakeWrapUp
from tests.tui.test_app import run


@pytest.fixture
def backend(tmp_path: Path) -> FakeBackend:
    backend = FakeBackend(tmp_path, require_consent=False)
    backend.wrap = FakeWrapUp(tmp_path / "2026-12-14_093000")
    scenes.wrap_up(backend.wrap)
    scenes.transcript(backend.wrap, tmp_path / "review")
    return backend


def wrap_of(backend: FakeBackend) -> FakeWrapUp:
    assert backend.wrap is not None
    return backend.wrap


async def to_wizard(pilot, mode: str = "m") -> None:
    await pilot.press(mode, "space", "y")
    await pilot.pause(0.2)


def card_text(app) -> str:
    return "\n".join(str(widget.render()) for widget in app.screen.query(Static))


def test_a_meeting_processes_with_the_defaults_and_the_title(backend: FakeBackend):
    async def steps(pilot, app):
        await to_wizard(pilot)
        assert isinstance(app.screen, WizardScreen)
        await pilot.press(*"Release sync", "ctrl+s")
        await pilot.pause(0.3)
        assert isinstance(app.screen, ReviewScreen)
        await pilot.press("w")
        await pilot.pause(0.3)
        assert isinstance(app.screen, SavedScreen)
        assert "2026-12-14 Release sync.md" in card_text(app)
        await pilot.press("enter")
        assert isinstance(app.screen, StartScreen)

    run(backend, steps)
    (choices,) = wrap_of(backend).processed
    assert (choices.profile, choices.title, choices.folder, choices.note) == (
        "meeting",
        "Release sync",
        "Meetings/Inbox",
        None,
    )
    assert wrap_of(backend).saved[-1].title == "Release sync"


def test_a_voice_note_defaults_to_the_voice_note_profile(backend: FakeBackend):
    backend.wrap = FakeWrapUp(backend.root / "x", voice_note=True)
    scenes.transcript(backend.wrap, backend.root / "voice")

    async def steps(pilot, app):
        await to_wizard(pilot, "v")
        await pilot.press("ctrl+s")
        await pilot.pause(0.3)

    run(backend, steps)
    (choices,) = wrap_of(backend).processed
    assert (choices.profile, choices.folder, choices.summary) == ("voice_note", "Voice notes", False)


def test_the_folder_picker_filters_and_takes_a_new_name(backend: FakeBackend):
    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press("down", "enter")
        assert isinstance(app.screen, Picker)
        await pilot.press(*"plan", "enter")
        assert wrap_of(backend).saved[-1].folder == "Meetings/Planning"
        await pilot.press("enter", *"Meetings/New", "enter")
        assert wrap_of(backend).saved[-1].folder == "Meetings/New"
        await pilot.press("enter", "escape")
        assert isinstance(app.screen, WizardScreen)

    run(backend, steps)
    assert wrap_of(backend).saved[-1].folder == "Meetings/New"


def test_an_append_profile_needs_a_note(backend: FakeBackend):
    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press("up", "enter", *"1:1", "enter")
        assert wrap_of(backend).saved[-1].folder == "People"
        await pilot.press("ctrl+s")
        assert isinstance(app.screen, WizardScreen)
        assert app.screen.focused is not None and app.screen.focused.id == "note"
        await pilot.press("enter", *"priya", "enter", "ctrl+s")
        await pilot.pause(0.3)

    run(backend, steps)
    (choices,) = wrap_of(backend).processed
    assert (choices.profile, choices.note, choices.summary) == ("one_on_one", "Priya 1-1", False)


def test_audio_and_summary_toggle(backend: FakeBackend):
    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press("down", "down", "enter", "down", "enter", "ctrl+s")
        await pilot.pause(0.3)

    run(backend, steps)
    (choices,) = wrap_of(backend).processed
    assert choices.keep_audio is True and choices.summary is False


def test_voices_toggles_off_for_one_session(backend: FakeBackend):
    wrap_of(backend).voice_split = True

    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press("down", "down", "down", "down", "enter", "ctrl+s")
        await pilot.pause(0.3)

    run(backend, steps)
    (choices,) = wrap_of(backend).processed
    assert choices.voices is False


def test_rows_hide_when_the_config_has_no_question(backend: FakeBackend):
    wrap_of(backend).ask_keep_audio = False
    wrap_of(backend).summary_ready = False

    async def steps(pilot, app):
        await to_wizard(pilot)
        assert not app.screen.query_one("#audio").display
        assert not app.screen.query_one("#summary").display
        assert not app.screen.query_one("#note").display
        assert not app.screen.query_one("#voices").display

    run(backend, steps)


def test_later_saves_and_returns_to_start(backend: FakeBackend):
    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press(*"Sync", "escape")
        assert isinstance(app.screen, StartScreen)

    run(backend, steps)
    assert wrap_of(backend).processed == []
    assert wrap_of(backend).saved[-1].title == "Sync"


def test_cancel_returns_to_the_wizard(backend: FakeBackend):
    wrap = wrap_of(backend)
    wrap.script = [("mic", 0.5)]
    wrap.gate = threading.Event()

    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press("ctrl+s")
        await pilot.pause(0.2)
        assert isinstance(app.screen, ProcessingScreen)
        assert app.screen.done["mic"] == 0.5
        await pilot.press("escape")
        await pilot.pause(0.3)
        assert isinstance(app.screen, WizardScreen)

    try:
        run(backend, steps)
    finally:
        wrap.gate.set()


def test_a_missing_model_opens_the_models_screen_and_esc_goes_back(backend: FakeBackend):
    wrap_of(backend).model = False
    backend.models.installed = set()

    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press("ctrl+s")
        await pilot.pause(0.2)
        assert isinstance(app.screen, ModelsScreen)
        await pilot.press("escape")
        await pilot.pause(0.2)
        assert isinstance(app.screen, WizardScreen)

    run(backend, steps)
    assert wrap_of(backend).processed == []


def test_processing_starts_once_the_models_screen_has_a_model(backend: FakeBackend):
    wrap_of(backend).model = False

    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press("ctrl+s")
        await pilot.pause(0.2)
        assert isinstance(app.screen, ModelsScreen)
        wrap_of(backend).model = True
        await pilot.press("escape")
        await pilot.pause(0.3)
        assert isinstance(app.screen, ReviewScreen)

    run(backend, steps)
    assert len(wrap_of(backend).processed) == 1


def test_a_writer_error_shows_the_note_in_the_session_folder(backend: FakeBackend):
    fallback = backend.root / "note.md"
    wrap_of(backend).result = Written(None, fallback=fallback, error="Permission denied")

    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press("ctrl+s")
        await pilot.pause(0.3)
        await pilot.press("w")
        await pilot.pause(0.3)
        text = card_text(app)
        assert "Not written" in text and "Permission denied" in text and "note.md" in text

    run(backend, steps)


def test_an_empty_title_shows_auto_while_the_summary_is_on(backend: FakeBackend):
    async def steps(pilot, app):
        await to_wizard(pilot)
        name = app.screen.query_one("#name", Input)
        assert name.placeholder == "Auto"
        await pilot.press("down", "down", "down", "enter")
        assert name.placeholder == "Meeting"

    run(backend, steps)


def test_the_saved_screen_shows_the_tags_and_a_title_and_tags_error(backend: FakeBackend):
    path = backend.root / "2026-12-14 Kraken pricing.md"
    wrap_of(backend).result = Written(path, tags=("kraken", "pricing"), labels_error="Ollama is not running")

    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press("ctrl+s")
        await pilot.pause(0.3)
        await pilot.press("w")
        await pilot.pause(0.3)
        text = card_text(app)
        assert "#kraken #pricing" in text
        assert "No title or tags: Ollama is not running" in text

    run(backend, steps)


def test_a_suggested_title_opens_for_editing_before_the_write(backend: FakeBackend):
    wrap_of(backend).suggested_title = "Kraken pricing"

    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press("ctrl+s")
        await pilot.pause(0.3)
        await pilot.press("w")
        await pilot.pause(0.3)
        field = app.screen.query_one(Input)
        assert field.value == "Kraken pricing"
        await pilot.press("end", *" v2", "enter")
        await pilot.pause(0.3)
        assert isinstance(app.screen, SavedScreen)

    run(backend, steps)
    (written,) = wrap_of(backend).written
    assert written.title == "Kraken pricing v2"


def test_esc_on_the_suggested_title_goes_back_to_review(backend: FakeBackend):
    wrap_of(backend).suggested_title = "Kraken pricing"

    async def steps(pilot, app):
        await to_wizard(pilot)
        await pilot.press("ctrl+s")
        await pilot.pause(0.3)
        await pilot.press("w")
        await pilot.pause(0.3)
        await pilot.press("escape")
        await pilot.pause(0.3)
        assert isinstance(app.screen, ReviewScreen)

    run(backend, steps)
    assert wrap_of(backend).written == []
