"""Runs the real `smolscribe` command, with the real backend and a real home folder, in a pseudo-terminal.

The other TUI tests use a fake backend and short default values, and they read widget state. These tests read
the screen, so a row that should show a value and shows none fails. See tests/e2e/README.md.
"""

import importlib
import inspect
import json
import os
import pkgutil
import shutil
import subprocess
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
import tomlkit
import typer
from textual.screen import Screen
from tomlkit.items import Table
from typer.core import TyperGroup

from smolscribe import finds, platform, wrapup
from smolscribe.asr.catalog import CATALOG
from smolscribe.cli import app as cli_app
from smolscribe.config import MASCOT_ITEMS
from smolscribe.model import AsrModel
from smolscribe.store.session import Session
from smolscribe.tui import screens
from smolscribe.tui.screens.settings_fields import FIELDS, SECTIONS, item_label
from smolscribe.tui.screens.start import StartScreen
from tests.capture.pulse_server import ROOM_SINK, needs_pulseaudio
from tests.e2e.conftest import MINE
from tests.e2e.journey import Step, intended, row_problems
from tests.e2e.terminal import KEYS, Terminal, command

CHECKOUT = Path(__file__).parents[2]
SIZES = [(80, 24), (100, 30), (160, 45)]
HOME_SIZES = [("clean", (100, 30))] + [("lived-in", size) for size in SIZES]
if os.environ.get(MINE):
    HOME_SIZES += [("mine", size) for size in SIZES]
START = "Recorded time, last 7 days"
SETTINGS = "smolscribe · Settings"
REVIEW = "smolscribe · Review"
EDIT_ZOETTY = ("l", "enter", *["down"] * 6, "enter", "ctrl+a", "ctrl+k", *"Show the zoetty clip in the demo.", "enter")
CALL_TEST = "tests/linux/test_real_app.py::test_a_meeting_from_the_start_screen_to_the_note"
# A real PulseAudio source name, from `pactl list sources short` with a USB mic. Also in homes/linux/.
LINUX_MIC = "alsa_input.usb-Generic_Blue_Microphones_2021-00.analog-stereo"


def to_section(key: str) -> tuple[str, ...]:
    return ("c", *["down"] * list(SECTIONS).index(key))


def to_row(section: str, key: str) -> tuple[str, ...]:
    """Keys from the start screen to the row for `key` in a settings section."""
    keys = [path for path, _, _ in FIELDS[section] if path is not None]
    return (*to_section(section), "right", *["down"] * keys.index(key))


SETTINGS_STEPS = [Step(("c",), "Settings › General", SETTINGS)] + [
    Step(("down",), f"Settings › {label}", label) for label in list(SECTIONS.values())[1:]
]

