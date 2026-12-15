from datetime import datetime

import pytest

from smolscribe.model import SessionInfo
from smolscribe.writers.folder import folder_error, note_folder

SESSION = SessionInfo(
    id="2026-12-15_093000",
    created=datetime(2026, 12, 15, 9, 30),
    title="Decomposition meeting",
    slug="decomposition-meeting",
    profile="meeting",
)


@pytest.mark.parametrize(
    ("pattern", "expected"),
    [
        ("Meetings/Inbox", "Meetings/Inbox"),
        ("meetings/{{ date }}", "meetings/2026-12-15"),
        ("meetings/{{ date }}/{{ slug }}", "meetings/2026-12-15/decomposition-meeting"),
        ("Journal/{{ year }}/{{ month }}/{{ day }}", "Journal/2026/12/15"),
        ("{{ profile }}/{{ title }}", "meeting/Decomposition meeting"),
    ],
)
def test_fills_the_placeholders(pattern: str, expected: str):
    assert note_folder(pattern, SESSION) == expected


def test_a_slash_in_the_title_does_not_make_a_folder():
    session = SessionInfo(id="2026-12-15_093000", created=SESSION.created, title="Q1/Q2: plan")
    assert note_folder("Meetings/{{ title }}", session) == "Meetings/Q1 Q2 plan"


def test_a_session_without_a_title_uses_its_id():
    session = SessionInfo(id="2026-12-15_093000", created=SESSION.created)
    assert note_folder("{{ title }}/{{ slug }}", session) == "2026-12-15_093000/2026-12-15_093000"


@pytest.mark.parametrize(
    ("pattern", "message"),
    [("Meetings/{{ dat }}", "'dat' is undefined"), ("Meetings/{{ date", "unexpected end")],
)
def test_folder_error_names_the_problem(pattern: str, message: str):
    error = folder_error(pattern)
    assert error is not None and message in error
    assert folder_error("Meetings/{{ date }}") is None
