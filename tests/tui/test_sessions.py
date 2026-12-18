import asyncio
from pathlib import Path

import pytest

from smolscribe.sessions import Expired
from smolscribe.tui.app import SmolscribeApp
from smolscribe.tui.screens.processing import ProcessingScreen
from smolscribe.tui.screens.review import ReviewScreen
from smolscribe.tui.screens.saved import SavedScreen
from smolscribe.tui.screens.sessions import ConfirmDelete, SessionsScreen
from smolscribe.tui.screens.start import StartScreen
from smolscribe.tui.screens.wizard import WizardScreen
from tests.tui import scenes
from tests.tui.fakes import FakeBackend, FakeWrapUp
from tests.tui.test_app import run

TRANSCRIBED, EMPTY, UNPROCESSED, UNFINISHED = (scenes.SESSIONS[i].path for i in range(4))


@pytest.fixture
def backend(tmp_path: Path) -> FakeBackend:
    return FakeBackend(tmp_path, rows=scenes.SESSIONS)


def footer_keys(app) -> set[str]:
    return {b.binding.action for b in app.screen.active_bindings.values() if b.binding.show and b.enabled}


def test_start_shows_the_unprocessed_count_and_l_opens_the_list(backend: FakeBackend):
    async def steps(pilot, app):
        assert isinstance(app.screen, StartScreen)
        todo = app.screen.query_one("#todo")
        assert todo.display and "2 not processed" in str(todo.render())
        await pilot.press("l")
        assert isinstance(app.screen, SessionsScreen)
        assert [r.path for r in app.screen.rows] == [r.path for r in scenes.SESSIONS]
        await pilot.press("escape")
        assert isinstance(app.screen, StartScreen)

    run(backend, steps)


def test_no_unprocessed_sessions_hides_the_count(tmp_path: Path):
    async def steps(pilot, app):
        assert not app.screen.query_one("#todo").display

    run(FakeBackend(tmp_path), steps)


def test_start_runs_retention_and_says_what_it_deleted(backend: FakeBackend):
    backend.expired = Expired(2, 905_000_000)

    async def main() -> list[str]:
        app = SmolscribeApp(backend)
        async with app.run_test(size=(100, 30), notifications=True) as pilot:
            await pilot.pause()
            return [n.message for n in app._notifications]

    assert asyncio.run(main()) == ["Audio deleted: 2 sessions, 905 MB"]


def test_x_asks_first_and_n_keeps_the_audio(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("l", "x")
        assert isinstance(app.screen, ConfirmDelete)
        await pilot.press("n")
        assert isinstance(app.screen, SessionsScreen)

    run(backend, steps)
    assert backend.deleted == []


def test_y_deletes_the_audio_of_the_highlighted_session(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("l", "x", "y")
        await pilot.pause()
        assert isinstance(app.screen, SessionsScreen)
        assert app.screen.rows[0].audio_deleted
        assert "delete" not in footer_keys(app)

    run(backend, steps)
    assert backend.deleted == [TRANSCRIBED]


@pytest.mark.parametrize("down", [1, 2, 3])
def test_x_does_nothing_without_a_transcript(backend: FakeBackend, down: int):
    async def steps(pilot, app):
        await pilot.press("l", *["down"] * down)
        assert "delete" not in footer_keys(app)
        await pilot.press("x")
        assert isinstance(app.screen, SessionsScreen)

    run(backend, steps)
    assert backend.deleted == []


def test_enter_on_an_unprocessed_session_opens_the_wizard_for_it(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("l", "down", "down", "enter")
        await pilot.pause()
        assert isinstance(app.screen, WizardScreen)
        assert app.screen.wrap.path == UNPROCESSED
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, StartScreen)
        assert len(app.screen_stack) == 2

    run(backend, steps)


def test_enter_on_an_empty_session_does_nothing(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("l", "down", "enter")
        assert isinstance(app.screen, SessionsScreen)

    run(backend, steps)


def test_enter_on_a_transcribed_session_reopens_review_and_w_asks_where_to_write(backend: FakeBackend, tmp_path: Path):
    backend.wrap = FakeWrapUp(TRANSCRIBED)
    scenes.transcript(backend.wrap, tmp_path / "review")

    async def steps(pilot, app):
        await pilot.press("l", "enter")
        await pilot.pause()
        assert isinstance(app.screen, ReviewScreen)
        await pilot.press("w")
        await pilot.pause()
        assert isinstance(app.screen, WizardScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, ReviewScreen)
        await pilot.press("w")
        await pilot.pause()
        await pilot.press(*"Release sync", "ctrl+s")
        await pilot.pause(0.3)
        assert isinstance(app.screen, SavedScreen | ProcessingScreen)

    run(backend, steps)
    wrap = backend.wrap
    assert wrap.transcribed == 0
    assert [c.title for c in wrap.written] == ["Release sync"]
    assert wrap.saved[-1].title == "Release sync"


def test_t_asks_first_and_y_deletes_the_transcript(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("l", "t")
        assert isinstance(app.screen, ConfirmDelete)
        await pilot.press("y")
        await pilot.pause()
        assert isinstance(app.screen, SessionsScreen)
        assert app.screen.rows[0].state == "scrubbed"
        assert not {"scrub", "open"} & footer_keys(app)
        assert "delete" in footer_keys(app)

    run(backend, steps)
    assert backend.scrubbed == [TRANSCRIBED]
    assert backend.deleted == []


def test_t_n_keeps_the_transcript(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("l", "t", "n")
        assert isinstance(app.screen, SessionsScreen)

    run(backend, steps)
    assert backend.scrubbed == []


@pytest.mark.parametrize("down", [1, 2, 3, 7])
def test_t_does_nothing_without_a_transcript(backend: FakeBackend, down: int):
    async def steps(pilot, app):
        await pilot.press("l", *["down"] * down)
        assert "scrub" not in footer_keys(app)
        await pilot.press("t")
        assert isinstance(app.screen, SessionsScreen)

    run(backend, steps)
    assert backend.scrubbed == []


def test_start_says_what_transcript_retention_deleted(backend: FakeBackend):
    backend.expired_transcripts = Expired(3, 920_000)

    async def main() -> list[str]:
        app = SmolscribeApp(backend)
        async with app.run_test(size=(100, 30), notifications=True) as pilot:
            await pilot.pause()
            return [n.message for n in app._notifications]

    assert asyncio.run(main()) == ["Transcripts deleted: 3 sessions, 920 KB"]
