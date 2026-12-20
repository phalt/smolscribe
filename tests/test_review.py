from dataclasses import replace
from pathlib import Path

import pytest

from smolscribe.model import Bookmark, Note, SpeakerMark
from smolscribe.process.merge import Line
from smolscribe.render.render import render_session
from smolscribe.review import Review
from smolscribe.store.session import Session
from tests.tui import scenes


class Wrap:
    review_path: Path | None = None


def make(root: Path) -> Session:
    wrap = Wrap()
    scenes.transcript(wrap, root)
    assert wrap.review_path is not None
    return Session(wrap.review_path)


@pytest.fixture
def session(tmp_path: Path) -> Session:
    return make(tmp_path / "sessions")


@pytest.fixture
def review(session: Session) -> Review:
    return Review(session, "Paul")


def speakers(review: Review) -> dict[str, str]:
    return {e.utterance.id: e.speaker for e in review.timeline().entries if isinstance(e, Line)}


def test_a_label_goes_to_the_transcript_and_the_rendered_note(review: Review, session: Session):
    review.label(["u0001"], "Alex")
    (first, *_) = session.read_transcript()
    assert first.speaker == "Alex" and not first.edited
    assert speakers(review)["u0001"] == "Alex"
    assert "Alex" in render_session(session, user_name="Paul")


def test_an_edit_keeps_the_raw_text(review: Review, session: Session):
    review.edit("u0009", "Can I add one thing about the Flumox rollout?")
    changed = next(u for u in session.read_transcript() if u.id == "u0009")
    assert changed.text == "Can I add one thing about the Flumox rollout?"
    assert changed.raw == "Can I add one thing about the flu mocks rollout?"
    assert changed.edited


def test_the_same_text_is_not_an_edit(review: Review, session: Session):
    review.edit("u0002", "Yes. The export fix is merged, it just needs a review.")
    assert not any(u.edited for u in session.read_transcript())


def test_a_run_is_one_speaker_on_one_channel(review: Review):
    assert review.run("u0001") == ["u0001", "u0003"]
    assert review.run("u0009") == ["u0009", "u0011", "u0012"]
    assert review.run("u0002") == ["u0002", "u0004", "u0007", "u0010", "u0013", "u0015", "u0018"]


def test_a_label_on_a_run_then_ends_the_run(review: Review):
    review.label(review.run("u0001"), "Sam")
    assert review.run("u0001") == ["u0001", "u0003", "u0005", "u0006", "u0008"]


def test_add_and_move_notes_go_to_annotations_and_events_stay(review: Review, session: Session):
    events = session.events_path.read_bytes()
    note = review.add_note("u0010", "Nimbus date")
    assert note == Note(44.8, "Nimbus date")
    moved = review.move_note(Note(16.2, "Ask Sam for the review"), "u0006")
    assert moved == Note(27.9, "Ask Sam for the review")
    first = review.move_note(Bookmark(34.5, "Ship on Thursday"), None)
    assert session.read_annotations() == [Note(27.9, "Ask Sam for the review"), Bookmark(0.0, "Ship on Thursday"), note]
    assert session.events_path.read_bytes() == events
    timeline = review.timeline()
    assert timeline.before == (first,)
    after = [e for e in timeline.entries if not isinstance(e, Line)]
    assert after == [moved, note]


def test_names_come_from_this_session_first_then_past_sessions(tmp_path: Path, session: Session, review: Review):
    from datetime import timedelta

    older = Session.create(session.path.parent, scenes.CREATED - timedelta(days=1), None)
    with older.event_log() as log:
        log.append(SpeakerMark(1.0, "Dee", "system"))
        log.append(SpeakerMark(2.0, "priya", "system"))
    review.label(["u0001"], "Alex")
    assert review.names() == ["Alex", "Sam", "Priya", "Paul", "Dee"]


def test_delete_keeps_the_rest_and_undo_puts_it_back_in_its_place(review: Review, session: Session):
    events = session.events_path.read_bytes()
    transcript = session.transcript_path.read_bytes()
    line = review.delete_line("u0003")
    note = review.delete_note(Note(16.2, "Ask Sam for the review"))
    ids = [u.id for u in session.read_transcript()]
    assert "u0003" not in ids and len(ids) == 17
    assert session.read_annotations() == [Bookmark(34.5, "Ship on Thursday")]
    review.undo(note)
    review.undo(line)
    assert session.transcript_path.read_bytes() == transcript
    assert session.read_annotations() == [Note(16.2, "Ask Sam for the review"), Bookmark(34.5, "Ship on Thursday")]
    assert session.events_path.read_bytes() == events


@pytest.fixture
def voiced(tmp_path: Path) -> Review:
    wrap = Wrap()
    scenes.transcript_with_voices(wrap, tmp_path / "sessions")
    assert wrap.review_path is not None
    return Review(Session(wrap.review_path), "Paul")


def test_suggestions_come_from_the_speaker_marks(voiced: Review):
    assert voiced.suggestions() == {"A": "Priya", "B": "Sam"}


def test_a_voice_label_names_the_unlabelled_lines_in_the_voice_and_undo_puts_them_back(voiced: Review):
    voiced.label(["u0003"], "Alex")
    ids = voiced.voice_lines("A", None)
    assert ids == ["u0001", "u0009", "u0011", "u0012", "u0016"]
    change = voiced.label(ids, "Priya")
    labels = {u.id: u.speaker for u in voiced.session.read_transcript() if u.voice == "A"}
    assert labels == {**dict.fromkeys(ids, "Priya"), "u0003": "Alex"}
    assert voiced.voice_lines("A", "Priya") == ids
    voiced.undo(change)
    labels = {u.id: u.speaker for u in voiced.session.read_transcript() if u.voice == "A"}
    assert labels == {**dict.fromkeys(ids), "u0003": "Alex"}


def test_a_suggestion_never_reaches_the_note(voiced: Review):
    note = render_session(voiced.session, user_name="Paul")
    assert "Priya?" not in note
    assert "A ·" not in note


def test_suggest_leaves_out_a_replacement_that_the_config_has(review: Review):
    old, new = "about the flu mocks rollout", "about the Flumox rollout"
    assert review.suggest(old, new, {}) == [("flu mocks", "Flumox")]
    assert review.suggest(old, new, {"Flu Mocks": "Flumox"}) == []


def test_fix_changes_lines_without_a_hand_edit(review: Review, session: Session):
    review.edit("u0001", "Morning, flu mocks team.")
    session.write_transcript(
        [
            replace(u, text="The flu mocks backfill finished.") if u.id == "u0011" else u
            for u in session.read_transcript()
        ]
    )
    assert review.fix({"flu mocks": "Flumox"}) == 2
    texts = {u.id: u.text for u in session.read_transcript()}
    assert texts["u0001"] == "Morning, flu mocks team."
    assert texts["u0009"] == "Can I add one thing about the Flumox rollout?"
    assert texts["u0011"] == "The Flumox backfill finished."
    assert review.fix({"flu mocks": "Flumox"}) == 0