# Each screen in smolscribe.tui.screens, and the steps that reach it from the start screen with the lived-in home.
SCREENS: dict[str, list[Step] | str] = {
    "StartScreen": [Step((), "Start", START)],
    "ConsentScreen": [Step(("m",), "Consent", "smolscribe · Meeting")],
    "ReadyScreen": [Step(("m", "y", "y"), "Ready", "Ready?")],
    "DoctorScreen": [Step(("d",), "Doctor", "smolscribe · Doctor")],
    "ModelsScreen": [Step(("s",), "Models", "smolscribe · Models")],
    "SessionsScreen": [Step(("l",), "Sessions", "smolscribe · Sessions")],
    "AskScreen": [Step(("a",), "Ask", "Ask a question")],
    "SettingsScreen": SETTINGS_STEPS,
    "TextPrompt": [Step((*to_row("general", "general.user_name"), "enter"), "Settings › Name", "Esc: cancel")],
    "Picker": [Step((*to_row("general", "ui.theme"), "enter"), "Settings › Theme", "Tokyo Night")],
    "Confirm": [Step((*to_section("profiles"), "right", "x"), "Delete profile", "Delete profile")],
    "TemplatesScreen": [Step((*to_row("templates", "templates"), "enter"), "Templates", "smolscribe · Templates")],
    "DictionaryScreen": [Step((*to_section("dictionary"), "right", "enter"), "Dictionary", "smolscribe · Dictionary")],
    "PromptScreen": [Step((*to_section("prompt"), "right", "enter"), "Prompt", "smolscribe · Prompt")],
    "RecordingScreen": CALL_TEST,
    "Help": [Step(("l", "enter"), "Review", REVIEW), Step(("question_mark",), "Review keys", "Review keys")],
    "ProcessingScreen": CALL_TEST,
    "WizardScreen": [Step(("l", "enter", "w"), "Wrap up", "smolscribe · Wrap up")],
    "SavedScreen": "tests/e2e/test_real_app.py::test_smol_finds_an_item_and_wears_it",
    "ReviewScreen": [Step(("l", "enter"), "Review", REVIEW)],
    "MoveNote": [Step(("l", "enter"), "Review", REVIEW), Step(("m",), "Move note", "Moving note")],
    "ConfirmDelete": "tests/e2e/test_real_app.py::test_models_screen_deletes_a_model_not_in_use",
    "AddWords": [Step(EDIT_ZOETTY, "Add to dictionary", "Add to dictionary?")],
    "ConfirmStop": CALL_TEST,
}
JOURNEYS = [name for name, steps in SCREENS.items() if isinstance(steps, list) and name != "SettingsScreen"]


def screen_classes() -> set[str]:
    found = set()
    for info in pkgutil.iter_modules(screens.__path__):
        module = importlib.import_module(f"{screens.__name__}.{info.name}")
        for name, cls in inspect.getmembers(module, inspect.isclass):
            if issubclass(cls, Screen) and cls.__module__ == module.__name__:
                found.add(name)
    return found


def drive(home: Path, size: tuple[int, int], steps: list[Step]) -> tuple[list[str], list[str]]:
    """Runs the steps in process and in the terminal. Gives the screen class after each step, and the problems."""
    plan_home = home.parent / f"{home.name}-plan"
    shutil.copytree(home, plan_home, symlinks=True)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("HOME", str(plan_home))
        plan = intended(size, steps)
    shutil.rmtree(plan_home)
    problems: list[str] = []
    with Terminal(home, size) as term:
        term.wait_for(START)
        for step, (_, rows) in zip(steps, plan, strict=True):
            term.press(*step.keys)
            term.wait_for(step.wait)
            term.settle()
            problems += row_problems(term.lines(), rows)
        if problems:
            problems.append(f"Last screen:\n{term.text()}")
    return [name for name, _ in plan], problems


def test_every_screen_has_a_journey() -> None:
    assert screen_classes() == set(SCREENS)
    for screen, where in SCREENS.items():
        if isinstance(where, str):
            path, name = where.split("::")
            assert f"def {name}(" in (CHECKOUT / path).read_text(encoding="utf-8"), f"{screen}: no test {where}"


