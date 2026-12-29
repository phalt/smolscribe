"""A worker can finish while its screen closes. Its last call must not touch the widgets that are gone."""

import asyncio
import threading
from pathlib import Path

import pytest
from textual import events
from textual.screen import Screen
from textual.widgets import Input

from smolscribe.tui.app import SmolscribeApp
from smolscribe.tui.screens.start import StartScreen
from tests.tui import shots
from tests.tui.fakes import FakeBackend, FakeDownload, FakeModels
from tests.tui.test_app import run


class Hold:
    """Holds the worker's calls from `start` until the widgets of the screen are gone and the screen is not."""

    def __init__(self, patch: pytest.MonkeyPatch) -> None:
        self.holding = False
        self.held = threading.Event()
        self.released = threading.Event()
        call = SmolscribeApp.call_from_thread
        dispatch = Screen._dispatch_message

        def held_call(app: SmolscribeApp, callback, *args, **kwargs):
            if self.holding:
                self.held.set()
                self.released.wait(5)
            return call(app, callback, *args, **kwargs)

        async def late_dispatch(screen: Screen, message) -> None:
            if isinstance(message, events.Unmount) and self.held.is_set() and not self.released.is_set():
                self.released.set()
                async with asyncio.timeout(5):
                    while not all(worker.is_finished for worker in screen.app.workers):
                        await asyncio.sleep(0.01)
            await dispatch(screen, message)

        patch.setattr(SmolscribeApp, "call_from_thread", held_call)
        patch.setattr(Screen, "_dispatch_message", late_dispatch)

    async def start(self, pilot, *keys: str) -> None:
        self.holding = True
        await pilot.press(*keys)
        assert await asyncio.to_thread(self.held.wait, 5)


@pytest.fixture
def hold(monkeypatch: pytest.MonkeyPatch) -> Hold:
    return Hold(monkeypatch)


def test_quit_while_smol_reads_the_notes(tmp_path: Path, hold: Hold):
    async def steps(pilot, app):
        await hold.start(pilot, "a")

    run(FakeBackend(tmp_path), steps)
    assert hold.released.is_set()


def test_quit_while_smol_answers(tmp_path: Path, hold: Hold):
    async def steps(pilot, app):
        await shots.ask(pilot, app)
        app.screen.query_one(Input).value = "pricing?"
        await hold.start(pilot, "enter")

    run(FakeBackend(tmp_path), steps)
    assert hold.released.is_set()


def test_esc_during_the_doctor_checks(tmp_path: Path, hold: Hold):
    async def steps(pilot, app):
        await hold.start(pilot, "d")
        await pilot.press("escape")
        await pilot.pause()
        assert hold.released.is_set()
        assert isinstance(app.screen, StartScreen)

    run(FakeBackend(tmp_path), steps)


def test_quit_during_a_download_cancels_it(tmp_path: Path, hold: Hold):
    download = FakeDownload(100, [50], hold=True)

    async def steps(pilot, app):
        await pilot.press("s", "down")
        await hold.start(pilot, "enter")

    run(FakeBackend(tmp_path, models=FakeModels(next_download=download)), steps)
    assert download.cancelled.is_set()


def test_quit_during_the_prompt_preview(tmp_path: Path, hold: Hold):
    async def steps(pilot, app):
        await shots.prompt(pilot, app)
        await hold.start(pilot, "x")

    run(FakeBackend(tmp_path), steps)
    assert hold.released.is_set()
