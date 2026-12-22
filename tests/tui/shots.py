"""Saves an SVG of each screen, as Textual draws it, into the folder given: `python -m tests.tui.shots OUT`."""

import asyncio
import os
import sys
import tempfile
import threading
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import cast

import pytest
from textual.pilot import Pilot
from textual.widgets import Input, TextArea

from smolscribe import platform
from smolscribe.config import MascotConfig, Palette, load_themes
from smolscribe.sessions import Expired
from smolscribe.tui.app import SmolscribeApp
from smolscribe.tui.screens import processing as processing_screen
from smolscribe.tui.screens import recording as recording_screen
from smolscribe.tui.screens.processing import ProcessingScreen
from smolscribe.tui.screens.recording import RecordingScreen
from smolscribe.tui.theme import THEMES
from smolscribe.tui.widgets import smol
from smolscribe.wrapup import ProfileChoice, Written
from tests.tui import scenes
from tests.tui.fakes import MODELS, PROFILES, FakeBackend, FakeDownload, FakeEditor, FakeWrapUp
from tests.tui.svg import glyphs_to_shapes

SIZE = (100, 30)
Steps = Callable[[Pilot, SmolscribeApp], Awaitable[None]]


async def _recording(pilot: Pilot, app: SmolscribeApp, mode: str = "m", fill=scenes.meeting) -> RecordingScreen:
    await pilot.press(mode)
    if mode == "m" and app.backend.require_consent:
        await pilot.press("y", "y", "enter")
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


async def ready(pilot, app) -> None:
    await pilot.press("m", "y", "y")


async def meeting(pilot, app) -> None:
    await _recording(pilot, app)


async def meeting_long(pilot, app) -> None:
    await _recording(pilot, app, fill=scenes.long_meeting)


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


async def muted(pilot, app) -> None:
    screen = await _recording(pilot, app)
    recording = cast(FakeBackend, app.backend).recording
    assert recording is not None
    recording.drafts = {}
    await pilot.press("m")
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


async def _wizard(pilot: Pilot, app: SmolscribeApp, mode: str = "m", **options) -> FakeWrapUp:
    backend = cast(FakeBackend, app.backend)
    backend.wrap = FakeWrapUp(backend.root / "2026-12-14_093000", voice_note=mode == "v", **options)
    scenes.wrap_up(backend.wrap)
    await _recording(pilot, app, mode, scenes.voice_note if mode == "v" else scenes.meeting)
    await pilot.press("space", "y")
    await pilot.pause(0.3)
    return backend.wrap


async def wizard(pilot, app) -> None:
    await _wizard(pilot, app)
    await pilot.press(*"Release sync")


async def wizard_auto_title(pilot, app) -> None:
    await _wizard(pilot, app)


async def written_find(pilot, app) -> None:
    path = Path("~/Vault/Meetings/Inbox/2026-12-14 Release sync.md").expanduser()
    await _review(pilot, app, result=Written(path, item="wizard_hat"))
    await pilot.press("w")
    await pilot.pause(0.5)


async def written_tags(pilot, app) -> None:
    path = Path("~/Vault/Meetings/Inbox/2026-12-14 Nimbus pricing and launch date.md").expanduser()
    await _review(pilot, app, result=Written(path, tags=("nimbus", "pricing", "release-plan")))
    await pilot.press("w")
    await pilot.pause(0.5)


async def title_suggested(pilot, app) -> None:
    wrap = await _wizard(pilot, app, suggested_title="Nimbus pricing and launch date")
    scenes.transcript(wrap, Path(tempfile.mkdtemp()))
    await pilot.press("ctrl+s")
    await pilot.pause(0.5)
    await pilot.press("w")
    await pilot.pause(0.5)


async def wizard_folder(pilot, app) -> None:
    await wizard(pilot, app)
    await pilot.press("down", "enter", *"meet")


async def wizard_folder_placeholders(pilot, app) -> None:
    meeting = ProfileChoice("meeting", "Meeting", "Meetings/{{ date }}/{{ slug }}", append=False, summary=True)
    await _wizard(pilot, app, profiles=[meeting, *PROFILES[1:]])
    await pilot.press(*"Release sync", "down", "enter")


