import asyncio
import io
from datetime import date
from pathlib import Path

import pytest
from rich.console import Console
from textual.widgets import Static

from smolscribe.model import Bookmark, LiveLine, Mute, Note, Pause, SpeakerMark
from smolscribe.tui.app import SmolscribeApp
from smolscribe.tui.backend import LiveStatus
from smolscribe.tui.screens.consent import ConsentScreen
from smolscribe.tui.screens.dialogs import ConfirmStop, TextPrompt
from smolscribe.tui.screens.ready import ReadyScreen
from smolscribe.tui.screens.recording import RecordingScreen
from smolscribe.tui.screens.start import StartScreen
from smolscribe.tui.screens.wizard import WizardScreen
from smolscribe.tui.widgets.events import Timeline
from tests.tui.fakes import FakeBackend, FakeRecording


def run(backend: FakeBackend, steps, size: tuple[int, int] = (100, 30), today: date | None = None) -> None:
    async def main() -> None:
        app = SmolscribeApp(backend)
        if today is not None:
            app.today = lambda: today
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            await steps(pilot, app)

    asyncio.run(main())


@pytest.fixture
def backend(tmp_path: Path) -> FakeBackend:
    return FakeBackend(tmp_path)


def recording_of(backend: FakeBackend) -> FakeRecording:
    assert backend.recording is not None
    return backend.recording


def timeline_text(app: SmolscribeApp) -> str:
    console = Console(width=96, record=True, file=io.StringIO())
    console.print(app.screen.query_one(Timeline).content())
    return console.export_text()


def bar_text(app: SmolscribeApp) -> str:
    return str(app.screen.query_one("#bar", Static).render())


