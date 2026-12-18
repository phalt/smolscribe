import io
from dataclasses import replace
from pathlib import Path

import pytest
from rich.console import Console

from smolscribe.config import DictionaryConfig
from smolscribe.model import Note
from smolscribe.store.session import Session
from smolscribe.tui.screens.add_words import AddWords
from smolscribe.tui.screens.dialogs import Confirm, TextPrompt
from smolscribe.tui.screens.review import MoveNote, ReviewScreen
from smolscribe.tui.screens.saved import SavedScreen
from smolscribe.tui.screens.start import StartScreen
from tests.tui import scenes
from tests.tui.fakes import FakeBackend, FakeWrapUp
from tests.tui.test_app import run


@pytest.fixture
def backend(tmp_path: Path) -> FakeBackend:
    backend = FakeBackend(tmp_path, require_consent=False)
    backend.wrap = FakeWrapUp(tmp_path / "2026-12-14_093000")
    scenes.wrap_up(backend.wrap)
    scenes.transcript(backend.wrap, tmp_path / "review")
    return backend


def session_of(backend: FakeBackend) -> Session:
    assert backend.wrap is not None and backend.wrap.review_path is not None
    return Session(backend.wrap.review_path)


async def to_review(pilot) -> None:
    await pilot.press("m", "space", "y")
    await pilot.pause(0.2)
    await pilot.press(*"Release sync", "ctrl+s")
    await pilot.pause(0.3)


def test_l_labels_one_line_and_shift_l_labels_the_run(backend: FakeBackend):
    async def steps(pilot, app):
        await to_review(pilot)
        assert isinstance(app.screen, ReviewScreen)
        await pilot.press("l")
        assert isinstance(app.screen, TextPrompt) and app.screen.label == "Speaker"
        await pilot.press(*"Alex", "enter")
        await pilot.press("down", "down", "L")
        assert isinstance(app.screen, TextPrompt) and app.screen.label == "Speaker"
        await pilot.press("escape", "up", "up", "down", "down", "down", "down", "down", "L")
        assert isinstance(app.screen, TextPrompt) and app.screen.label == "Speaker for 3 lines"
        await pilot.press("p", "tab", "enter")
        await pilot.pause()

    run(backend, steps)
    speakers = {u.id: u.speaker for u in session_of(backend).read_transcript()}
    assert speakers["u0001"] == "Alex"
    assert [speakers[i] for i in ("u0003", "u0005", "u0006", "u0008")] == [None, "Priya", "Priya", "Priya"]


def test_enter_edits_the_text_and_esc_keeps_it(backend: FakeBackend):
    async def steps(pilot, app):
        await to_review(pilot)
        await pilot.press("enter", "ctrl+a", "ctrl+k", *"Morning all.", "enter")
        await pilot.press("down", "enter", *" more", "escape")

    run(backend, steps)
    first, second, *_ = session_of(backend).read_transcript()
    assert (first.text, first.raw, first.edited) == ("Morning all.", "Morning. Shall we start with the release?", True)
    assert not second.edited


def test_a_adds_a_note_and_m_moves_it(backend: FakeBackend):
    async def steps(pilot, app):
        await to_review(pilot)
        await pilot.press("a", *"First", "enter")
        await pilot.press("m")
        assert isinstance(app.screen, MoveNote)
        await pilot.press("down", "down", "enter")
        assert isinstance(app.screen, ReviewScreen)
        await pilot.press("m", "up", "escape")

    run(backend, steps)
    session = session_of(backend)
    assert Note(12.3, "First") in session.read_annotations()
    assert Note(16.2, "Ask Sam for the review") in session.read_annotations()


def test_m_on_a_line_does_nothing(backend: FakeBackend):
    async def steps(pilot, app):
        await to_review(pilot)
        await pilot.press("m")
        assert isinstance(app.screen, ReviewScreen)

    run(backend, steps)
    assert not session_of(backend).annotations_path.exists()


def test_d_deletes_at_once_and_u_undoes_the_last_delete(backend: FakeBackend):
    async def steps(pilot, app):
        await to_review(pilot)
        await pilot.press("down", "d", "d")
        assert isinstance(app.screen, ReviewScreen)
        await pilot.press("u")
        assert app.screen.current.utterance.id == "u0003"
        note = next(i for i, e in enumerate(app.screen.entries) if isinstance(e, Note))
        app.screen.options.highlighted = note
        await pilot.press("d")

    run(backend, steps)
    session = session_of(backend)
    ids = [u.id for u in session.read_transcript()]
    assert ids[:2] == ["u0001", "u0003"] and "u0002" not in ids
    assert all(not isinstance(a, Note) for a in session.read_annotations())


def test_r_asks_then_transcribes_again_and_comes_back(backend: FakeBackend):
    async def steps(pilot, app):
        await to_review(pilot)
        await pilot.press("r")
        assert isinstance(app.screen, Confirm)
        await pilot.press("n", "r", "y")
        await pilot.pause(0.3)
        assert isinstance(app.screen, ReviewScreen)

    run(backend, steps)
    assert backend.wrap is not None and backend.wrap.transcribed == 2


