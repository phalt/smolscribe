from dataclasses import replace
from pathlib import Path

import pytest

from smolscribe.config.file import defaults_text
from smolscribe.config.schema import parse_config
from smolscribe.store.session import Session
from smolscribe.summary.base import Prompt, PromptTooLongError, SummaryError, check_fits
from smolscribe.summary.prompt import SHIPPED_PROMPT, build_prompt, instructions

FIXTURE = Path(__file__).parent.parent / "fixtures" / "2026-12-13_140005"
LLM = parse_config(defaults_text(), "defaults").llm


def test_the_prompt_has_the_session_type_the_terms_and_the_merged_transcript():
    prompt = build_prompt(
        Session.open(FIXTURE),
        instructions=" Summarise. \n",
        user_name="Paul",
        profile_label="Meeting",
        terms=["Nimbus", "Sam", "Nimbus", " "],
    )
    assert prompt.system == "Summarise."
    header, _, transcript = prompt.user.partition("Transcript:\n")
    assert header.startswith(
        "Session type: Meeting\nTitle: Sprint planning: Nimbus\nSpell these names and terms like this: Nimbus, Sam\n"
    )
    assert transcript.splitlines() == [
        "[00:02] Note: Sam joins late",
        "[00:14] Them: So for Nimbus we need to ship.",
        "[00:15] Note: Check quarterly targets",
        "[00:15] Bookmark: Nimbus deadline",
        "[00:21] Paul: Agreed.",
        "[00:23] Sam: Before Friday.",
        "[05:10] Paused, off the record, until 05:30",
        "[05:31] Alex: I am back.",
        "[01:00:00] Paul: Let us price it at ten.",
        "[01:00:05] Bookmark: Decision on pricing",
    ]


def test_no_terms_means_no_terms_line():
    prompt = build_prompt(Session.open(FIXTURE), instructions="x", user_name="Paul", profile_label="Meeting")
    assert "Spell" not in prompt.user


def test_a_prompt_over_80_percent_of_num_ctx_stops_with_the_size_to_set():
    prompt = Prompt(system="", user="x" * 4 * 820)
    check_fits(prompt, 1025)
    with pytest.raises(PromptTooLongError, match=r"about 820 tokens, and llm.num_ctx 1024 allows 819. .* to 1025 or"):
        check_fits(prompt, 1024)


def test_the_shipped_prompt_is_used_when_the_user_has_none(tmp_path: Path):
    assert instructions(LLM, tmp_path) == SHIPPED_PROMPT.read_text(encoding="utf-8")
    assert "**Action items**" in instructions(LLM, tmp_path)


def test_the_user_prompt_file_wins(tmp_path: Path):
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "summary.md").write_text("Mine.", encoding="utf-8")
    assert instructions(LLM, tmp_path) == "Mine."


def test_a_custom_prompt_file_that_does_not_exist_is_an_error(tmp_path: Path):
    with pytest.raises(SummaryError, match="mine.md does not exist"):
        instructions(replace(LLM, prompt_file="mine.md"), tmp_path)
