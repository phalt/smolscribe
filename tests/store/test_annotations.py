import pytest

from smolscribe.model import Bookmark, Note, SpeakerMark
from smolscribe.store.annotations import encode_annotations, parse_annotations
from smolscribe.store.fields import FormatError
from smolscribe.store.session import Session
from tests.tui import scenes


def test_annotations_round_trip():
    annotations = [Note(1.5, "Ask Sam"), Bookmark(2.0, "Ship it")]
    assert parse_annotations(encode_annotations(annotations), "a") == annotations


def test_only_notes_and_bookmarks_are_annotations():
    content = b'{"t": 1.0, "type": "speaker_mark", "speaker": "Sam", "channel": "system"}\n'
    with pytest.raises(FormatError, match="a:1"):
        parse_annotations(content, "a")


def test_a_cut_last_line_is_an_error():
    with pytest.raises(FormatError, match="a:2"):
        parse_annotations(encode_annotations([Note(1.0, "x")]) + b'{"t": 2', "a")


@pytest.fixture
def session(tmp_path) -> Session:
    class Wrap:
        review_path = None

    wrap = Wrap()
    scenes.transcript(wrap, tmp_path)
    assert wrap.review_path is not None
    return Session(wrap.review_path)


def test_without_annotations_the_notes_come_from_the_events(session: Session):
    assert not session.annotations_path.exists()
    assert session.read_annotations() == [Note(16.2, "Ask Sam for the review"), Bookmark(34.5, "Ship on Thursday")]


def test_annotations_replace_only_the_notes_of_the_events(session: Session):
    session.write_annotations([Note(3.0, "Moved")])
    events = session.read_timeline_events()
    assert [e for e in events if isinstance(e, Note | Bookmark)] == [Note(3.0, "Moved")]
    assert sum(isinstance(e, SpeakerMark) for e in events) == 3
    assert len(session.read_events()) == 5