async def wizard_append(pilot, app) -> None:
    await _wizard(pilot, app)
    await pilot.press(*"Weekly", "up", "enter", *"1:1", "enter")
    await pilot.press("down", "down", "enter", "enter")
    await pilot.pause(0.2)


async def wizard_note(pilot, app) -> None:
    await _wizard(pilot, app)
    await pilot.press(*"Weekly", "up", "enter", *"1:1", "enter")
    await pilot.press("down", "down", "enter", *"Jo")


async def wizard_voice(pilot, app) -> None:
    await _wizard(pilot, app, "v")
    await pilot.press(*"Onboarding idea")


async def processing(pilot, app) -> None:
    wrap = await _wizard(pilot, app, script=[("mic", 0.4), ("mic", 1.0), ("system", 0.52)], gate=threading.Event())
    # shoot() opens the gate after the shot, and the review screen can open before the app exits.
    scenes.transcript(wrap, Path(tempfile.mkdtemp()))
    await pilot.press(*"Release sync", "ctrl+s")
    await pilot.pause(0.5)
    screen = app.screen
    assert isinstance(screen, ProcessingScreen)
    screen.started = time.monotonic()
    screen.tick()


async def wizard_voices(pilot, app) -> None:
    await _wizard(pilot, app, voice_split=True)
    await pilot.press(*"Release sync")


async def processing_voices(pilot, app) -> None:
    script: list = [("mic", 1.0), ("system", 1.0), ("voices", 0.37)]
    wrap = await _wizard(pilot, app, script=script, gate=threading.Event(), voice_split=True)
    scenes.transcript_with_voices(wrap, Path(tempfile.mkdtemp()))
    await pilot.press(*"Release sync", "ctrl+s")
    await pilot.pause(0.5)
    screen = app.screen
    assert isinstance(screen, ProcessingScreen)
    screen.started = time.monotonic() - 41
    screen.tick()


async def summarising(pilot, app) -> None:
    script: list = [("mic", 1.0), ("system", 1.0), ("summary", 0.0)]
    wrap = await _wizard(pilot, app, script=script, gate=threading.Event())
    scenes.transcript(wrap, Path(tempfile.mkdtemp()))
    await pilot.press(*"Release sync", "ctrl+s")
    await pilot.pause(0.5)
    screen = app.screen
    assert isinstance(screen, ProcessingScreen)
    screen.started = time.monotonic() - 74
    screen.tick()


async def written(pilot, app) -> None:
    await _review(pilot, app)
    await pilot.press("w")
    await pilot.pause(0.5)


async def written_no_summary(pilot, app) -> None:
    path = Path("~/Vault/Meetings/Inbox/2026-12-14 Release sync.md").expanduser()
    await _review(pilot, app, result=Written(path, summary_error="Ollama is not running"))
    await pilot.press("w")
    await pilot.pause(0.5)


async def not_written(pilot, app) -> None:
    fallback = scenes.ROOT / "2026-12-14_093000" / "note.md"
    error = "Permission denied: ~/Vault/Meetings/Inbox"
    await _review(pilot, app, result=Written(None, fallback=fallback, error=error))
    await pilot.press("w")
    await pilot.pause(0.5)


async def _review(pilot: Pilot, app: SmolscribeApp, **options) -> None:
    wrap = await _wizard(pilot, app, **options)
    scenes.transcript(wrap, Path(tempfile.mkdtemp()))
    await pilot.press(*"Release sync", "ctrl+s")
    await pilot.pause(0.5)


async def review(pilot, app) -> None:
    await _review(pilot, app)
    await pilot.press("down", "down")


async def review_voices(pilot, app) -> None:
    wrap = await _wizard(pilot, app)
    scenes.transcript_with_voices(wrap, Path(tempfile.mkdtemp()))
    await pilot.press(*"Release sync", "ctrl+s")
    await pilot.pause(0.5)


async def review_voice_label(pilot, app) -> None:
    await review_voices(pilot, app)
    await pilot.press("v")
    await pilot.pause(0.2)