def test_a_meeting_asks_both_consent_questions_first(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("m")
        assert isinstance(app.screen, ConsentScreen)
        await pilot.press("y")
        assert backend.started == []
        await pilot.press("y")
        assert isinstance(app.screen, ReadyScreen)
        assert backend.started == []
        await pilot.press("enter")
        assert isinstance(app.screen, RecordingScreen)

    run(backend, steps)
    mode, consent = backend.started[0]
    assert mode == "meeting" and consent is not None and consent.participants_consent and consent.self_confirmed


@pytest.mark.parametrize("answers", [("n",), ("y", "n"), ("escape",), ("y", "y", "escape")])
def test_a_no_records_nothing_and_returns_to_start(backend: FakeBackend, answers):
    async def steps(pilot, app):
        await pilot.press("m", *answers)
        assert isinstance(app.screen, StartScreen)

    run(backend, steps)
    assert backend.started == []


def test_a_voice_note_skips_consent_and_has_no_call_meter(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("v")
        assert isinstance(app.screen, RecordingScreen)
        assert "mic" in bar_text(app) and "call" not in bar_text(app)

    run(backend, steps)
    assert backend.started == [("voice_note", None)]


def test_require_consent_off_skips_the_questions(tmp_path: Path):
    backend = FakeBackend(tmp_path, require_consent=False)

    async def steps(pilot, app):
        await pilot.press("m")
        assert isinstance(app.screen, RecordingScreen)

    run(backend, steps)
    assert backend.started == [("meeting", None)]


def test_each_key_writes_its_event_before_the_screen_shows_it(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("v")
        recording = recording_of(backend)
        recording.now = 5.0
        await pilot.press("n")
        assert isinstance(app.screen, TextPrompt)
        await pilot.press(*"Ask Sam", "enter")
        await pilot.press("b", *"Ship", "enter")
        await pilot.press("p")
        assert recording.paused
        await pilot.press("p")
        await pilot.press("n", *"cancelled", "escape")
        assert isinstance(app.screen, RecordingScreen)

    run(backend, steps)
    assert recording_of(backend).events == [
        Note(5.0, "Ask Sam"),
        Bookmark(5.0, "Ship"),
        Pause(5.0, "start"),
        Pause(5.0, "end"),
    ]


def test_m_mutes_the_mic_and_shows_it(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("m", "y", "y", "enter")
        recording = recording_of(backend)
        recording.now = 7.0
        await pilot.press("m")
        assert recording.muted
        assert "MIC MUTED" in app.screen._status().plain
        assert "Mic muted" in timeline_text(app)
        await pilot.press("p", "p", "m")
        assert not recording.muted
        assert "MIC MUTED" not in app.screen._status().plain

    run(backend, steps)
    assert recording_of(backend).events == [
        Mute(7.0, "start"),
        Pause(7.0, "start"),
        Pause(7.0, "end"),
        Mute(7.0, "end"),
    ]


def test_keys_go_to_the_input_while_it_is_open(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("v", "n", "p", "space", "enter")

    run(backend, steps)
    recording = recording_of(backend)
    assert recording.events == [Note(0.0, "p")]  # space alone is no text, and p did not pause
    assert not recording.paused and not recording.stopped


def test_a_speaker_mark_names_the_later_call_lines(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("m", "y", "y", "enter")
        recording = recording_of(backend)
        recording.now = 10.0
        await pilot.press("s", *"Sam", "enter")
        recording.pending_lines = [LiveLine("system", 4.0, 5.0, "Before."), LiveLine("system", 12.0, 13.0, "After.")]
        app.screen.tick()
        await pilot.pause()
        text = timeline_text(app)
        assert "Them" in text.split("Before.")[0].splitlines()[-1]
        assert "Sam" in text.split("After.")[0].splitlines()[-1]

    run(backend, steps)
    assert recording_of(backend).events == [SpeakerMark(10.0, "Sam", "system")]


def test_stop_asks_first_and_no_keeps_recording(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("v", "space")
        assert isinstance(app.screen, ConfirmStop)
        await pilot.press("n")
        assert isinstance(app.screen, RecordingScreen)
        assert not recording_of(backend).stopped
        await pilot.press("space", "y")
        await pilot.pause(0.2)
        assert isinstance(app.screen, WizardScreen)
        await pilot.press("escape")
        assert isinstance(app.screen, StartScreen)

    run(backend, steps)
    assert recording_of(backend).stopped


@pytest.mark.parametrize("key", ["ctrl+q", "ctrl+c"])
def test_quit_during_a_recording_opens_the_stop_question(backend: FakeBackend, key: str):
    async def steps(pilot, app):
        await pilot.press("v", "n", key)
        assert isinstance(app.screen, ConfirmStop)
        await pilot.press("y")
        await pilot.pause(0.2)
        assert isinstance(app.screen, WizardScreen)

    run(backend, steps)
    assert recording_of(backend).stopped


def test_quit_on_the_start_screen_exits(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("ctrl+q")
        await pilot.pause()
        assert app._exit

    run(backend, steps)


def test_live_lines_and_drafts_show_in_the_timeline(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("v")
        recording = recording_of(backend)
        recording.pending_lines = [LiveLine("mic", 2.0, 4.0, "First line.")]
        recording.drafts = {"mic": "and then"}
        app.screen.tick()
        await pilot.pause()
        text = timeline_text(app)
        assert "00:00:02" in text and "First line." in text and "and then …" in text

    run(backend, steps)


def test_no_model_shows_a_hint_and_notes_still_work(tmp_path: Path):
    off = LiveStatus("off", "No model installed")
    backend = FakeBackend(tmp_path, live=off)

    async def steps(pilot, app):
        assert "No model installed" in str(app.screen.query_one("#live", Static).render())
        await pilot.press("v")
        assert "No model installed" in bar_text(app)
        await pilot.press("n", *"ok", "enter")

    run(backend, steps)
    assert recording_of(backend).events == [Note(0.0, "ok")]


def test_a_mic_that_does_not_start_returns_to_start(tmp_path: Path):
    backend = FakeBackend(tmp_path, start_error="The microphone did not start: no such device")

    async def steps(pilot, app):
        await pilot.press("v")
        assert isinstance(app.screen, StartScreen)

    run(backend, steps)


def test_a_recording_error_stops_the_recording(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("v")
        recording_of(backend).error = "Cannot write mic.wav: disk full"
        await pilot.pause(1.2)
        assert isinstance(app.screen, WizardScreen)

    run(backend, steps)
    assert recording_of(backend).stopped


def test_tab_completes_a_speaker_name_from_earlier_names(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("m", "y", "y", "enter")
        recording_of(backend).past_speakers = ["Charlie", "Sam"]
        await pilot.press("s", "c", "h")
        await pilot.pause(0.2)
        await pilot.press("tab", "enter")

    run(backend, steps)
    assert recording_of(backend).events == [SpeakerMark(0.0, "Charlie", "system")]


def test_tab_without_a_match_keeps_the_typed_name(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("m", "y", "y", "enter")
        recording_of(backend).past_speakers = ["Charlie"]
        await pilot.press("s", *"Dee")
        await pilot.pause(0.2)
        await pilot.press("tab", "enter")

    run(backend, steps)
    assert recording_of(backend).events == [SpeakerMark(0.0, "Dee", "system")]


def test_long_live_text_keeps_two_blank_rows_under_the_last_line(backend: FakeBackend):
    async def steps(pilot, app):
        await pilot.press("v")
        recording = recording_of(backend)
        recording.pending_lines = [LiveLine("mic", 2.0 * n, 2.0 * n + 1, f"Line {n}.") for n in range(80)]
        app.screen.tick()
        await pilot.pause()
        await pilot.pause()
        timeline = app.screen.query_one(Timeline)
        assert timeline.max_scroll_y > 0
        assert timeline.scroll_y == timeline.max_scroll_y
        body = timeline.query_one(Static)
        assert timeline.content_region.bottom - body.content_region.bottom == 2

    run(backend, steps)
