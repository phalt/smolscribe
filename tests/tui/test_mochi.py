import asyncio
from pathlib import Path

import pytest

from smolscribe.tui.app import SmolscribeApp
from smolscribe.tui.screens.processing import ProcessingScreen
from smolscribe.tui.screens.recording import LISTEN_HOLD_TICKS, RecordingScreen
from smolscribe.tui.theme import THEMES, colors, use_theme
from smolscribe.tui.widgets import mochi
from smolscribe.tui.widgets.mochi import ACTIONS, FRAMES, HEIGHT, WIDTH, Mochi, frame_at
from tests.tui.fakes import FakeBackend


def run(backend: FakeBackend, steps) -> None:
    async def main() -> None:
        app = SmolscribeApp(backend)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await steps(pilot, app)

    asyncio.run(main())


@pytest.fixture
def backend(tmp_path: Path) -> FakeBackend:
    return FakeBackend(tmp_path)


def test_every_frame_fills_the_same_box():
    for name, grid in FRAMES.items():
        assert len(grid) == HEIGHT, name
        assert {len(row) for row in grid} == {WIDTH}, name


def test_every_action_names_real_frames_and_loops():
    for action, script in ACTIONS.items():
        assert {frame for frame, _ in script} <= FRAMES.keys(), action
        length = sum(ticks for _, ticks in script)
        assert frame_at(action, 0) == frame_at(action, length) == script[0][0]


def test_mochi_takes_the_theme_accent(backend: FakeBackend):
    async def steps(pilot, app):
        for name, palette in THEMES.items():
            use_theme(app, name)
            assert colors.accent == palette.accent
            assert mochi.palette()["B"].lower() == palette.accent or not palette.dark

    run(backend, steps)


def test_mochi_listens_to_sound_and_sleeps_when_paused(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("v")
        screen = app.screen
        assert isinstance(screen, RecordingScreen)
        pet = screen.query_one(Mochi)
        recording = backend.recording
        assert recording is not None
        screen.tick()
        assert pet.action == "idle"
        recording.level = {"mic": 0.6}
        screen.tick()
        assert pet.action == "listening"
        recording.level = {"mic": 0.1}
        for _ in range(LISTEN_HOLD_TICKS):
            screen.tick()
        assert pet.action == "idle"
        await pilot.press("p")
        assert pet.action == "sleeping"

    run(backend, steps)


def test_mochi_writes_while_transcribing_and_thinks_while_summarising():
    screen = ProcessingScreen.__new__(ProcessingScreen)
    screen.done = {"mic": 1.0, "system": 0.4, "summary": None, "write": None}
    assert screen._mood() == "writing"
    screen.done = {"mic": 1.0, "system": 1.0, "summary": None, "write": None}
    assert screen._mood() == "thinking"
    screen.done = {"mic": 1.0, "system": 1.0, "summary": 1.0, "write": None}
    assert screen._mood() == "writing"
