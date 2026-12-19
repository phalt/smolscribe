import os
from pathlib import Path

import pytest

from smolscribe.ask.index import NotesIndex, ask_folders, prompts
from tests.ask.fakes import embed, note


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    pricing = vault / "Meetings/2026-12-12/pricing-sync/Pricing sync.md"
    pricing.parent.mkdir(parents=True)
    pricing.write_text(
        note(
            "Pricing sync",
            "2026-12-12",
            "Pro moves to eight pounds.",
            ("Jeremy", "00:14", "Pricing for Pro is eight pounds monthly."),
        )
    )
    hiring = vault / "Voice notes/Hiring.md"
    hiring.parent.mkdir(parents=True)
    hiring.write_text(
        note("Hiring", "2026-12-15", "Samantha starts January.", ("Paul", "00:01", "Samantha accepted the offer."))
    )
    (vault / "Personal").mkdir()
    (vault / "Personal/Diary.md").write_text("Pricing of my bicycle.\n")
    return vault


def test_the_index_reads_only_the_folders_and_finds_the_nearest_chunk(vault: Path, tmp_path: Path):
    index = NotesIndex(tmp_path / "index.jsonl", "fake")
    index.refresh(vault, ["Meetings", "Voice notes"], embed, lambda done, total: None)
    assert sorted(index.notes) == ["Meetings/2026-12-12/pricing-sync/Pricing sync.md", "Voice notes/Hiring.md"]
    [best, *_] = index.search(embed(["when does samantha start"])[0], 6)
    assert (best.number, best.chunk.title) == (1, "Hiring")


def test_a_second_refresh_embeds_only_changed_notes_and_drops_deleted_ones(vault: Path, tmp_path: Path):
    path = tmp_path / "index.jsonl"
    NotesIndex(path, "fake").refresh(vault, ["Meetings", "Voice notes"], embed, lambda d, t: None)
    calls: list[list[str]] = []

    def counting(texts: list[str]) -> list[list[float]]:
        calls.append(texts)
        return embed(texts)

    hiring = vault / "Voice notes/Hiring.md"
    hiring.write_text(hiring.read_text() + "\n**Paul** `00:02`: Laptop ordered.\n")
    os.utime(hiring, (1, 1))
    (vault / "Meetings/2026-12-12/pricing-sync/Pricing sync.md").unlink()
    index = NotesIndex(path, "fake")
    index.refresh(vault, ["Meetings", "Voice notes"], counting, lambda d, t: None)
    assert sorted(index.notes) == ["Voice notes/Hiring.md"]
    assert len(calls) == 1 and "Laptop ordered" in calls[0][-1]
    assert sorted(NotesIndex(path, "fake").notes) == ["Voice notes/Hiring.md"]


def test_an_index_from_another_model_starts_again(vault: Path, tmp_path: Path):
    path = tmp_path / "index.jsonl"
    NotesIndex(path, "fake").refresh(vault, ["Voice notes"], embed, lambda d, t: None)
    assert len(NotesIndex(path, "fake").notes) == 1
    assert NotesIndex(path, "other").notes == {}


def test_a_stop_keeps_the_notes_done_so_far(vault: Path, tmp_path: Path):
    path = tmp_path / "index.jsonl"

    def stop_after_one(done: int, total: int) -> None:
        if done == 1:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        NotesIndex(path, "fake").refresh(vault, ["Meetings", "Voice notes"], embed, stop_after_one)
    assert len(NotesIndex(path, "fake").notes) == 1


def test_folders_stop_at_the_first_placeholder_and_skip_nested_ones():
    assert ask_folders(["Meetings/{{ date }}/{{ slug }}", "Meetings/Inbox", "Voice notes", "Voice notes"]) == [
        "Meetings",
        "Voice notes",
    ]
    assert ask_folders(["{{ year }}/Meetings", "Voice notes"]) == [""]


def test_embeddinggemma_gets_its_document_and_query_prompts():
    assert prompts("embeddinggemma:latest")[1].format(text="q") == "task: search result | query: q"
    assert prompts("mxbai-embed-large") == ("{title}. {text}", "{text}")
