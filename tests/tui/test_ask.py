from pathlib import Path

import pytest
from textual import events
from textual.widgets import Input

from smolscribe.tui.screens.ask import AskScreen, Sources
from smolscribe.tui.widgets.smol import Smol
from tests.tui import scenes
from tests.tui.fakes import FakeBackend
from tests.tui.test_app import run


def bubble(app) -> str:
    return str(app.screen.query_one("#bubble").render())


async def ask(pilot, app, question: str = "what did we decide about pricing?") -> None:
    await pilot.press("a")
    await app.workers.wait_for_complete()
    await pilot.pause()
    await submit(pilot, app, question)


def test_enter_at_once_after_typing_asks_the_whole_question(tmp_path: Path):
    backend = FakeBackend(tmp_path)

    async def steps(pilot, app):
        await pilot.press("a")
        await app.workers.wait_for_complete()
        await pilot.pause()
        for key in "why now":
            app.post_message(events.Key("space" if key == " " else key, key))
        await pilot.pause(0.2)
        for key in "?!":
            app.post_message(events.Key(key, key))
        app.post_message(events.Key("enter", "\r"))
        await pilot.pause(0.2)
        await app.workers.wait_for_complete()

    run(backend, steps)
    assert backend.asker.asked == ["why now?!"]


async def submit(pilot, app, question: str) -> None:
    app.screen.query_one(Input).value = question
    await pilot.press("enter")
    await app.workers.wait_for_complete()
    await pilot.pause()


@pytest.mark.parametrize("size", [(80, 24), (100, 30), (160, 45)])
def test_smol_answers_with_the_cited_sources(tmp_path: Path, size: tuple[int, int]):
    backend = FakeBackend(tmp_path)

    async def steps(pilot, app):
        await ask(pilot, app)
        assert isinstance(app.screen, AskScreen)
        assert backend.asker.asked == ["what did we decide about pricing?"]
        assert "You moved the Pro plan to £8 a month [1]." in bubble(app)
        assert app.screen.query_one(Smol).action == "done"
        sources = str(app.screen.query_one(Sources).render())
        assert "1  Pricing sync" in sources and "2  Weekly with Jeremy" in sources and "Voice note" not in sources
        assert "“Pro goes to eight pounds a month" in sources
        assert all(len(line) <= app.screen.query_one(Sources).content_size.width for line in sources.splitlines())
        await pilot.press("down", "enter")
        assert [hit.number for hit in backend.asker.opened] == [2]

    run(backend, steps, size=size)


def test_a_new_question_replaces_the_answer(tmp_path: Path):
    backend = FakeBackend(tmp_path)

    async def steps(pilot, app):
        await ask(pilot, app)
        await submit(pilot, app, "when does Sam start?")
        assert backend.asker.asked[-1] == "when does Sam start?"
        assert "when does Sam start?" in str(app.screen.query_one("#you").render())
        assert backend.asker.opened == []

    run(backend, steps)


def test_a_missing_model_shows_the_pull_command(tmp_path: Path):
    backend = FakeBackend(tmp_path, asker=scenes.asker(problem=("No embedding model", "ollama pull embeddinggemma")))

    async def steps(pilot, app):
        await pilot.press("a")
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert bubble(app) == "No embedding model\n\nollama pull embeddinggemma"
        assert app.screen.query_one(Smol).action == "sleeping"
        await pilot.press("escape")
        assert not isinstance(app.screen, AskScreen)

    run(backend, steps)


def test_esc_stops_smol_while_it_thinks(tmp_path: Path):
    backend = FakeBackend(tmp_path, asker=scenes.asker(gate=True))

    async def steps(pilot, app):
        await pilot.press("a")
        await pilot.pause(0.2)
        app.screen.query_one(Input).value = "pricing?"
        await pilot.press("enter")
        await pilot.pause(0.2)
        assert app.screen.query_one(Smol).action == "thinking"
        await pilot.press("escape")
        assert isinstance(app.screen, AskScreen) and bubble(app) == "Stopped"
        gate = backend.asker.gate
        assert gate is not None
        gate.set()
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert bubble(app) == "Stopped"

    run(backend, steps)


def test_no_notes_says_so(tmp_path: Path):
    backend = FakeBackend(tmp_path)
    backend.asker.notes = 0

    async def steps(pilot, app):
        await pilot.press("a")
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert bubble(app) == "No notes yet."
        assert not app.screen.query_one(Sources).display

    run(backend, steps)
