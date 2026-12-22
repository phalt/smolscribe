import json
from datetime import date

from smolscribe.finds import FINDS_NAME, WEIGHTS, Find, claim_item, found_items, read_finds, roll
from smolscribe.model import Utterance
from smolscribe.store.session import Session
from tests.process.test_pipeline import meeting  # noqa: F401  (fixture)

TODAY = date(2026, 12, 22)


def says(session: Session, words: str) -> None:
    session.write_transcript([Utterance("u0001", 0.0, 1.0, "mic", "Edited.", words)])


def words_that_roll(session_id: str, *, gives_item: bool) -> str:
    return next(w for n in range(1000) if (roll(session_id, w := f"words {n}", set()) is not None) == gives_item)


def test_the_same_words_give_the_same_item_and_about_one_session_in_four_gives_one():
    rolls = [roll(f"session {n}", "hello", set()) for n in range(4000)]
    assert rolls == [roll(f"session {n}", "hello", set()) for n in range(4000)]
    assert 0.22 < sum(item is not None for item in rolls) / 4000 < 0.28
    assert set(rolls) == {None, *WEIGHTS}


def test_no_item_comes_twice_and_the_set_ends():
    found: list[str] = []
    for n in range(1000):
        item = roll(f"session {n}", "hello", found)
        if item is not None:
            found.append(item)
    assert sorted(found) == sorted(WEIGHTS)


def test_a_session_with_no_words_gives_nothing():
    assert all(roll(f"session {n}", " \n", set()) is None for n in range(100))


def test_a_session_gives_one_item_and_the_file_has_no_words_or_hash(meeting: Session):  # noqa: F811
    words = words_that_roll(meeting.id, gives_item=True)
    says(meeting, words)
    item = claim_item(meeting, TODAY)
    assert item is not None
    path = meeting.path.parent / FINDS_NAME
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "item": item,
        "session": meeting.id,
        "found": "2026-12-22",
    }
    assert read_finds(path.parent) == [Find(item, meeting.id, TODAY)]
    assert found_items(path.parent) == [item]

    assert claim_item(meeting, TODAY) is None
    assert len(read_finds(path.parent)) == 1


def test_an_unlucky_session_writes_no_file(meeting: Session):  # noqa: F811
    says(meeting, words_that_roll(meeting.id, gives_item=False))
    assert claim_item(meeting, TODAY) is None
    assert not (meeting.path.parent / FINDS_NAME).exists()


def test_a_broken_file_gives_no_item_and_stays(meeting: Session):  # noqa: F811
    says(meeting, words_that_roll(meeting.id, gives_item=True))
    path = meeting.path.parent / FINDS_NAME
    path.write_text('{"item": "dragon"}\n', encoding="utf-8")
    assert claim_item(meeting, TODAY) is None
    assert found_items(path.parent) == []
    assert path.read_text(encoding="utf-8") == '{"item": "dragon"}\n'


def test_a_missing_transcript_gives_no_item(meeting: Session):  # noqa: F811
    assert claim_item(meeting, TODAY) is None