@pytest.mark.parametrize(
    ("user_home", "size"), HOME_SIZES, indirect=["user_home"], ids=[f"{h}-{w}x{r}" for h, (w, r) in HOME_SIZES]
)
def test_settings_shows_every_section_and_value(user_home: Path, size: tuple[int, int]) -> None:
    visited, problems = drive(user_home, size, SETTINGS_STEPS)
    assert set(visited) == {"SettingsScreen"}
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
@pytest.mark.parametrize("screen", JOURNEYS)
def test_screen_shows_every_value(user_home: Path, screen: str) -> None:
    steps = SCREENS[screen]
    assert isinstance(steps, list)
    visited, problems = drive(user_home, (100, 30), steps)
    assert visited[-1] == screen
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_review_deletes_a_note_and_a_line_but_not_a_pause(user_home: Path, size: tuple[int, int]) -> None:
    (session,) = (user_home / ".local/share/smolscribe/sessions").glob("*/")
    events = (session / "events.jsonl").read_bytes()
    with Terminal(user_home, size) as term:
        term.wait_for(START)
        term.press("l", "enter")
        term.wait_for(REVIEW)
        term.wait_for("d Delete")
        assert "Sam joins late" in term.text()
        assert "d Delete" in term.text() and "u Undo" not in term.text()
        term.press("d")
        term.settle()
        assert "Sam joins late" not in term.text()
        assert "u Undo" in term.text()
        term.press("u")
        term.settle()
        assert "Sam joins late" in term.text()
        term.press("d", "d")
        term.settle()
        assert "So for Nimbus we need to ship." not in term.text()
        term.press(*["down"] * 6, "d")
        term.settle()
        assert "Paused" in term.text()
    transcript = (session / "transcript.jsonl").read_text()
    annotations = (session / "annotations.jsonl").read_text()
    assert "So for Nimbus" not in transcript and "Agreed." in transcript
    assert "Sam joins late" not in annotations and "Check quarterly targets" in annotations
    assert (session / "events.jsonl").read_bytes() == events


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_review_edit_adds_a_dictionary_word(user_home: Path, size: tuple[int, int]) -> None:
    (session,) = (user_home / ".local/share/smolscribe/sessions").glob("*/")
    config = user_home / ".config/smolscribe/config.toml"
    with Terminal(user_home, size) as term:
        term.wait_for(START)
        term.press(*EDIT_ZOETTY)
        term.wait_for("Add to dictionary?")
        assert "zo etty = zoetty" in term.text(), term.text()
        assert "Space: pick" in term.text() and "Esc: skip" in term.text()
        term.press("enter")
        term.wait_for("Added zo etty = zoetty,")
        assert "1 more line" in term.text(), term.text()
        assert "The zoetty docs need it too." in term.text(), term.text()
    assert '"zo etty" = "zoetty"' in config.read_text()
    assert '"Nim bus" = "Nimbus"' in config.read_text()
    transcript = (session / "transcript.jsonl").read_text()
    assert "The zoetty docs need it too." in transcript and "The zo etty docs need it too." in transcript


@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_review_marks_shift_keys(user_home: Path) -> None:
    with Terminal(user_home, (160, 45)) as term:
        term.wait_for(START)
        term.press("l", "enter")
        term.wait_for(REVIEW)
        term.wait_for("esc Later")
        assert "⇧? Help" in term.text() and "⇧L Label all" in term.text()
        term.press("question_mark")
        term.wait_for("Review keys")
        assert "⇧?" in term.text() and "⇧L" in term.text()


@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_start_screen_shows_every_key(user_home: Path) -> None:
    with Terminal(user_home, (80, 24)) as term:
        term.wait_for(START)
        for binding in StartScreen.BINDINGS:
            description = getattr(binding, "description", "")
            assert description in term.text(), f"{description!r} is not on the start screen:\n{term.text()}"


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_start_screen_shows_the_session_totals(user_home: Path, size: tuple[int, int]) -> None:
    with Terminal(user_home, size) as term:
        term.wait_for(START)
        term.settle()
        text = term.text()
        assert "Sprint planning: Nimbus" in text, text
        assert "Sessions" in text and "Words" in text, text
        assert ("Notes per day" in text) == (size[1] >= 30), text


