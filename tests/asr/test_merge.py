from smolscribe.asr.base import Segment
from smolscribe.asr.merge import merge, sentences


def words(start: float, *texts: str, step: float = 0.5) -> list[Segment]:
    return [Segment(start + i * step, start + i * step + 0.4, text) for i, text in enumerate(texts)]


def test_tokens_with_no_overlap_are_joined():
    a, b = words(0.0, " one", " two"), words(5.0, " three")
    assert merge(a, b, 15.0) == a + b


def test_the_overlap_keeps_one_copy_of_each_word():
    a = words(0.0, " a", " b", " c", " d", " e")
    b = words(1.0, " c", " d", " e", " f", " g")
    assert [t.text for t in merge(a, b, 15.0)] == [" a", " b", " c", " d", " e", " f", " g"]


def test_a_changed_word_in_the_overlap_falls_back_to_the_common_subsequence():
    a = words(0.0, " a", " b", " c", " d", " e", " f")
    b = words(0.5, " b", " x", " d", " y", " f", " g")
    assert [t.text for t in merge(a, b, 15.0)] == [" a", " b", " c", " d", " e", " f", " g"]


def test_an_empty_side_gives_the_other():
    a = words(0.0, " a")
    assert merge([], a, 15.0) == a
    assert merge(a, [], 15.0) == a


def test_sentences_end_at_a_mark_before_a_new_word():
    tokens = [
        Segment(0.0, 0.3, " Ship"),
        Segment(0.3, 0.6, " v0"),
        Segment(0.6, 0.7, ".1"),
        Segment(0.7, 0.9, "."),
        Segment(1.0, 1.3, " Done"),
        Segment(1.3, 1.4, "?"),
        Segment(1.5, 1.8, " Yes"),
    ]
    assert sentences(tokens) == [
        Segment(0.0, 0.9, "Ship v0.1."),
        Segment(1.0, 1.4, "Done?"),
        Segment(1.5, 1.8, "Yes"),
    ]


def test_no_tokens_give_no_sentences():
    assert sentences([]) == []
