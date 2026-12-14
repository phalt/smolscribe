"""Saves an SVG of each screen, as Textual draws it, into the folder given: `python -m tests.tui.shots OUT`."""

import asyncio
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import cast

from textual.pilot import Pilot

from smolscribe.tui.app import SmolscribeApp
from smolscribe.tui.screens.recording import RecordingScreen
from tests.tui import scenes
from tests.tui.fakes import FakeBackend, FakeDownload

SIZE = (100, 30)
Steps = Callable[[Pilot, SmolscribeApp], Awaitable[None]]


async def _recording(pilot: Pilot, app: SmolscribeApp, mode: str = "m", fill=scenes.meeting) -> RecordingScreen:
    await pilot.press(mode)
    if mode == "m" and app.backend.require_consent:
        await pilot.press("y", "y")
    recording = cast(FakeBackend, app.backend).recording
    assert recording is not None
    screen = app.screen
    assert isinstance(screen, RecordingScreen)
    fill(recording)
    for event in recording.events:
        screen.timeline.add_event(event)
    base = dict(recording.level)
    for k in (0.3, 0.6, 1.0, 0.8, 0.4, 0.9, 0.7, 1.0):
        recording.level = {channel: value * k for channel, value in base.items()}
        screen.tick()
    await pilot.pause(0.3)
    return screen


async def start(pilot, app) -> None:
    await pilot.pause()


async def consent_1(pilot, app) -> None:
    await pilot.press("m")


async def consent_2(pilot, app) -> None:
    await pilot.press("m", "y")


async def meeting(pilot, app) -> None:
    await _recording(pilot, app)


async def note_input(pilot, app) -> None:
    await _recording(pilot, app)
    await pilot.press("n", *"Sam owns the Safari bug")


async def speaker_complete(pilot, app) -> None:
    await _recording(pilot, app)
    recording = cast(FakeBackend, app.backend).recording
    assert recording is not None
    recording.past_speakers = ["Charlie", "Priya", "Dee"]
    await pilot.press("s", "c", "h")
    await pilot.pause(0.3)


async def paused(pilot, app) -> None:
    screen = await _recording(pilot, app)
    recording = cast(FakeBackend, app.backend).recording
    assert recording is not None
    recording.drafts = {}
    await pilot.press("p")
    recording.level = {}
    for _ in range(8):
        screen.tick()


async def stop_confirm(pilot, app) -> None:
    await _recording(pilot, app)
    await pilot.press("space")


async def help_keys(pilot, app) -> None:
    await _recording(pilot, app)
    await pilot.press("question_mark")


async def voice_note(pilot, app) -> None:
    await _recording(pilot, app, "v", scenes.voice_note)


async def saved(pilot, app) -> None:
    await _recording(pilot, app)
    await pilot.press("space", "y")
    await pilot.pause(0.3)


async def doctor(pilot, app) -> None:
    await pilot.press("d")
    await pilot.pause()
    await app.workers.wait_for_complete()
    await pilot.pause(0.3)


async def models(pilot, app) -> None:
    await pilot.press("s")


async def models_downloading(pilot, app) -> None:
    backend = cast(FakeBackend, app.backend)
    total = 2_471_596_080
    download = FakeDownload(total, [int(total * 0.47)], hold=True)
    backend.models.next_download = download
    await pilot.press("s", "down", "enter")
    download.shown.wait(2)
    await pilot.pause(0.3)


async def models_downloaded(pilot, app) -> None:
    await pilot.press("s", "down", "enter")
    await pilot.pause()
    await app.workers.wait_for_complete()
    await pilot.pause(0.3)


async def models_cancelled(pilot, app) -> None:
    await models_downloading(pilot, app)
    await pilot.press("escape")
    await app.workers.wait_for_complete()
    await pilot.pause(0.3)


SHOTS: list[tuple[str, Steps, dict]] = [
    ("01-start", start, {}),
    ("02-start-no-model", start, {"live": scenes.NO_MODEL}),
    ("03-consent-1", consent_1, {}),
    ("04-consent-2", consent_2, {}),
    ("05-meeting", meeting, {}),
    ("06-note-input", note_input, {}),
    ("07-paused", paused, {}),
    ("08-stop-confirm", stop_confirm, {}),
    ("09-help", help_keys, {}),
    ("10-voice-note", voice_note, {}),
    ("11-meeting-no-model", meeting, {"live": scenes.NO_MODEL}),
    ("12-saved", saved, {}),
    ("13-doctor", doctor, {}),
    ("14-doctor-problems", doctor, {"checks": scenes.PROBLEMS}),
    ("15-models", models, {}),
    ("16-models-downloading", models_downloading, {}),
    ("17-speaker-complete", speaker_complete, {}),
    ("18-models-downloaded", models_downloaded, {}),
    ("19-models-cancelled", models_cancelled, {}),
]


async def shoot(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, steps, options in SHOTS:
        app = SmolscribeApp(scenes.backend(**options))
        async with app.run_test(size=SIZE) as pilot:
            await pilot.pause()
            await steps(pilot, app)
            await pilot.pause(0.3)
            (out / f"{name}.svg").write_text(app.export_screenshot(title=name), encoding="utf-8")
            download = cast(FakeBackend, app.backend).models.next_download
            if download is not None:
                download.cancel()
        print(out / f"{name}.svg")


if __name__ == "__main__":
    asyncio.run(shoot(Path(sys.argv[1])))