def move_session_to_today_with_a_label(home: Path, label: str) -> Path:
    (old,) = (home / ".local/share/smolscribe/sessions").glob("*/")
    now = datetime.now(UTC).replace(microsecond=0)
    new = old.with_name(now.strftime("%Y-%m-%d_%H%M%S"))
    old.rename(new)
    meta = (new / "meta.toml").read_text()
    meta = meta.replace(old.name, new.name).replace("2026-12-13T14:00:05+00:00", now.isoformat())
    (new / "meta.toml").write_text(meta)
    lines = (new / "transcript.jsonl").read_text().splitlines()
    labelled = json.loads(lines[2]) | {"speaker": label}
    (new / "transcript.jsonl").write_text("\n".join([*lines[:2], json.dumps(labelled), *lines[3:]]) + "\n")
    return new


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_start_screen_shows_the_people_you_meet(user_home: Path, size: tuple[int, int]) -> None:
    move_session_to_today_with_a_label(user_home, "Priya Ramaswamy-Okonkwo")
    with Terminal(user_home, size) as term:
        term.wait_for(START)
        term.settle()
        text = term.text()
        assert ("People, last 30 days" if size[0] >= 100 else "People") in text, text
        rows = [line for line in term.lines() if "Sam" in line or "Priya" in line]
        assert len(rows) == 2 and all(" 1 " in row or row.rstrip().endswith(" 1") for row in rows), text
        assert any("Priya" in row and "…" in row for row in rows), text


def cache_model(home: Path, model: AsrModel) -> Path:
    folder = home / ".cache/huggingface/hub" / f"models--{model.repo.replace('/', '--')}"
    commit = "0" * 40
    (folder / "refs").mkdir(parents=True)
    (folder / "refs/main").write_text(commit)
    for index, name in enumerate(model.files):
        blob = folder / "blobs" / f"{index:040d}"
        blob.parent.mkdir(exist_ok=True)
        blob.write_bytes(b"x" * 1000)
        link = folder / "snapshots" / commit / name
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(f"../../blobs/{blob.name}")
    return folder


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_models_screen_deletes_a_model_not_in_use(user_home: Path, size: tuple[int, int]) -> None:
    config_file = user_home / ".config/smolscribe/config.toml"
    document = tomlkit.parse(config_file.read_text(encoding="utf-8"))
    asr = document["asr"]
    assert isinstance(asr, Table)
    asr["model"] = "paul-hallett/parakeet-tdt-0.6b-v3-finetuned-nimbus"
    config_file.write_text(tomlkit.dumps(document), encoding="utf-8")
    other = CATALOG[str(asr["backend"])][0]
    folder = cache_model(user_home, other)
    with Terminal(user_home, size) as term:
        term.wait_for(START)
        term.press("s")
        term.wait_for("smolscribe · Models")
        term.wait_for("d Delete")
        term.press("d")
        term.wait_for("Delete model?")
        assert other.name in term.text(), term.text()
        term.press("n")
        term.wait_for("d Delete")
        assert folder.exists()
        term.press("d")
        term.wait_for("Delete model?")
        term.press("y")
        term.wait_for(f"Deleted {other.name}")
        term.settle()
        assert "d Delete" not in term.text(), term.text()
    assert not folder.exists()


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_models_screen_switches_to_the_nemotron_backend(user_home: Path, size: tuple[int, int]) -> None:
    nemotron = CATALOG["onnx-nemotron"][0]
    cache_model(user_home, nemotron)
    config_file = user_home / ".config/smolscribe/config.toml"
    with Terminal(user_home, size) as term:
        term.wait_for(START)
        term.press("s")
        term.wait_for("smolscribe · Models")
        term.settle()
        lines = term.lines()
        in_use, row = (next(y for y, line in enumerate(lines) if text in line) for text in ("◆", nemotron.name))
        assert all(text in lines[row] for text in ("32 languages", "0.8 GB", "✓")), term.text()
        term.press(*["down"] * (row - in_use))  # The Mac lists more models before Nemotron than Linux does.
        term.settle()
        term.press("enter")
        term.wait_for(f"◆ {nemotron.name}")
    asr = tomlkit.parse(config_file.read_text(encoding="utf-8"))["asr"]
    assert isinstance(asr, Table)
    assert (asr["backend"], asr["model"]) == ("onnx-nemotron", nemotron.repo)


