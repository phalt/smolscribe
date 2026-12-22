import asyncio
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from rich.cells import cell_len

from smolscribe import config
from smolscribe.finds import WEIGHTS
from smolscribe.tui.app import SmolscribeApp
from smolscribe.tui.screens.processing import ProcessingScreen, _row
from smolscribe.tui.screens.recording import LISTEN_HOLD_TICKS, RecordingScreen
from smolscribe.tui.theme import THEMES, use_theme
from smolscribe.tui.widgets import smol, surprises
from smolscribe.tui.widgets.items import ITEMS
from smolscribe.tui.widgets.smol import (
    ACTIONS,
    FACE_WIDTH,
    FACES,
    MOCHA_COLOURS,
    Smol,
    bar_face,
    frame_at,
)
from smolscribe.tui.widgets.sprites import FRAMES, HEIGHT, SPRITES, WIDTH
from tests.tui import scenes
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


DAY = date(2026, 12, 15)
START = datetime(2026, 12, 15)
SLOTS = [START + timedelta(minutes=10 * n) for n in range(6 * 24 * 60)]


def test_every_item_has_art_and_a_weight():
    assert [*ITEMS] == [*WEIGHTS] == [*config.MASCOT_ITEMS[1:]]


@pytest.mark.parametrize("body", config.MASCOT_BODIES)
@pytest.mark.parametrize("item", ITEMS)
def test_an_item_shows_in_full_on_every_frame(body: str, item: str):
    smol.use_mascot(config.MascotConfig(body=body, item=item))
    pet = Smol()
    art = ITEMS[item].art
    wanted = sum(ch != "." for row in art for ch in row)
    for name in FRAMES:
        plain = ["." * WIDTH] * 4 + SPRITES[body, "normal"][name]
        dressed = pet._frame(name)
        assert {len(row) for row in dressed} == {WIDTH} and len(dressed) == HEIGHT + 4
        same = sum(a == b != "." for x, y in zip(plain, dressed, strict=True) for a, b in zip(x, y, strict=True))
        changed = sum(a != b for x, y in zip(plain, dressed, strict=True) for a, b in zip(x, y, strict=True))
        assert changed <= wanted <= changed + same, name


def test_a_mini_smol_wears_nothing():
    smol.use_mascot(config.MascotConfig(size="mini", item="crown"))
    assert Smol().item is None
    assert Smol()._frame("idle") == SPRITES["blob", "mini"]["idle"]


@pytest.mark.parametrize("name", surprises.SURPRISES)
@pytest.mark.parametrize("size", config.MASCOT_SIZES)
@pytest.mark.parametrize("body", config.MASCOT_BODIES)
def test_every_surprise_keeps_the_box_and_moves(body: str, size: str, name: str):
    smol.use_mascot(config.MascotConfig(body=body, size=size, item="wizard_hat"))
    pet = Smol(day=DAY)
    box = {(len(pet._frame("idle")), len(row)) for row in pet._frame("idle")}
    frames = surprises.SURPRISES[name](pet._pose())
    assert {(len(grid), len(row)) for grid in frames for row in grid} == box
    assert 20 <= len(frames) <= 80
    assert len({tuple(grid) for grid in frames}) > 4


def test_the_clock_picks_the_same_surprise_and_about_one_slot_in_six():
    picked = [surprises.surprise_in(surprises.slot(now)) for now in SLOTS]
    assert picked == [surprises.surprise_in(surprises.slot(now + timedelta(minutes=9))) for now in SLOTS]
    assert set(picked) == {None, *surprises.SURPRISES}
    assert 0.14 < sum(name is not None for name in picked) / len(SLOTS) < 0.19


def test_about_one_day_in_fifty_is_gold():
    gold = sum(surprises.is_gold(DAY + timedelta(days=n)) for n in range(20_000))
    assert 320 < gold < 480


def _slot_with(surprise: bool) -> datetime:
    return next(now for now in SLOTS if (surprises.surprise_in(surprises.slot(now)) is not None) == surprise)


def test_a_surprise_plays_once_in_its_slot_on_the_start_screen(backend: FakeBackend, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(smol, "FRAME_S", 3600.0)
    monkeypatch.setattr(smol, "clock", lambda: _slot_with(surprise=True))
    monkeypatch.setattr(smol, "_last_slot", "")

    async def steps(pilot, app):
        pet = app.screen.query_one(Smol)
        for _ in range(smol.SURPRISE_AFTER_TICKS - 1):
            pet._advance()
        assert not pet._surprise
        pet._advance()
        assert pet._surprise
        for _ in range(100):
            pet._advance()
        assert not pet._surprise

    run(backend, steps)


@pytest.mark.parametrize("animate", [True, False])
def test_no_surprise_in_a_quiet_slot_or_with_animation_off(
    backend: FakeBackend, monkeypatch: pytest.MonkeyPatch, animate: bool
):
    monkeypatch.setattr(smol, "FRAME_S", 3600.0)
    monkeypatch.setattr(smol, "clock", lambda: _slot_with(surprise=not animate))
    monkeypatch.setattr(smol, "_last_slot", "")
    backend.mascot = config.MascotConfig(animate=animate)

    async def steps(pilot, app):
        pet = app.screen.query_one(Smol)
        for _ in range(100):
            pet._advance()
            assert not pet._surprise

    run(backend, steps)


def test_smol_is_gold_only_on_a_gold_day_with_animation_on():
    gold = next(day for n in range(1000) if surprises.is_gold(day := DAY + timedelta(days=n)))
    smol.use_mascot(config.MascotConfig())
    assert Smol(day=gold).gold
    assert not Smol(day=DAY).gold
    assert not Smol().gold
    smol.use_mascot(config.MascotConfig(animate=False))
    assert not Smol(day=gold).gold


def test_the_feet_stay_on_a_small_start_screen(backend: FakeBackend):
    """At 80x24 with the "not processed" line, Smol has one row less than its height."""
    backend.rows = scenes.HISTORY

    async def main() -> None:
        app = SmolscribeApp(backend)
        app.today = lambda: scenes.TODAY
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            assert app.screen.query_one("#todo").display
            corner, pet = app.screen.query_one("#mascot"), app.screen.query_one(Smol)
            assert pet.region.bottom <= corner.region.bottom
            assert corner.region.y - pet.region.y <= 1

    asyncio.run(main())