def test_w_writes_and_esc_leaves_for_later(backend: FakeBackend):
    async def steps(pilot, app):
        await to_review(pilot)
        await pilot.press("w")
        await pilot.pause(0.3)
        assert isinstance(app.screen, SavedScreen)
        await pilot.press("enter")
        await to_review(pilot)
        await pilot.press("escape")
        assert isinstance(app.screen, StartScreen)

    run(backend, steps)
    assert backend.wrap is not None and len(backend.wrap.written) == 1


def option_text(app, index: int) -> str:
    console = Console(width=120, record=True, file=io.StringIO())
    console.print(app.screen.options.get_option_at_index(index).prompt)
    return console.export_text()


def test_v_names_the_whole_voice_with_the_suggestion_and_u_undoes_it(tmp_path: Path):
    backend = FakeBackend(tmp_path, require_consent=False)
    backend.wrap = FakeWrapUp(tmp_path / "2026-12-14_093000")
    scenes.wrap_up(backend.wrap)
    scenes.transcript_with_voices(backend.wrap, tmp_path / "review")

    async def steps(pilot, app):
        await to_review(pilot)
        assert isinstance(app.screen, ReviewScreen)
        assert "A · Priya?" in option_text(app, 0)
        await pilot.press("v")
        assert isinstance(app.screen, TextPrompt) and app.screen.label == "Voice A, 6 lines"
        await pilot.press("enter")
        await pilot.pause()
        assert "Priya" in option_text(app, 0) and "A ·" not in option_text(app, 0)
        await pilot.press("u")
        await pilot.pause()
        assert "A · Priya?" in option_text(app, 0)
        await pilot.press("v", "ctrl+a", "ctrl+k", *"Pri Patel", "enter")
        await pilot.pause()

    run(backend, steps)
    speakers = {u.id: u.speaker for u in session_of(backend).read_transcript() if u.voice == "A"}
    assert set(speakers.values()) == {"Pri Patel"}


def test_v_is_off_on_a_line_without_a_voice(backend: FakeBackend):
    async def steps(pilot, app):
        await to_review(pilot)
        await pilot.press("v")
        assert isinstance(app.screen, ReviewScreen)

    run(backend, steps)


FLUMOX_LINE = ("down",) * 10


async def edit_flumox(pilot) -> None:
    await to_review(pilot)
    await pilot.press(*FLUMOX_LINE, "enter", "ctrl+a", "ctrl+k", *"Can I add one thing about the Flumox rollout?")
    await pilot.press("enter")
    await pilot.pause()


def test_an_edit_offers_the_new_dictionary_words_and_enter_adds_them(backend: FakeBackend):
    async def steps(pilot, app):
        await edit_flumox(pilot)
        assert isinstance(app.screen, AddWords) and app.screen.pairs == [("flu mocks", "Flumox")]
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ReviewScreen)

    run(backend, steps)
    assert backend.editor.settings.dictionary.replace == {"flu mocks": "Flumox"}
    edited = next(u for u in session_of(backend).read_transcript() if u.id == "u0009")
    assert edited.text == "Can I add one thing about the Flumox rollout?" and edited.edited


def test_space_unpicks_a_word_and_esc_skips(backend: FakeBackend):
    async def steps(pilot, app):
        await edit_flumox(pilot)
        await pilot.press("space", "enter")
        await pilot.pause()
        assert isinstance(app.screen, ReviewScreen)
        await pilot.press("enter", "ctrl+a", "ctrl+k", *"Can I add one thing about the Flumox move?", "enter")
        await pilot.pause()
        assert isinstance(app.screen, AddWords)
        await pilot.press("escape")

    run(backend, steps)
    assert backend.editor.saved == []


def test_no_offer_for_a_word_in_the_dictionary(backend: FakeBackend):
    settings = backend.editor.settings
    backend.editor.settings = replace(settings, dictionary=DictionaryConfig(replace={"flu mocks": "Flumox"}))

    async def steps(pilot, app):
        await edit_flumox(pilot)
        assert isinstance(app.screen, ReviewScreen)

    run(backend, steps)
    assert backend.editor.saved == []


def test_e_edits_a_suggestion_before_it_is_added(backend: FakeBackend):
    async def steps(pilot, app):
        await edit_flumox(pilot)
        await pilot.press("e")
        assert isinstance(app.screen, TextPrompt) and app.screen.value == "flu mocks = Flumox"
        await pilot.press("ctrl+a", "ctrl+k", *"flu mocks rollout = Flumox rollout", "enter")
        await pilot.pause()
        assert isinstance(app.screen, AddWords) and app.screen.pairs == [("flu mocks rollout", "Flumox rollout")]
        await pilot.press("e", "ctrl+a", "ctrl+k", *"no equals sign", "enter")
        await pilot.pause()
        assert app.screen.pairs == [("flu mocks rollout", "Flumox rollout")]
        await pilot.press("enter")
        await pilot.pause()

    run(backend, steps)
    assert backend.editor.settings.dictionary.replace == {"flu mocks rollout": "Flumox rollout"}
