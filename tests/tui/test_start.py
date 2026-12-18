from datetime import date
from pathlib import Path

import pytest

from smolscribe.tui.screens.start import Recent
from smolscribe.tui.widgets.charts import NoteMap, WeekBars, duration, months
from smolscribe.tui.widgets.people import People
from tests.tui import scenes
from tests.tui.fakes import FakeBackend
from tests.tui.test_app import run


def text(widget) -> str:
    return str(widget.render())


@pytest.mark.parametrize("size", [(80, 24), (100, 30), (160, 45)])
def test_the_start_screen_shows_the_totals_and_the_charts(tmp_path: Path, size: tuple[int, int]):
    async def steps(pilot, app):
        screen = app.screen
        tiles = [text(tile) for tile in screen.query(".tile")]
        assert tiles[1] == "Sessions\n189" and tiles[2] == "Words\n806.5k"
        assert "Recorded time, last 7 days" in text(screen.query_one(WeekBars))
        recent = text(screen.query_one(Recent))
        assert "Kraken release sync" in recent and "09:30" in recent
        heat = screen.query_one(NoteMap)
        assert heat.display == (size[1] >= 30)
        if heat.display:
            assert "Notes per day" in text(heat)
            assert heat.weeks() == min(53, (heat.content_size.width - 4) // 2)

    run(FakeBackend(tmp_path, rows=scenes.HISTORY), steps, size=size, today=scenes.TODAY)


def test_the_bars_end_with_today(tmp_path: Path):
    async def steps(pilot, app):
        assert text(app.screen.query_one(WeekBars)).splitlines()[-1].split() == list("WTFSSMT")

    run(FakeBackend(tmp_path, rows=scenes.HISTORY), steps, today=scenes.TODAY)


def test_month_names_that_do_not_fit_are_left_out():
    assert months(date(2026, 6, 22), 4) == "Jun Jul"
    assert months(date(2026, 6, 29), 3) == "Jun"


def test_duration_shows_hours_and_minutes():
    assert [duration(s) for s in (0, 59, 61 * 60, 7 * 3600 + 6 * 60)] == ["0m", "1m", "1h 01m", "7h 06m"]


@pytest.mark.parametrize("size", [(80, 24), (100, 30), (160, 45)])
def test_people_shows_who_you_meet_most_without_you_or_all(tmp_path: Path, size: tuple[int, int]):
    async def steps(pilot, app):
        lines = text(app.screen.query_one(People)).splitlines()
        assert lines[0] == ("People" if size[0] < 100 else "People, last 30 days")
        assert lines[1].split()[0] == "Sam" and lines[1].split()[-1 if size[0] < 100 else -3] == "19"
        assert not any(line.split()[0] in ("Paul", "All") for line in lines[1:])
        assert len(lines) == (8 if size[1] >= 40 else 6)

    run(FakeBackend(tmp_path, rows=scenes.HISTORY), steps, size=size, today=scenes.TODAY)


def test_people_without_named_speakers_says_so(tmp_path: Path):
    async def steps(pilot, app):
        assert text(app.screen.query_one(People)) == "People, last 30 days\nNo named speakers"

    run(FakeBackend(tmp_path), steps, today=scenes.TODAY)
