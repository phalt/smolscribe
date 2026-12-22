import io
from dataclasses import replace
from pathlib import Path

import pytest
from rich.console import Console
from textual.widgets import OptionList, Static, TextArea

from smolscribe import config
from smolscribe.tui.screens import settings_fields
from smolscribe.tui.screens.dialogs import Confirm, TextPrompt
from smolscribe.tui.screens.dictionary import DictionaryScreen
from smolscribe.tui.screens.picker import Picker
from smolscribe.tui.screens.prompts import PromptScreen
from smolscribe.tui.screens.settings import SettingsScreen
from smolscribe.tui.screens.start import StartScreen
from smolscribe.tui.theme import THEMES, colors
from smolscribe.tui.widgets import smol
from smolscribe.tui.widgets.bar import TopBar
from smolscribe.tui.widgets.field import LABEL_WIDTH
from smolscribe.tui.widgets.smol import Smol
from tests.tui import scenes
from tests.tui.fakes import FakeBackend
from tests.tui.test_app import run

GENERAL, CAPTURE, ASR, LLM, PROFILES, TEMPLATES, DICTIONARY, PROMPT, MASCOT = range(9)


@pytest.fixture
def backend(tmp_path: Path) -> FakeBackend:
    backend = FakeBackend(tmp_path)
    scenes.settings(backend.editor)
    return backend


def text(widget: Static) -> str:
    console = Console(width=120, record=True, file=io.StringIO())
    console.print(widget.content)
    return console.export_text().strip()


async def open_section(pilot, section: int) -> None:
    await pilot.press("c")
    await pilot.pause()
    await pilot.press(*["down"] * section, "enter")
    await pilot.pause()


def status(app) -> str:
    return text(app.screen.query_one(TopBar).query_one("#status", Static))


def test_a_flag_flips_and_ctrl_s_saves(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, GENERAL)
        await pilot.press(*["down"] * 7, "enter")
        assert status(app) == "Unsaved"
        assert backend.editor.saved == []
        await pilot.press("ctrl+s")
        await pilot.pause()
        assert status(app) == ""

    run(backend, steps)
    [saved] = backend.editor.saved
    assert saved.general.require_consent is False


def test_transcript_retention_shows_off_and_takes_days(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, GENERAL)
        await pilot.press(*["down"] * 6, "enter")
        assert isinstance(app.screen, TextPrompt)
        await pilot.press("backspace", *"30", "enter", "ctrl+s")
        await pilot.pause()

    run(backend, steps)
    [saved] = backend.editor.saved
    assert saved.general.transcript_retention_days == 30


def test_the_live_values_take_numbers_only(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, ASR)
        await pilot.press("down", "down", "enter")
        assert isinstance(app.screen, TextPrompt)
        await pilot.press("backspace", *"1.5", "enter")
        await pilot.press("down", "enter", "ctrl+a", *"x", "enter")
        await pilot.pause()
        assert any("not a number" in str(n.message) for n in app._notifications)
        await pilot.press("ctrl+s")

    run(backend, steps)
    [saved] = backend.editor.saved
    assert (saved.live.chunk_s, saved.live.window_s) == (1.5, 12.0)


def test_voices_turns_the_voice_split_off(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, ASR)
        await pilot.press("down", "enter", "ctrl+s")
        await pilot.pause()

    run(backend, steps)
    [saved] = backend.editor.saved
    assert saved.asr.voices is False


def test_a_rejected_config_stays_unsaved(backend: FakeBackend):
    backend.editor.reject = "'window_s' must be at least 3 times 'chunk_s'"

    async def steps(pilot, app):
        await open_section(pilot, ASR)
        await pilot.press("down", "down", "enter", "backspace", *"9", "enter", "ctrl+s")
        await pilot.pause()
        assert status(app) == "Unsaved"
        assert any("window_s" in str(n.message) for n in app._notifications)

    run(backend, steps)


def test_esc_with_changes_asks_first(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, CAPTURE)
        await pilot.press("down", "enter", "escape")
        assert isinstance(app.screen, Confirm)
        await pilot.press("n")
        assert isinstance(app.screen, SettingsScreen)
        await pilot.press("escape", "y")
        await pilot.pause()
        assert isinstance(app.screen, StartScreen)

    run(backend, steps)
    assert backend.editor.saved == []


def test_picking_an_ollama_model_turns_the_summary_on(backend: FakeBackend):
    settings = backend.editor.settings
    backend.editor.settings = replace(settings, llm=replace(settings.llm, enabled=False, model=""))

    async def steps(pilot, app):
        await open_section(pilot, LLM)
        await pilot.press("enter")
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert isinstance(app.screen, Picker)
        await pilot.press(*"qwen3", "enter", "ctrl+s")

    run(backend, steps)
    [saved] = backend.editor.saved
    assert (saved.llm.enabled, saved.llm.model) == (True, "qwen3:8b")


