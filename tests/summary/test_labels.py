import pytest

from smolscribe.model import Labels
from smolscribe.store.labels import labels_to_toml
from smolscribe.store.labels import parse_labels as parse_labels_toml
from smolscribe.summary.base import SummaryError
from smolscribe.summary.labels import MAX_TAGS, build_labels_prompt, clean_tags, clean_title, known_tags, parse_labels


def test_tags_become_obsidian_tags():
    assert clean_tags(["#Release Plan", "nimbus", "Nimbus", "2026", "q4/budget", "  ", 7, "née--café!"]) == (
        "release-plan",
        "nimbus",
        "q4/budget",
        "née-café",
    )


def test_at_most_five_tags():
    assert len(clean_tags([f"tag{n}" for n in range(9)])) == MAX_TAGS


def test_a_title_loses_quotes_marks_and_the_end_stop():
    assert clean_title('  "Nimbus   ships on Friday."  ') == "Nimbus ships on Friday"
    assert clean_title(" ** ") is None
    long = clean_title("word " * 40)
    assert long is not None and len(long) <= 80 and not long.endswith(" ")


def test_a_reply_that_is_not_the_schema_is_an_error():
    with pytest.raises(SummaryError, match="not JSON"):
        parse_labels("Here you go: {")
    with pytest.raises(SummaryError, match="not a JSON object"):
        parse_labels('["a"]')
    assert parse_labels('{"title": 3, "tags": "x"}') == Labels()


def test_known_tags_put_the_most_used_first():
    assert known_tags([Labels(tags=("b", "a")), Labels(tags=("a",)), Labels()]) == ["a", "b"]


def test_the_prompt_has_the_summary_the_type_and_the_known_tags():
    prompt = build_labels_prompt("- Ship it.\n", profile_label="1:1", title=None, known_tags=["nimbus"])
    assert prompt.user == "Session type: 1:1\nKnown tags: nimbus\n\nSummary:\n- Ship it.\n"
    first = build_labels_prompt("x", profile_label="Meeting", title="Sync", known_tags=[])
    assert "The user named the session: Sync\nKnown tags: none yet\n" in first.user


def test_labels_toml_round_trips():
    labels = Labels("Nimbus: ships", ("nimbus", "release-plan"))
    assert parse_labels_toml(labels_to_toml(labels), "labels.toml") == labels
    assert parse_labels_toml(labels_to_toml(Labels()), "labels.toml") == Labels()
