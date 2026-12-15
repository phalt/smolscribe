import asyncio
from pathlib import Path

import pytest
from rich.cells import cell_len

from smolscribe import config
from smolscribe.tui.app import SmolscribeApp
from smolscribe.tui.screens.processing import ProcessingScreen, _row
from smolscribe.tui.screens.recording import LISTEN_HOLD_TICKS, RecordingScreen
from smolscribe.tui.theme import THEMES, use_theme
from smolscribe.tui.widgets import smol
from smolscribe.tui.widgets.smol import (
    ACTIONS,
    FACE_WIDTH,
    FACES,
    FRAMES,
    HEIGHT,
    MOCHA_COLOURS,
    SPRITES,
    WIDTH,
    Smol,
    bar_face,
    frame_at,
)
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


def test_smol_keeps_its_colour_in_every_theme(backend: FakeBackend):
    async def steps(pilot, app):
        for name in THEMES:
            use_theme(app, name)
            assert smol.palette()["B"].lower() == "#cba6f7"

    run(backend, steps)


def test_recording_has_no_big_smol_and_the_bar_face_listens_and_sleeps(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("v")
        screen = app.screen
        assert isinstance(screen, RecordingScreen)
        assert not screen.query(Smol)
        recording = backend.recording
        assert recording is not None
        screen.tick()
        assert screen._mood() == "idle"
        recording.level = {"mic": 0.6}
        screen.tick()
        assert screen._mood() == "listening"
        recording.level = {"mic": 0.1}
        for _ in range(LISTEN_HOLD_TICKS):
            screen.tick()
        assert screen._mood() == "idle"
        await pilot.press("p")
        assert screen._mood() == "sleeping"

    run(backend, steps)


def test_bar_face_moves_and_keeps_its_width():
    for action, script in FACES.items():
        length = sum(ticks for _, ticks in script)
        shown = {bar_face(action, tick).plain for tick in range(length)}
        assert {cell_len(text) for text in shown} == {FACE_WIDTH}, action
        if action in ("idle", "listening", "sleeping"):
            assert len(shown) > 1, action


def test_smol_writes_while_transcribing_and_thinks_while_summarising():
    screen = ProcessingScreen.__new__(ProcessingScreen)
    screen.done = {"mic": 1.0, "system": 0.4, "summary": None, "write": None}
    assert screen._mood() == "writing"
    screen.done = {"mic": 1.0, "system": 1.0, "summary": None, "write": None}
    assert screen._mood() == "thinking"
    screen.done = {"mic": 1.0, "system": 1.0, "summary": 1.0, "write": None}
    assert screen._mood() == "writing"


def test_active_step_spins():
    first = _row("summary", 0.0, 0)[0].plain
    second = _row("summary", 0.0, 1)[0].plain
    assert first != second
    assert _row("summary", 1.0, 1)[0].plain == "✓"
    assert _row("summary", None, 1)[0].plain == "○"


def test_the_full_smol_shows_on_recording_only_when_asked(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("v")
        assert app.screen.query(Smol)

    backend.mascot = config.MascotConfig(recording=True)
    run(backend, steps)


def test_still_mascot_keeps_the_first_frame_and_face(backend: FakeBackend):
    async def steps(pilot, app):
        pet = Smol("idle")
        await app.screen.mount(pet)
        for _ in range(30):
            pet._advance()
        assert pet._tick == 0
        assert bar_face("sleeping", 5).plain == bar_face("sleeping", 0).plain

    backend.mascot = config.MascotConfig(animate=False)
    run(backend, steps)


def test_every_body_has_every_frame_and_every_colour_is_known():
    assert set(SPRITES) == {(body, size) for body in config.MASCOT_BODIES for size in config.MASCOT_SIZES}
    assert set(MOCHA_COLOURS) == set(config.MASCOT_COLOURS)
    for frames in SPRITES.values():
        assert frames.keys() == FRAMES.keys()
        first = frames["idle"]
        for grid in frames.values():
            assert len(grid) == len(first) and {len(row) for row in grid} == {len(first[0])}
        assert frames["blink"] != frames["idle"]