async def review_voice_labelled(pilot, app) -> None:
    await review_voice_label(pilot, app)
    await pilot.press("enter")
    await pilot.pause(0.2)


async def review_label(pilot, app) -> None:
    await _review(pilot, app)
    await pilot.press("L", "S")


async def review_labelled(pilot, app) -> None:
    await review_label(pilot, app)
    await pilot.press("tab", "enter")


async def review_edit(pilot, app) -> None:
    await review_labelled(pilot, app)
    await pilot.press(*["down"] * 10, "enter")


async def review_add_words(pilot, app) -> None:
    await review_edit(pilot, app)
    await pilot.press("ctrl+a", "ctrl+k", *"Can I add one thing about the Flumox rollout?", "enter")
    await pilot.pause()


async def review_words_added(pilot, app) -> None:
    await review_add_words(pilot, app)
    await pilot.press("enter")
    await pilot.pause()


async def review_move(pilot, app) -> None:
    await review_add_words(pilot, app)
    await pilot.press("escape", *["up"] * 6, "m", "down", "down")


async def review_rerun(pilot, app) -> None:
    await review_labelled(pilot, app)
    await pilot.press("r")


async def review_help(pilot, app) -> None:
    await review_labelled(pilot, app)
    await pilot.press("question_mark")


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


async def models_delete(pilot, app) -> None:
    backend = cast(FakeBackend, app.backend)
    backend.models.installed = {m.repo for m in MODELS[:2]} | {MODELS[3].repo}
    await pilot.press("s", "down", "d")
    await pilot.pause(0.2)


async def models_deleted(pilot, app) -> None:
    await models_delete(pilot, app)
    await pilot.press("y")
    await pilot.pause(0.3)


async def ask(pilot, app) -> None:
    await pilot.press("a")
    await pilot.pause()
    await app.workers.wait_for_complete()
    await pilot.pause(0.2)


async def ask_reading(pilot, app) -> None:
    await pilot.press("a")
    await pilot.pause(0.3)


async def ask_question(pilot, app) -> None:
    await ask(pilot, app)
    app.screen.query_one(Input).value = "what did we decide about pricing?"
    await pilot.press("enter")
    await pilot.pause(0.3)


async def ask_answer(pilot, app) -> None:
    await ask_question(pilot, app)
    await app.workers.wait_for_complete()
    await pilot.pause(0.3)


async def sessions(pilot, app) -> None:
    await pilot.press("l")
    await pilot.pause(0.2)


async def sessions_unprocessed(pilot, app) -> None:
    await sessions(pilot, app)
    await pilot.press("down", "down")


async def sessions_delete(pilot, app) -> None:
    await sessions(pilot, app)
    await pilot.press("x")


async def sessions_deleted(pilot, app) -> None:
    await sessions_delete(pilot, app)
    await pilot.press("y")


async def sessions_delete_transcript(pilot, app) -> None:
    await sessions(pilot, app)
    await pilot.press("t")


async def sessions_transcript_deleted(pilot, app) -> None:
    await sessions_delete_transcript(pilot, app)
    await pilot.press("y")


async def _settings(pilot: Pilot, app: SmolscribeApp) -> None:
    scenes.settings(cast(FakeBackend, app.backend).editor)
    await pilot.press("c")
    await pilot.pause(0.2)


async def settings(pilot, app) -> None:
    await _settings(pilot, app)
    await pilot.press("enter", "down")


async def settings_live(pilot, app) -> None:
    await _settings(pilot, app)
    await pilot.press("down", "down", "enter", "down", "enter", "backspace", *"1.5", "enter", "down")
    await pilot.pause(0.2)


async def settings_ollama(pilot, app) -> None:
    await _settings(pilot, app)
    await pilot.press("down", "down", "down", "enter", "down", "enter")
    await app.workers.wait_for_complete()
    await pilot.pause(0.3)


async def settings_summary(pilot, app) -> None:
    await _settings(pilot, app)
    await pilot.press("down", "down", "down", "enter", *["down"] * 6)
    await pilot.pause(0.3)


async def settings_theme(pilot, app) -> None:
    await _settings(pilot, app)
    await pilot.press("enter", *["down"] * 8, "enter")


