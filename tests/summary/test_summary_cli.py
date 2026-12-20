import shutil
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from smolscribe import cli
from smolscribe.config.file import defaults_text
from smolscribe.model import Capture, Consent
from smolscribe.store.session import Session
from tests.asr.fakes import FakeTranscriber
from tests.process.test_pipeline import make_session, write_wav
from tests.summary.fakes import FakeOllama, closed_port_url, fake_ollama, reply

FIXTURE = Path(__file__).parent.parent / "fixtures" / "2026-12-13_140005"


def write_config(home: Path, base_url: str, *, enabled: bool = True, model: str = "qwen2.5:14b") -> None:
    config_dir = home / ".config" / "smolscribe"
    config_dir.mkdir(parents=True, exist_ok=True)
    text = (
        defaults_text()
        .replace('"Me"', '"Paul"', 1)
        .replace("enabled = false", f"enabled = {str(enabled).lower()}")
        .replace('model = ""', f'model = "{model}"')
        .replace('"http://localhost:11434"', f'"{base_url}"')
    )
    (config_dir / "config.toml").write_text(text, encoding="utf-8")


@pytest.fixture
def session(tmp_path: Path, started: datetime, consent: Consent) -> Session:
    session = make_session(tmp_path, started, consent, Capture(mic_offset_s=0.0, system_offset_s=0.0))
    write_wav(session.mic_wav, 24000, 2.0, [(0.5, 1.5)])
    return session


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeTranscriber:
    transcriber = FakeTranscriber()
    monkeypatch.setattr(cli, "require_supported", lambda: None)
    monkeypatch.setattr(cli, "open_transcriber", lambda backend, model: transcriber)
    return transcriber


@pytest.fixture
def processed(tmp_path: Path) -> Session:
    path = tmp_path / FIXTURE.name
    shutil.copytree(FIXTURE, path)
    (path / "summary.md").unlink()
    return Session.open(path)


def test_summarise_writes_the_summary_and_the_note(processed: Session, home: Path):
    with fake_ollama(FakeOllama(reply("**Decisions**\n", "- Ship Nimbus before Friday."))) as fake:
        write_config(home, fake.url)
        result = CliRunner().invoke(cli.app, ["summarise", str(processed.path), "--num-ctx", "8192"])
    assert result.exit_code == 0, result.output
    assert "Summarising with qwen2.5:14b, num_ctx 8192." in result.output
    assert "**Decisions**\n- Ship Nimbus before Friday." in result.output
    assert "The prompt was 120 tokens." in result.output
    assert processed.read_summary() == "**Decisions**\n- Ship Nimbus before Friday.\n"
    assert "## Summary\n\n**Decisions**\n- Ship Nimbus before Friday.\n" in processed.note_path.read_text("utf-8")
    request, labels = fake.requests
    assert request["options"] == {"num_ctx": 8192}
    assert "**Action items**" in request["messages"][0]["content"]
    assert "[00:21] Paul: Agreed." in request["messages"][1]["content"]
    assert labels["format"]["required"] == ["title", "tags"]
    assert "- Ship Nimbus before Friday." in labels["messages"][1]["content"]
    assert "Title: Nimbus ships Friday (not used: the session has a title)" in result.output
    assert "Tags: nimbus, release-plan" in result.output
    assert 'tags: ["nimbus", "release-plan"]' in processed.note_path.read_text("utf-8")


def test_summarise_titles_an_untitled_session(processed: Session, home: Path):
    meta = processed.read_meta()
    processed.write_meta(replace(meta, session=replace(meta.session, title=None, slug=None)))
    with fake_ollama(FakeOllama(reply("- Ship Nimbus."))) as fake:
        write_config(home, fake.url)
        result = CliRunner().invoke(cli.app, ["summarise", str(processed.path)])
    assert result.exit_code == 0, result.output
    assert "Title: Nimbus ships Friday\n" in result.output
    assert processed.read_meta().session.title is None
    assert processed.note_path.read_text("utf-8").startswith('---\ntitle: "Nimbus ships Friday"\n')


