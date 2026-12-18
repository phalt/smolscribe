import pytest

from smolscribe.asr.dictionary import Dictionary, suggest
from smolscribe.model import Utterance

KRAKEN = Dictionary(terms=["Kraken"], replace={"crack end": "Kraken", "cracken": "Kraken"})


@pytest.mark.parametrize(
    ("raw", "text"),
    [
        ("So for crack end we need to ship.", "So for Kraken we need to ship."),
        ("Crack end, before Friday.", "Kraken, before Friday."),
        ("CRACK END", "Kraken"),
        ("the crack\n  end release", "the Kraken release"),
        ("cracken.", "Kraken."),
        ("(crack end)", "(Kraken)"),
        ("crack ending soon", "crack ending soon"),
        ("crack the code", "crack the code"),
        ("crackend", "crackend"),
        ("crack_end", "crack_end"),
        ("über-crack end", "über-Kraken"),
    ],
)
def test_replacement_is_whole_word_and_case_insensitive(raw: str, text: str):
    assert KRAKEN.apply_text(raw) == text


def test_case_sensitive_replacement_matches_case():
    exact = Dictionary(replace={"crack end": "Kraken"}, case_insensitive=False)
    assert exact.apply_text("Crack end and crack end") == "Crack end and Kraken"


def test_the_longest_source_wins_and_targets_are_not_replaced_again():
    words = Dictionary(replace={"new york": "New York", "new york times": "NYT", "NYT": "wrong"})
    assert words.apply_text("the new york times in new york") == "the NYT in New York"


def test_sources_with_symbols_match_as_written():
    assert Dictionary(replace={"c plus plus": "C++", "C++": "cpp"}).apply_text("c plus plus or C++?") == "C++ or cpp?"


def test_apply_keeps_raw_and_builds_text_from_it():
    utterance = Utterance(id="u1", start=0.0, end=1.0, channel="system", text="old", raw="crack end is late")
    result = KRAKEN.apply(utterance)
    assert result.raw == "crack end is late"
    assert result.text == "Kraken is late"
    assert KRAKEN.apply(result) == result


def test_apply_keeps_a_hand_edit():
    edited = Utterance(id="u1", start=0.0, end=1.0, channel="mic", text="my fix", raw="crack end", edited=True)
    assert KRAKEN.apply(edited) == edited


def test_one_word_sources_get_a_warning():
    warnings = KRAKEN.warnings()
    assert len(warnings) == 1
    assert "'cracken'" in warnings[0]


def test_an_empty_dictionary_changes_nothing():
    assert Dictionary().apply_text("crack end") == "crack end"
    assert Dictionary().warnings() == []


def test_an_empty_source_is_an_error():
    with pytest.raises(ValueError, match="empty"):
        Dictionary(replace={"  ": "x"})


def test_spans_mark_the_replaced_parts():
    assert KRAKEN.spans("ship crack end now") == [("ship ", False), ("Kraken", True), (" now", False)]
    assert KRAKEN.spans("crack end") == [("Kraken", True)]
    assert Dictionary().spans("as is") == [("as is", False)]
    assert Dictionary().spans("") == []


def test_one_word_sources_lists_only_single_words():
    assert KRAKEN.one_word_sources() == ["cracken"]


@pytest.mark.parametrize(
    ("old", "new", "pairs"),
    [
        ("Show the zo etty clip first.", "Show the zoetty clip first.", [("zo etty", "zoetty")]),
        ("we use cube and eighties", "we use Kubernetes", [("cube and eighties", "Kubernetes")]),
        ("Ask sam about tea roads.", "Ask Sam about Teroads.", [("sam", "Sam"), ("tea roads", "Teroads")]),
        ("the kraken thing", "the Kraken thing", [("kraken", "Kraken")]),
        ("so we ship", "So we ship", []),
        ("a cat sat", "the cat sat", []),
        ("we ship", "we ship today", []),
        ("we ship today", "we ship", []),
        ("one two three four five six", "A rewrite of it", []),
        ("So for crack end we", "So for Kraken we", []),
        ("So for cracken we", "So for Kraken we", []),
        ("tea roads and tea roads", "Teroads and Teroads", [("tea roads", "Teroads")]),
    ],
)
def test_suggest_gives_the_replacements_that_an_edit_implies(old: str, new: str, pairs: list[tuple[str, str]]):
    assert suggest(old, new, KRAKEN) == pairs