def custom_theme() -> dict[str, Palette]:
    themes, errors = load_themes(Path(__file__).parents[2] / "docs/examples")
    assert not errors
    return {"gruvbox": themes["gruvbox"]}


async def settings_custom_theme(pilot, app) -> None:
    app.backend.editor.own_themes = custom_theme()
    await settings_theme(pilot, app)
    await pilot.press(*"gruv", "enter", "enter")


async def settings_mascot(pilot, app, *keys: str) -> None:
    await _settings(pilot, app)
    await pilot.press(*["down"] * 8, "enter", *keys)
    await pilot.pause(0.2)


async def settings_mascot_shape(pilot, app) -> None:
    await settings_mascot(pilot, app, "enter")


async def settings_mascot_cat(pilot, app) -> None:
    await settings_mascot(pilot, app, "enter", *"cat", "enter", "down", "enter", *"peach", "enter")


async def settings_mascot_octopus(pilot, app) -> None:
    keys = ("enter", *"octo", "enter", "down", "enter", *"teal", "enter", "down", "enter", "down", "down", "down")
    await settings_mascot(pilot, app, *keys)


async def settings_mascot_item(pilot, app, *keys: str) -> None:
    cast(FakeBackend, app.backend).editor.items = ["sprout", "bow", "headphones", "mushroom_cap", "wizard_hat"]
    await settings_mascot(pilot, app, "down", "down", "down", "enter", *"wiz", "enter", *keys)


async def settings_mascot_items(pilot, app) -> None:
    await settings_mascot_item(pilot, app, "enter")


async def settings_mic(pilot, app) -> None:
    await _settings(pilot, app)
    await pilot.press("down", "enter", "enter")


LINUX_MICS = [
    "alsa_input.usb-Generic_Blue_Microphones_2021-00.analog-stereo",
    "alsa_input.pci-0000_00_1f.3.analog-stereo",
]


async def settings_mic_linux(pilot, app, *keys: str) -> None:
    from dataclasses import replace

    editor = cast(FakeBackend, app.backend).editor
    editor.mic_devices = LINUX_MICS
    scenes.settings(editor)
    editor.settings = replace(editor.settings, capture=replace(editor.settings.capture, mic_device=LINUX_MICS[0]))
    await pilot.press("c")
    await pilot.pause(0.2)
    await pilot.press("down", "right", *keys)


async def settings_mic_linux_picker(pilot, app) -> None:
    await settings_mic_linux(pilot, app, "enter")


async def settings_profiles(pilot, app) -> None:
    await _settings(pilot, app)
    await pilot.press("down", "down", "down", "down", "enter", *["down"] * 6)


async def dictionary(pilot, app) -> None:
    await _settings(pilot, app)
    await pilot.press(*["down"] * 6, "enter", "enter")
    await pilot.pause(0.2)
    await pilot.press("tab", "tab", *"we need to ship nim bus before pria gets back", "shift+tab", "down")
    await pilot.pause(0.2)


async def dictionary_edit(pilot, app) -> None:
    await _settings(pilot, app)
    await pilot.press(*["down"] * 6, "enter", "enter")
    await pilot.pause(0.2)
    await pilot.press("tab", "a")


async def prompt(pilot, app) -> None:
    await _settings(pilot, app)
    await pilot.press(*["down"] * 7, "enter", "enter")
    await app.workers.wait_for_complete()
    await pilot.pause(0.3)


async def settings_templates(pilot, app) -> None:
    await _settings(pilot, app)
    await pilot.press(*["down"] * 5, "enter")


async def _templates(pilot: Pilot, app: SmolscribeApp) -> None:
    await settings_templates(pilot, app)
    await pilot.press("down", "down", "enter")
    await pilot.pause(0.2)


async def templates(pilot, app) -> None:
    await _templates(pilot, app)


async def templates_append(pilot, app) -> None:
    await _templates(pilot, app)
    await pilot.press("down", "a")


async def templates_error(pilot, app) -> None:
    await _templates(pilot, app)
    await pilot.press("down", "down")


async def templates_write(pilot, app) -> None:
    await _templates(pilot, app)
    await pilot.press("w")


