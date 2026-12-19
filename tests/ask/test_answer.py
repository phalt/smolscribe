from datetime import date

from smolscribe.ask.answer import build_prompt, cited, quote
from smolscribe.ask.chunks import Chunk
from smolscribe.ask.index import Hit


def hit(number: int, text: str, score: float = 0.5) -> Hit:
    return Hit(
        number, Chunk("Meetings/a.md", f"Note {number}", "2026-12-12", "Transcript", "Transcript", "", text), score
    )


HITS = [
    hit(1, "**Jeremy** `00:14`: Pro goes to eight pounds.", 0.6),
    hit(2, "Free tier waits.", 0.55),
    hit(3, "Laptops.", 0.3),
]


def test_the_prompt_numbers_the_notes_and_asks_for_citations():
    prompt = build_prompt(" what about pricing? ", HITS[:2], date(2026, 12, 18))
    assert "[1]" in prompt.system and "Today is 2026-12-18" in prompt.system
    assert prompt.user.startswith("Notes:\n\n[1] Note 1, 2026-12-12, Transcript\n**Jeremy**")
    assert prompt.user.endswith("Question: what about pricing?")


def test_the_sources_are_the_cited_notes_or_the_close_best_ones():
    assert [h.number for h in cited("Pro is £8 [1]. Free tier later [2].", HITS)] == [1, 2]
    assert [h.number for h in cited("Pro is £8.", HITS)] == [1, 2]
    assert [h.number for h in cited("Pro is £8 [1, 3].", HITS)] == [1, 3]
    assert cited("Nothing.", []) == []


def test_the_quote_is_the_line_that_matches_without_markdown():
    assert quote(HITS[0], "pricing of pro", "Pro is eight pounds [1].") == "Pro goes to eight pounds."