@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_templates_screen_lists_every_template(user_home: Path) -> None:
    editor = wrapup.Backend().editor
    names = [name for name, _ in editor.template_list(editor.load())]
    assert "one-on-one.md.j2" in names
    steps = SCREENS["TemplatesScreen"]
    assert isinstance(steps, list)
    with Terminal(user_home, (100, 30)) as term:
        term.wait_for(START)
        for step in steps:
            term.press(*step.keys)
            term.wait_for(step.wait)
        for name in names:
            assert name in term.text(), f"template {name!r} is not on the screen:\n{term.text()}"


@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_wrap_up_folder_keeps_the_profile_folder(user_home: Path) -> None:
    folder = wrapup.Backend().editor.load().profile("meeting").folder
    assert "{{" in folder
    with Terminal(user_home, (100, 30)) as term:
        term.wait_for(START)
        term.press("l", "enter", "w")
        term.wait_for("smolscribe · Wrap up")
        term.settle()
        assert folder_row(term.lines()) == folder, term.text()
        term.press("tab", "enter")
        term.wait_for("Type to filter or add")
        term.press("enter")
        term.wait_for("▶ Process")
        term.settle()
        assert folder_row(term.lines()) == folder, term.text()


@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_wrap_up_empty_title_says_auto(user_home: Path) -> None:
    with Terminal(user_home, (100, 30)) as term:
        term.wait_for(START)
        term.press("l", "enter", "w")
        term.wait_for("smolscribe · Wrap up")
        term.wait_for("Sprint planning: Nimbus")
        term.settle()
        term.press("ctrl+a", "ctrl+k")
        term.wait_for("Auto")
        term.settle()
        title = next(line for line in term.lines() if "Title  " in line)
        assert "Auto" in title and "Nimbus" not in title, term.text()


@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_the_prompt_saves_the_letters_typed_just_before_the_key(user_home: Path) -> None:
    with Terminal(user_home, (100, 30)) as term:
        term.wait_for(START)
        term.press(*to_section("prompt"), "right", "enter")
        term.wait_for("smolscribe · Prompt")
        term.press("Be brief. " + KEYS["ctrl+s"])
        term.wait_for("Saved")
    prompt = user_home / ".config/smolscribe/prompts/summary.md"
    assert prompt.read_text().startswith("Be brief. ")