async def templates_seed(pilot, app) -> None:
    await _templates(pilot, app)
    await pilot.press("s")


async def settings_seed(pilot, app) -> None:
    await settings_templates(pilot, app)
    await pilot.press("down", "enter")


async def settings_path(pilot, app) -> None:
    await settings_templates(pilot, app)
    await pilot.press("enter")
    field = app.screen.query_one(Input)
    old = os.environ["HOME"]
    os.environ["HOME"] = str(scenes.fake_home())
    try:
        field.value = "~/Va"
        field.cursor_position = len(field.value)
        await pilot.pause(0.3)
    finally:
        os.environ["HOME"] = old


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
    ("12-meeting-speakers", meeting, {"start_warnings": ["Speakers on. Use headphones."]}),
    ("13-doctor", doctor, {}),
    ("14-doctor-problems", doctor, {"checks": scenes.PROBLEMS}),
    ("15-models", models, {}),
    ("16-models-downloading", models_downloading, {}),
    ("17-speaker-complete", speaker_complete, {}),
    ("18-wizard", wizard, {}),
    ("19-wizard-folder", wizard_folder, {}),
    ("20-wizard-append", wizard_append, {}),
    ("21-wizard-note", wizard_note, {}),
    ("22-wizard-voice-note", wizard_voice, {}),
    ("23-processing", processing, {}),
    ("24-written", written, {}),
    ("25-written-no-summary", written_no_summary, {}),
    ("26-not-written", not_written, {}),
    ("27-models-downloaded", models_downloaded, {}),
    ("28-models-cancelled", models_cancelled, {}),
    ("29-review", review, {}),
    ("30-review-label", review_label, {}),
    ("31-review-labelled", review_labelled, {}),
    ("32-review-edit", review_edit, {}),
    ("33-review-move", review_move, {}),
    ("34-review-rerun", review_rerun, {}),
    ("35-review-help", review_help, {}),
    ("36-start-unprocessed", start, {"rows": scenes.SESSIONS, "expired": Expired(2, 905_000_000)}),
    ("37-sessions", sessions, {"rows": scenes.SESSIONS}),
    ("38-sessions-unprocessed", sessions_unprocessed, {"rows": scenes.SESSIONS}),
    ("39-sessions-delete", sessions_delete, {"rows": scenes.SESSIONS}),
    ("40-sessions-deleted", sessions_deleted, {"rows": scenes.SESSIONS}),
    ("41-sessions-none", sessions, {}),
    ("50-settings", settings, {}),
    ("51-settings-live", settings_live, {}),
    ("52-settings-ollama", settings_ollama, {}),
    ("53-settings-profiles", settings_profiles, {}),
    ("54-dictionary", dictionary, {}),
    ("55-dictionary-edit", dictionary_edit, {}),
    ("56-prompt", prompt, {}),
    ("57-settings-theme", settings_theme, {}),
    ("58-summarising", summarising, {}),
    ("59-settings-mic", settings_mic, {}),
    ("70-settings-templates", settings_templates, {}),
    ("71-templates", templates, {}),
    ("72-templates-append", templates_append, {}),
    ("73-templates-error", templates_error, {}),
    ("74-templates-write", templates_write, {}),
    ("75-templates-seed", templates_seed, {}),
    ("76-settings-seed", settings_seed, {}),
    ("77-settings-path", settings_path, {}),
    ("78-wizard-folder-placeholders", wizard_folder_placeholders, {}),
    ("79-meeting-muted", muted, {}),
    ("80-ready", ready, {}),
    *[(f"60-meeting-{name}", meeting, {"theme": name}) for name in THEMES],
    ("61-meeting-long", meeting_long, {}),
    ("62-meeting-mascot", meeting, {"mascot": MascotConfig(recording=True)}),
    ("63-meeting-mascot-mini", meeting, {"mascot": MascotConfig(size="mini", recording=True)}),
    ("82-settings-mascot", settings_mascot, {}),
    ("83-settings-mascot-shape", settings_mascot_shape, {}),
    ("84-settings-mascot-cat", settings_mascot_cat, {}),
    ("85-settings-mascot-octopus", settings_mascot_octopus, {}),
    ("86-start-history", start, {"rows": scenes.HISTORY}),
    ("87-settings-mic-linux", settings_mic_linux, {}),
    ("88-settings-mic-linux-picker", settings_mic_linux_picker, {}),
    ("89-doctor-linux", doctor, {"checks": scenes.LINUX_CHECKS}),
    ("90-models-delete", models_delete, {}),
    ("91-models-deleted", models_deleted, {}),
    ("96-processing-voices", processing_voices, {}),
    ("100-wizard-voices", wizard_voices, {}),
    ("97-review-voices", review_voices, {}),
    ("98-review-voice-label", review_voice_label, {}),
    ("99-review-voice-labelled", review_voice_labelled, {}),
    ("92-review-add-words", review_add_words, {}),
    ("93-review-words-added", review_words_added, {}),
    ("94-sessions-delete-transcript", sessions_delete_transcript, {"rows": scenes.SESSIONS}),
    ("95-sessions-transcript-deleted", sessions_transcript_deleted, {"rows": scenes.SESSIONS}),
    ("106-wizard-auto-title", wizard_auto_title, {}),
    ("107-written-tags", written_tags, {}),
    ("114-written-find", written_find, {}),
    ("115-start-item", start, {"rows": scenes.HISTORY, "mascot": MascotConfig(item="headphones")}),
    ("112-settings-mascot-item", settings_mascot_item, {}),
    ("113-settings-mascot-items", settings_mascot_items, {}),
    ("108-settings-summary", settings_summary, {}),
    ("109-title-suggested", title_suggested, {}),
    ("110-settings-custom-theme", settings_custom_theme, {}),
    ("111-meeting-custom-theme", meeting, {"theme": "gruvbox", "editor": FakeEditor(own_themes=custom_theme())}),
    ("101-ask", ask, {}),
    ("102-ask-reading", ask_reading, {"asker": scenes.asker(reading=(41, 312))}),
    ("103-ask-thinking", ask_question, {"asker": scenes.asker(gate=True)}),
    ("104-ask-answer", ask_answer, {}),
    ("105-ask-no-model", ask, {"asker": scenes.asker(problem=("No embedding model", "ollama pull embeddinggemma"))}),
]

