from smolscribe.tui.fuzzy import matches, score


def test_letters_in_order_match_and_others_do_not():
    assert score("mtg", "Meetings") is not None
    assert score("gtm", "Meetings") is None


def test_a_plain_substring_wins_over_scattered_letters():
    items = ["Projects/Kraken", "Personal/Learn", "Meetings/Planning"]
    assert matches("plan", items) == ["Meetings/Planning", "Personal/Learn"]


def test_an_empty_query_keeps_the_order():
    assert matches("", ["b", "a"]) == ["b", "a"]


def test_case_does_not_matter():
    assert matches("SAM", ["Priya 1-1", "Sam 1-1"]) == ["Sam 1-1"]
