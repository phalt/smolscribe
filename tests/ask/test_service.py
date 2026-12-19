import subprocess
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from smolscribe import config, platform
from smolscribe.ask import service
from smolscribe.ask.chunks import Chunk
from smolscribe.ask.index import Hit
from smolscribe.ask.service import Ask, AskError
from smolscribe.summary.base import SummaryError
from smolscribe.summary.ollama import embed
from tests.summary.fakes import FakeOllama, closed_port_url, fake_ollama, reply


def settings(tmp_path: Path, url: str, model: str = "gemma4:e4b") -> config.Config:
    s = config.load()
    general = replace(s.general, vault=str(tmp_path / "My Vault"), sessions_dir=str(tmp_path / "sessions"))
    return replace(s, general=general, llm=replace(s.llm, base_url=url, model=model))


TAGS = {"models": [{"name": "embeddinggemma:latest"}, {"name": "gemma4:e4b"}]}


def test_check_names_the_missing_model_and_the_pull_command(tmp_path: Path):
    with fake_ollama(FakeOllama(tags={"models": [{"name": "gemma4:e4b"}]})) as fake:
        with pytest.raises(AskError, match="No embedding model") as error:
            Ask(settings(tmp_path, fake.url)).check()
    assert error.value.hint == "ollama pull embeddinggemma"
    with fake_ollama(FakeOllama(tags=TAGS)) as fake:
        Ask(settings(tmp_path, fake.url)).check()


def test_check_without_a_model_or_ollama(tmp_path: Path):
    with pytest.raises(AskError, match="No Ollama model"):
        Ask(settings(tmp_path, closed_port_url(), model="")).check()
    with pytest.raises(AskError, match="Ollama is not running") as error:
        Ask(settings(tmp_path, closed_port_url())).check()
    assert error.value.hint == "ollama serve"


def test_embed_sends_the_texts_and_gives_the_vectors():
    with fake_ollama(FakeOllama([{"embeddings": [[1.0, 0.0], [0.0, 1.0]]}])) as fake:
        assert embed(fake.url, "embeddinggemma", ["a", "b"]) == [[1.0, 0.0], [0.0, 1.0]]
    assert fake.requests == [{"path": "/api/embed", "model": "embeddinggemma", "input": ["a", "b"]}]
    with fake_ollama(FakeOllama([{"error": "model not found"}], status=404)) as fake:
        with pytest.raises(SummaryError, match="ollama pull embeddinggemma"):
            embed(fake.url, "embeddinggemma", ["a"])


def test_the_answer_streams_and_keeps_the_cited_sources(tmp_path: Path):
    hits = [Hit(1, Chunk("M/a.md", "A", "2026-12-12", "Summary", "Summary", "", "Pro is eight pounds."), 0.6)]
    seen: list[str] = []
    with fake_ollama(FakeOllama(reply("Pro is £8 ", "[1]."))) as fake:
        answer = Ask(settings(tmp_path, fake.url)).answer("pricing?", hits, seen.append, date(2026, 12, 18))
    assert (answer.text, seen) == ("Pro is £8 [1].", ["Pro is £8 ", "[1]."])
    assert [s.quote for s in answer.sources] == ["Pro is eight pounds."]


def test_search_leaves_out_chunks_that_are_not_about_the_question(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ask = Ask(settings(tmp_path, "http://unused"))
    near = Hit(1, Chunk("a.md", "A", "", "", "", "", "x"), 0.4)
    far = Hit(2, Chunk("b.md", "B", "", "", "", "", "y"), service.MIN_SCORE / 2)
    monkeypatch.setattr(ask.index, "search", lambda vector, limit: [near, far])
    monkeypatch.setattr(ask, "_embed", lambda texts: [[1.0]])
    assert ask.search("q") == [near]


def test_open_gives_obsidian_the_vault_the_note_and_the_block(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    commands: list[list[str]] = []
    monkeypatch.setattr(subprocess, "Popen", lambda command, **_: commands.append(command))
    monkeypatch.setattr(platform, "machine", lambda: platform.MAC.machine)
    hit = Hit(1, Chunk("Meetings/Pricing sync.md", "P", "", "", "^t-00-14", "", ""), 0.5)
    Ask(settings(tmp_path, "http://unused")).open_in_obsidian(hit)
    assert commands == [["open", "obsidian://open?vault=My%20Vault&file=Meetings%2FPricing%20sync%23%5Et-00-14"]]