@pytest.mark.parametrize("key", ["ctrl+s", "escape"])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_wrap_up_keeps_the_whole_title_when_the_next_key_comes_at_once(user_home: Path, key: str) -> None:
    (session,) = (user_home / ".local/share/smolscribe/sessions").glob("*/")
    with Terminal(user_home, (100, 30)) as term:
        term.wait_for(START)
        term.press("l", "enter", "w")
        term.wait_for("▶ Process")
        term.settle()
        term.press("ctrl+a", "ctrl+k")
        term.press("Etchings call" + KEYS[key])
        term.wait_for("✓ Written" if key == "ctrl+s" else REVIEW)
    assert 'title = "Etchings call"' in (session / "meta.toml").read_text()


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_smol_finds_an_item_and_wears_it(user_home: Path, size: tuple[int, int]) -> None:
    """The session gives an item only for some words, so the test changes the raw text until it does."""
    sessions = user_home / ".local/share/smolscribe/sessions"
    session = Session.open(sessions / "2026-12-13_140005")
    lines = session.read_transcript()
    had = finds.found_items(sessions)
    for n in range(1000):
        lines[0] = replace(lines[0], raw=f"{lines[0].text} {n}")
        item = finds.roll(session.id, "\n".join(line.raw for line in lines), had)
        if item is not None:
            break
    else:
        pytest.fail("no words give an item")
    session.write_transcript(lines)
    label = item_label(item)
    with Terminal(user_home, size) as term:
        term.wait_for(START)
        term.press("l", "enter", "w")
        term.wait_for("▶ Process")
        term.settle()
        term.press("ctrl+s")
        term.wait_for("✧ Smol found")
        assert label.lower() in term.text(), term.text()
        term.press("enter")
        term.wait_for(START)
        term.press(*to_row("mascot", "mascot.item"), "enter")
        term.wait_for("Item  3/10")
        term.settle()
        assert label in term.text() and term.text().count("???") == 7, term.text()
    assert finds.found_items(sessions) == sorted([*had, item], key=MASCOT_ITEMS.index)


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_a_theme_file_colours_the_app_and_shows_in_settings(user_home: Path, size: tuple[int, int]) -> None:
    with Terminal(user_home, size) as term:
        term.wait_for(START)
        assert "Theme" not in term.text(), term.text()
        assert (0x1D, 0x20, 0x21) in term.backgrounds
        term.press(*to_row("general", "ui.theme"))
        term.settle()
        assert "hard contrast for the eve" in term.text(), term.text()
        term.press("enter")
        term.wait_for("Tokyo Night")
        assert "Gruvbox Dark, hard contrast for the evening" in term.text(), term.text()


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_a_broken_theme_file_starts_with_the_default_theme_and_says_why(user_home: Path, size: tuple[int, int]) -> None:
    theme = user_home / ".config/smolscribe/themes/gruvbox-dark-hard-contrast.toml"
    theme.write_text(theme.read_text().replace('accent = "#d3869b"', 'accent = "purple"'))
    with Terminal(user_home, size) as term:
        term.wait_for(START)
        term.wait_for("'purple'")
        assert "'accent'" in term.text() and "must be a colour" in term.text(), term.text()
        assert (0x1E, 0x1E, 0x2E) in term.backgrounds
        assert (0x1D, 0x20, 0x21) not in term.backgrounds


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("how", ["option", "env"])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_a_vault_for_this_run_shows_in_settings_and_leaves_the_config(
    user_home: Path, how: str, size: tuple[int, int]
) -> None:
    vault = user_home / "Documents/Obsidian/Nimbus team notes"
    vault.mkdir(parents=True)
    config_file = user_home / ".config/smolscribe/config.toml"
    before = config_file.read_text()
    args, env = (("--vault", str(vault)), None) if how == "option" else ((), {"SMOLSCRIBE_VAULT": str(vault)})
    with Terminal(user_home, size, args=args, env=env) as term:
        term.wait_for(START)
        term.press(*to_row("general", "general.vault"))
        term.wait_for("Nimbus team")
        assert "Obsidian/Nimbus team" in term.text(), term.text()
    assert config_file.read_text() == before


def test_a_missing_vault_folder_stops_with_an_error(tmp_path: Path) -> None:
    missing = tmp_path / "No such vault"
    out = subprocess.run(
        [command(), "--vault", str(missing)], capture_output=True, text=True, env={"HOME": str(tmp_path)}
    )
    assert out.returncode == 1
    assert f"Error: the vault folder {missing} does not exist." in out.stderr


def folder_row(lines: list[str]) -> str:
    row = next(line for line in lines if "Folder  " in line)
    return row.split("Folder", 1)[1].strip(" │")


def test_help_lists_every_command() -> None:
    out = subprocess.run([command(), "--help"], capture_output=True, text=True, check=True, env={"COLUMNS": "200"})
    group = typer.main.get_command(cli_app)
    assert isinstance(group, TyperGroup)
    for name in group.commands:
        assert name in out.stdout, f"{name!r} is not in `smolscribe --help`:\n{out.stdout}"


def test_command_runs_this_checkout() -> None:
    """`uv run smolscribe` must import the code in this checkout, not an older copy."""
    python = command().read_text().splitlines()[0].removeprefix("#!")
    code = "import smolscribe; print(smolscribe.__file__)"
    out = subprocess.run([python, "-c", code], capture_output=True, text=True, check=True, cwd="/")
    assert Path(out.stdout.strip()).resolve().is_relative_to(CHECKOUT / "src"), out.stdout


needs_linux = pytest.mark.skipif(platform.profile() is not platform.LINUX, reason="needs Linux")