# Textual run_test hides toasts by default. These shots show them.
TOASTS = {
    "12-meeting-speakers",
    "36-start-unprocessed",
    "40-sessions-deleted",
    "91-models-deleted",
    "93-review-words-added",
    "95-sessions-transcript-deleted",
}


async def shoot(out: Path) -> None:
    # Each shot calls tick() itself, and Smol shows the first frame of its action.
    # A timer tick at a random moment would change the screen, and the docs check fails.
    recording_screen.TICK_S = 3600.0
    smol.FRAME_S = 3600.0
    processing_screen.TICK_S = 3600.0
    out.mkdir(parents=True, exist_ok=True)
    wanted = sys.argv[2:]
    for name, steps, options in SHOTS:
        if wanted and not any(name.startswith(w) for w in wanted):
            continue
        app = SmolscribeApp(scenes.backend(**options))
        app.today = lambda: scenes.TODAY
        async with app.run_test(size=SIZE, notifications=name in TOASTS) as pilot:
            await pilot.pause()
            await steps(pilot, app)
            for field in [*app.screen.query(Input), *app.screen.query(TextArea)]:
                field.cursor_blink = False
            await pilot.pause(0.3)
            (out / f"{name}.svg").write_text(glyphs_to_shapes(app.export_screenshot(title=name)), encoding="utf-8")
            wrap = cast(FakeBackend, app.backend).wrap
            if wrap is not None and wrap.gate is not None:
                wrap.gate.set()
            asker = cast(FakeBackend, app.backend).asker
            if asker.gate is not None:
                asker.gate.set()
            download = cast(FakeBackend, app.backend).models.next_download
            if download is not None:
                download.cancel()
        print(out / f"{name}.svg")


if __name__ == "__main__":
    # The shots show the Mac on every machine, so a run on Linux makes the same files.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(platform, "machine", lambda: platform.MAC.machine)
        asyncio.run(shoot(Path(sys.argv[1])))