def test_ollama_down_still_lets_you_type_a_model(backend: FakeBackend):
    backend.editor.ollama = None

    async def steps(pilot, app):
        await open_section(pilot, LLM)
        await pilot.press("down", "enter")
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert isinstance(app.screen, Picker)
        await pilot.press(*"mistral", "enter", "ctrl+s")

    run(backend, steps)
    assert backend.editor.saved[0].llm.model == "mistral"


def test_profiles_can_be_added_and_deleted(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, PROFILES)
        await pilot.press("x", "y")
        await pilot.pause()
        await pilot.press("a", *"Stand-up", "enter")
        await pilot.pause()
        await pilot.press("ctrl+s")

    run(backend, steps)
    [saved] = backend.editor.saved
    assert list(saved.profiles) == ["one_on_one", "voice_note", "stand_up"]
    assert saved.profiles["stand_up"].label == "Stand-up"


def test_the_dictionary_tests_a_sentence_and_saves(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, DICTIONARY)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, DictionaryScreen)
        await pilot.press("tab", "a", *"cube cuddle = Kubernetes", "enter")
        await pilot.press("down", "down", "x")
        await pilot.press("tab", *"the cube cuddle pod")
        await pilot.pause()
        assert text(app.screen.query_one("#result", Static)) == "the Kubernetes pod"
        await pilot.press("ctrl+s")
        await pilot.pause()
        assert isinstance(app.screen, SettingsScreen)

    run(backend, steps)
    [saved] = backend.editor.saved
    assert saved.dictionary.replace == {"nim bus": "Nimbus", "pria": "Priya", "cube cuddle": "Kubernetes"}


def test_the_dictionary_marks_a_one_word_source(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, DICTIONARY)
        await pilot.press("enter")
        await pilot.pause()
        options = app.screen.query_one("#replace", OptionList)
        rows = [str(options.get_option_at_index(i).prompt) for i in range(options.option_count)]
        assert [row.endswith("⚠ one word") for row in rows] == [False, True, False]

    run(backend, steps)


def test_the_prompt_saves_and_shows_a_preview(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, PROMPT)
        await pilot.press("enter")
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert isinstance(app.screen, PromptScreen)
        assert "Title: Release sync" in text(app.screen.query_one("#preview", Static))
        app.screen.query_one(TextArea).text = "Be brief."
        await pilot.pause()
        assert status(app) == "Unsaved"
        await pilot.press("ctrl+s", "escape")
        await pilot.pause()
        assert isinstance(app.screen, SettingsScreen)

    run(backend, steps)
    assert backend.editor.saved_prompts == ["Be brief."]


def test_the_prompt_without_a_session_says_so(backend: FakeBackend):
    backend.editor.session = None

    async def steps(pilot, app):
        await open_section(pilot, PROMPT)
        await pilot.press("enter")
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert text(app.screen.query_one("#preview", Static)) == "No session with a transcript"

    run(backend, steps)


def test_the_focused_setting_shows_what_it_does(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, ASR)
        help_line = app.screen.query_one("#help", Static)
        assert text(help_line).startswith("The speech model")
        await pilot.press("down")
        assert text(help_line).startswith("On: smolscribe splits the call into voices")
        await pilot.press("down")
        assert text(help_line).startswith("Seconds between two live text passes")
        await pilot.press("left")
        assert text(help_line) == ""

    run(backend, steps)


def test_a_theme_shows_at_once_and_ctrl_s_saves_it(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, GENERAL)
        await pilot.press(*["down"] * 8, "enter")
        assert isinstance(app.screen, Picker)
        await pilot.press(*"tokyo", "enter")
        await pilot.pause()
        assert app.theme == "smolscribe-tokyo-night"
        assert colors.accent == THEMES["tokyo-night"].accent
        await pilot.press("ctrl+s")

    run(backend, steps)
    [saved] = backend.editor.saved
    assert saved.ui.theme == "tokyo-night"


def test_discarded_changes_put_the_saved_theme_back(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, GENERAL)
        await pilot.press(*["down"] * 7, "enter", *"latte", "enter", "escape", "y")
        await pilot.pause()
        assert isinstance(app.screen, StartScreen)
        assert app.theme == "smolscribe-catppuccin-mocha"
        assert colors.background == THEMES["catppuccin-mocha"].background

    run(backend, steps)


