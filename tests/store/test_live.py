from datetime import datetime
from pathlib import Path

import pytest

from smolscribe.model import LiveLine
from smolscribe.store.fields import FormatError
from smolscribe.store.live import encode_line, parse_live
from smolscribe.store.session import Session


@pytest.fixture
def session(tmp_path: Path, started: datetime) -> Session:
    return Session.create(tmp_path, started, None)


LINES = [LiveLine("mic", 1.5, 3.25, "Ship it on Thursday."), LiveLine("system", 4.0, 5.0, "Ça marche.")]


def test_live_lines_round_trip_through_the_log(session: Session):
    with session.live_log() as log:
        for line in LINES:
            log.append(line)
    assert session.read_live() == LINES


def test_a_line_cut_short_by_a_crash_is_dropped():
    content = b"".join(encode_line(line) for line in LINES)
    assert parse_live(content[:-5], "live.jsonl") == LINES[:1]


def test_a_line_that_ends_before_it_starts_fails():
    with pytest.raises(FormatError, match="live.jsonl:1"):
        parse_live(b'{"channel": "mic", "start": 2, "end": 1, "text": "x"}\n', "live.jsonl")


def test_no_log_means_no_lines(session: Session):
    assert session.read_live() == []