@needs_linux
@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["linux"], indirect=True)
def test_linux_settings_shows_the_pulseaudio_mic(user_home: Path, size: tuple[int, int]) -> None:
    visited, problems = drive(user_home, size, SETTINGS_STEPS)
    assert set(visited) == {"SettingsScreen"}
    assert not problems, "\n".join(problems)


@needs_linux
@needs_pulseaudio
@pytest.mark.parametrize("user_home", ["linux"], indirect=True)
def test_linux_mic_picker_lists_the_pulseaudio_sources(user_home: Path, pulse_server: str) -> None:
    load = ["pactl", "load-module", "module-remap-source", f"master={ROOM_SINK}.monitor", f"source_name={LINUX_MIC}"]
    module = subprocess.run(load, capture_output=True, text=True, check=True).stdout.strip()
    try:
        with Terminal(user_home, (100, 30), env={"PULSE_SERVER": pulse_server}) as term:
            term.wait_for(START)
            term.press(*to_row("capture", "capture.mic_device"), "enter")
            term.wait_for(LINUX_MIC)
            text = term.text()
    finally:
        subprocess.run(["pactl", "unload-module", module], check=True)
    assert "Default" in text and "mic" in text, text
    assert ".monitor" not in text, text


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_review_labels_a_voice_from_its_suggestion(user_home: Path, size: tuple[int, int]) -> None:
    (session,) = (user_home / ".local/share/smolscribe/sessions").glob("*/")
    with Terminal(user_home, size) as term:
        term.wait_for(START)
        term.press("l", "enter")
        term.wait_for(REVIEW)
        assert "B · Sam?" in term.text() and "Alex" in term.text()
        term.press(*["down"] * 5, "v")
        term.wait_for("Voice B, 2 lines")
        assert "Sam" in term.text()
        term.press("enter")
        term.settle()
        assert "B · Sam?" not in term.text() and "u Undo" in term.text()
    speakers = [
        (u["voice"], u["speaker"]) for u in map(json.loads, (session / "transcript.jsonl").open()) if "voice" in u
    ]
    assert speakers == [("A", None), ("B", "Sam"), ("B", "Sam"), ("B", "Alex")]


@pytest.mark.parametrize("size", SIZES, ids=[f"{w}x{r}" for w, r in SIZES])
@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_sessions_t_deletes_the_transcript_but_keeps_meta(user_home: Path, size: tuple[int, int]) -> None:
    (session,) = (user_home / ".local/share/smolscribe/sessions").glob("*/")
    with Terminal(user_home, size) as term:
        term.wait_for(START)
        term.press("l")
        term.wait_for("Transcribed")
        assert "t Delete transcript" in term.text(), term.text()
        term.press("t")
        term.wait_for("Delete transcript?")
        assert "Sprint planning: Nimbus" in term.text(), term.text()
        term.press("y")
        term.wait_for("Scrubbed")
        assert "Transcript deleted:" in term.text(), term.text()
        assert "t Delete transcript" not in term.text(), term.text()
    assert sorted(p.name for p in session.iterdir()) == ["meta.toml"]
    meta = (session / "meta.toml").read_text()
    assert 'title = "Sprint planning: Nimbus"' in meta and "transcript_deleted_at" in meta


@pytest.mark.parametrize("user_home", ["lived-in"], indirect=True)
def test_start_deletes_transcripts_30_days_after_the_note(user_home: Path) -> None:
    (session,) = (user_home / ".local/share/smolscribe/sessions").glob("*/")
    meta = session / "meta.toml"
    meta.write_text(meta.read_text() + "\n[retention]\nkeep_audio = false\nnote_written_at = 2000-01-01T09:00:00Z\n")
    with Terminal(user_home, (100, 30)) as term:
        term.wait_for(START)
        term.wait_for("Transcripts deleted: 1 sessions")
    assert not (session / "transcript.jsonl").exists()
    assert (session / "meta.toml").is_file()