def test_summarise_with_title_and_tags_off_makes_one_call(processed: Session, home: Path):
    processed.labels_path.write_text('title = "Nimbus ships Friday"\ntags = []\n', encoding="utf-8")
    with fake_ollama(FakeOllama(reply("- Ship Nimbus."))) as fake:
        write_config(home, fake.url)
        config = home / ".config" / "smolscribe" / "config.toml"
        config.write_text(config.read_text("utf-8").replace("title_and_tags = true", "title_and_tags = false"))
        result = CliRunner().invoke(cli.app, ["summarise", str(processed.path)])
    assert result.exit_code == 0, result.output
    assert len(fake.requests) == 1
    assert processed.read_labels().title == "Nimbus ships Friday"


def test_a_bad_title_and_tags_reply_is_a_warning(processed: Session, home: Path):
    with fake_ollama(FakeOllama(reply("- Ship Nimbus."), json_reply="not json")) as fake:
        write_config(home, fake.url)
        result = CliRunner().invoke(cli.app, ["summarise", str(processed.path)])
    assert result.exit_code == 0, result.output
    assert "Warning: no title or tags. The title and tags reply is not JSON" in result.output
    assert processed.read_summary() == "- Ship Nimbus.\n"


def test_summarise_with_ollama_down_fails_and_keeps_the_old_summary(processed: Session, home: Path):
    processed.write_summary("Old.\n")
    write_config(home, closed_port_url())
    result = CliRunner().invoke(cli.app, ["summarise", str(processed.path)])
    assert result.exit_code == 1
    assert "cannot reach Ollama" in result.output
    assert processed.read_summary() == "Old.\n"
    assert not processed.note_path.exists()


def test_summarise_without_a_model_says_how_to_set_one(processed: Session, home: Path):
    write_config(home, closed_port_url(), enabled=False, model="")
    result = CliRunner().invoke(cli.app, ["summarise", str(processed.path)])
    assert result.exit_code == 1
    assert "Set llm.model" in result.output


def test_summarise_a_transcript_too_long_for_num_ctx_makes_no_call(processed: Session, home: Path):
    with fake_ollama(FakeOllama(reply("never"))) as fake:
        write_config(home, fake.url)
        result = CliRunner().invoke(cli.app, ["summarise", str(processed.path), "--num-ctx", "100"])
    assert result.exit_code == 1
    assert "llm.num_ctx 100 allows 80" in result.output
    assert fake.requests == []
    assert processed.read_summary() is None


def test_summarise_needs_a_transcript(session: Session, home: Path):
    result = CliRunner().invoke(cli.app, ["summarise", str(session.path)])
    assert result.exit_code == 1
    assert "Run smolscribe process first" in result.output


def test_process_makes_a_summary_when_the_config_turns_it_on(session: Session, fake: FakeTranscriber, home: Path):
    with fake_ollama(FakeOllama(reply("Ship it."))) as ollama:
        write_config(home, ollama.url)
        result = CliRunner().invoke(cli.app, ["process", str(session.path)])
    assert result.exit_code == 0, result.output
    assert session.read_summary() == "Ship it.\n"
    assert "## Summary\n\nShip it.\n" in session.note_path.read_text("utf-8")


def test_process_with_ollama_down_still_writes_the_note(session: Session, fake: FakeTranscriber, home: Path):
    write_config(home, closed_port_url())
    result = CliRunner().invoke(cli.app, ["process", str(session.path)])
    assert result.exit_code == 0, result.output
    assert "Warning: no new summary. smolscribe cannot reach Ollama" in result.output
    assert session.read_summary() is None
    assert "## Summary" not in session.note_path.read_text("utf-8")


def test_process_no_summary_makes_no_call(session: Session, fake: FakeTranscriber, home: Path):
    with fake_ollama(FakeOllama(reply("never"))) as ollama:
        write_config(home, ollama.url)
        result = CliRunner().invoke(cli.app, ["process", str(session.path), "--no-summary"])
    assert result.exit_code == 0, result.output
    assert ollama.requests == []


def test_process_skips_the_summary_by_default_when_llm_is_off(session: Session, fake: FakeTranscriber, home: Path):
    with fake_ollama(FakeOllama(reply("never"))) as ollama:
        write_config(home, ollama.url, enabled=False)
        result = CliRunner().invoke(cli.app, ["process", str(session.path)])
    assert result.exit_code == 0, result.output
    assert ollama.requests == []
