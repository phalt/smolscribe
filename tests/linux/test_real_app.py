import json
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.capture.pulse_server import MIC_SOURCE
from tests.e2e.conftest import copy_home
from tests.e2e.terminal import Terminal
from tests.linux.conftest import HUB_CACHE
from tests.linux.test_call import MIN_RECALL, TURNS, play_call, recall

START = "Recorded time, last 7 days"


@pytest.fixture
def user_home() -> Iterator[Path]:
    path = Path(tempfile.mkdtemp(prefix="home-", dir="/tmp")) / "paul"
    copy_home("linux", path)
    yield path
    shutil.rmtree(path.parent)


def open_app(home: Path, pulse_server: str, size: tuple[int, int]) -> Terminal:
    return Terminal(home, size, env={"PULSE_SERVER": pulse_server, "HF_HUB_CACHE": HUB_CACHE})


def new_session(home: Path, before: set[Path]) -> Path:
    (session,) = set((home / ".local/share/smolscribe/sessions").glob("*/")) - before
    return session


def start_meeting(term: Terminal) -> None:
    term.wait_for(START)
    term.press("m", "y", "y")
    term.wait_for("Ready?")
    term.press("enter")
    term.wait_for("● REC")


def test_a_meeting_from_the_start_screen_to_the_note(pulse_server: str, user_home: Path) -> None:
    before = set((user_home / ".local/share/smolscribe/sessions").glob("*/"))
    with open_app(user_home, pulse_server, (100, 30)) as term:
        start_meeting(term)
        term.wait_for(MIC_SOURCE)
        term.press("question_mark")
        term.wait_for("Recording keys")
        term.press("escape")
        term.wait_for("◆ ", 60)
        play_call()
        term.press("n")
        term.wait_for("Enter: save")
        term.press(*"Ask about the etchings", "enter")
        term.wait_for("Ask about the etchings")
        term.press("b")
        term.wait_for("Bookmark")
        term.press(*"Ship on Thursday", "enter")
        term.wait_for("Ship on Thursday")
        term.press("s")
        term.wait_for("Who is speaking right now?")
        term.press(*"Priya", "enter")
        term.wait_for("Priya")
        term.press("m")
        term.wait_for("MIC MUTED")
        term.press("m")
        term.press("p")
        term.wait_for("‖ PAUSED")
        term.press("p")
        term.wait_for("● REC")
        term.press("space")
        term.wait_for("Stop recording?")
        term.press("n")
        term.settle()
        assert "● REC" in term.text(), term.text()
        term.press("space")
        term.wait_for("Stop recording?")
        term.press("y")
        term.wait_for("smolscribe · Wrap up")
        term.settle()
        term.press(*"Etchings call", "ctrl+s")
        term.wait_for("smolscribe · Processing")
        term.wait_for("smolscribe · Review", 120)
        term.press("w")
        term.wait_for("✓ Written", 30)
        term.settle()
        assert "~/Documents/main/Meetings/" in term.text(), term.text()
        term.press("enter")
        term.wait_for(START)
        assert "Etchings call" in term.text(), term.text()

    session = new_session(user_home, before)
    events = [json.loads(line) for line in (session / "events.jsonl").read_text().splitlines()]
    assert [e["type"] for e in events] == ["note", "bookmark", "speaker_mark", "mute", "mute", "pause", "pause"]
    (note,) = (user_home / "Documents/main/Meetings").rglob("*Etchings call.md")
    text = note.read_text(encoding="utf-8")
    assert "Ask about the etchings" in text and "Ship on Thursday" in text
    for _, line in TURNS:
        assert recall(line, text) >= MIN_RECALL, text


@pytest.mark.parametrize("size", [(80, 24), (160, 45)], ids=["80x24", "160x45"])
def test_a_silent_call_says_how_to_fix_it_on_linux(pulse_server: str, user_home: Path, size: tuple[int, int]) -> None:
    with open_app(user_home, pulse_server, size) as term:
        start_meeting(term)
        term.wait_for("No system audio", 25)
        text = " ".join(term.text().replace("▌", " ").split())
        assert "records the default output" in text, text
        assert "System Settings" not in text and "terminal app" not in text, text
        term.press("space")
        term.wait_for("Stop recording?")
        term.press("y")
        term.wait_for("smolscribe · Wrap up")