def test_a_changed_theme_file_shows_when_you_pick_the_theme_again(backend: FakeBackend):
    def mine(accent: str) -> dict[str, config.Palette]:
        return {"mine": replace(THEMES["classic"], label="Mine", accent=accent)}

    async def steps(pilot, app):
        backend.editor.own_themes = mine("#111111")
        await open_section(pilot, GENERAL)
        for accent in ("#111111", "#222222"):
            backend.editor.own_themes = mine(accent)
            app.screen.fields[8].focus()
            await pilot.press("enter", *"mine", "enter")
            await pilot.pause()
            assert app.theme == "smolscribe-mine"
            assert app.theme_variables["primary"] == accent
            assert colors.accent == accent
        await pilot.press("ctrl+s")

    run(backend, steps)
    [saved] = backend.editor.saved
    assert saved.ui.theme == "mine"


def test_a_bad_theme_file_shows_its_error_in_the_theme_list(backend: FakeBackend):
    backend.editor.theme_errors = {"neon": config.FormatError("neon.toml", "unknown keys: [glow]")}

    async def steps(pilot, app):
        await open_section(pilot, GENERAL)
        await pilot.press(*["down"] * 8, "enter")
        await pilot.pause()
        assert isinstance(app.screen, Picker)
        assert [n.message for n in app._notifications] == ["neon.toml: unknown keys: [glow]"]

    run(backend, steps)


def test_a_missing_theme_starts_the_app_with_the_default_theme(backend: FakeBackend):
    backend.theme = "neon"

    async def steps(pilot, app):
        await pilot.pause()
        assert app.theme == "smolscribe-catppuccin-mocha"
        assert [n.message for n in app._notifications] == ["Theme neon not found"]

    run(backend, steps)


def test_the_mic_row_lists_the_connected_mics(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, CAPTURE)
        await pilot.press("enter")
        assert isinstance(app.screen, Picker)
        await pilot.press(*"airpods", "enter")
        await pilot.press("ctrl+s")

    run(backend, steps)
    [saved] = backend.editor.saved
    assert saved.capture.mic_device == "Paul's AirPods Pro"


def test_settings_lists_the_input_devices():
    from smolscribe.settings import Settings

    def no_portaudio() -> list[str]:
        raise OSError("PortAudio library not found")

    assert Settings(inputs=lambda: ["Built-in"]).mics() == ["Built-in"]
    assert Settings(inputs=no_portaudio).mics() == []


def test_the_mascot_section_previews_and_saves(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, MASCOT)
        assert app.screen.query(Smol)
        await pilot.press("enter", *"cat", "enter", "down", "enter", *"peach", "enter")
        await pilot.press("down", "enter", "down", "down", "enter", "down", "enter")
        expected = config.MascotConfig(body="cat", colour="peach", size="mini", animate=False, recording=True)
        assert smol.look == expected
        assert app.screen.query_one(Smol).size.height == 5
        assert smol.palette()["B"].lower() == "#fab387"
        await pilot.press("ctrl+s")
        await pilot.pause()

    run(backend, steps)
    [saved] = backend.editor.saved
    assert saved.mascot == config.MascotConfig(body="cat", colour="peach", size="mini", animate=False, recording=True)


def test_smol_wears_a_found_item_and_never_a_hidden_one(backend: FakeBackend):
    backend.editor.items = ["bow", "wizard_hat"]

    async def steps(pilot, app):
        await open_section(pilot, MASCOT)
        await pilot.press("down", "down", "down", "enter")
        picker = app.screen
        assert isinstance(picker, Picker)
        assert picker.title_text == "Item  2/10"
        labels = [str(option.prompt).strip() for option in picker.query_one(OptionList).options]
        assert labels == ["None", "Bow", "Wizard hat", *["???"] * 8]
        await pilot.press("down", "down", "down", "enter")
        assert smol.look.item == "none"
        await pilot.press("enter", *"wiz", "enter")
        assert smol.look.item == "wizard_hat"
        await pilot.press("ctrl+s")
        await pilot.pause()

    run(backend, steps)
    [saved] = backend.editor.saved
    assert saved.mascot.item == "wizard_hat"


def test_discarding_mascot_changes_restores_the_mascot(backend: FakeBackend):
    async def steps(pilot, app):
        await open_section(pilot, MASCOT)
        await pilot.press("enter", *"cat", "enter")
        assert smol.look.body == "cat"
        await pilot.press("escape", "y")
        await pilot.pause()
        assert smol.look == config.MascotConfig()

    run(backend, steps)


@pytest.mark.parametrize(("days", "text"), [(0, "Off"), (30, "30 days")])
def test_transcript_retention_zero_shows_off(days: int, text: str):
    assert settings_fields.shown("days_off", days) == (text, False)


def test_every_label_fits_its_column():
    labels = [label for rows in settings_fields.FIELDS.values() for _, label, _ in rows]
    assert [label for label in labels if len(label) >= LABEL_WIDTH] == []
