from datetime import datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from smolscribe import cli
from smolscribe.asr.base import ModelMissingError
from smolscribe.config.file import defaults_text
from smolscribe.model import Capture, Consent, Note
from smolscribe.store.session import Session
from tests.asr.fakes import FakeTranscriber
from tests.process.test_pipeline import make_session, write_wav


@pytest.fixture
def session(tmp_path: Path, started: datetime, consent: Consent) -> Session:
    session = make_session(tmp_path, started, consent, Capture(mic_offset_s=0.0, system_offset_s=0.0))
    write_wav(session.mic_wav, 24000, 4.0, [(1.0, 2.0)])
    write_wav(session.system_wav, 48000, 4.0, [(2.5, 3.5)])
    with session.event_log() as log:
        log.append(Note(t=2.2, text="Check targets"))
    return session


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeTranscriber:
    transcriber = FakeTranscriber({2: "the crack end release"})
    monkeypatch.setattr(cli, "require_supported", lambda: None)
    monkeypatch.setattr(cli, "open_transcriber", lambda backend, model: transcriber)
    return transcriber


def test_process_writes_the_transcript_and_the_note(session: Session, fake: FakeTranscriber):
    result = CliRunner().invoke(
        cli.app, ["process", str(session.path), "--user-name", "Paul", "--replace", "crack end = Kraken"]
    )
    assert result.exit_code == 0, result.output
    assert "Wrote 2 utterances" in result.output
    assert [u.text for u in session.read_transcript()] == ["words at 1", "the Kraken release"]
    note = session.note_path.read_text(encoding="utf-8")
    assert "**Paul** `00:01`: words at 1" in note
    assert "**Them** `00:02`: the Kraken release" in note
    assert "Check targets" in note


def test_process_finds_a_session_by_id(session: Session, fake: FakeTranscriber):
    result = CliRunner().invoke(cli.app, ["process", session.id, "--sessions", str(session.path.parent)])
    assert result.exit_code == 0, result.output
    assert session.note_path.is_file()


def test_a_bad_replacement_stops_before_any_work(session: Session, fake: FakeTranscriber):
    result = CliRunner().invoke(cli.app, ["process", str(session.path), "--replace", "Kraken"])
    assert result.exit_code == 1
    assert "--replace needs SOURCE=TARGET" in result.output
    assert fake.calls == 0


def test_a_missing_model_stops_with_the_download_command(session: Session, monkeypatch: pytest.MonkeyPatch):
    def missing(backend: str, model: str) -> FakeTranscriber:
        raise ModelMissingError("The ASR model m is not on this Mac. Download it once with: hf download m")

    monkeypatch.setattr(cli, "require_supported", lambda: None)
    monkeypatch.setattr(cli, "open_transcriber", missing)
    result = CliRunner().invoke(cli.app, ["process", str(session.path)])
    assert result.exit_code == 1
    assert "hf download m" in result.output
    assert not session.transcript_path.exists()


def test_a_folder_that_is_not_a_session_fails(tmp_path: Path, fake: FakeTranscriber):
    result = CliRunner().invoke(cli.app, ["process", str(tmp_path)])
    assert result.exit_code == 1
    assert "not a session folder" in result.output


def test_process_reads_the_name_the_dictionary_and_the_model_from_config(
    session: Session, monkeypatch: pytest.MonkeyPatch, home: Path
):
    config_dir = home / ".config" / "smolscribe"
    config_dir.mkdir(parents=True)
    text = defaults_text().replace('"Me"', '"Paul"', 1).replace("replace = {}", 'replace = { "crack end" = "Kraken" }')
    (config_dir / "config.toml").write_text(text.replace("parakeet-tdt-0.6b-v3", "my-model"), encoding="utf-8")
    opened: list[tuple[str, str]] = []

    def open_fake(backend: str, model: str) -> FakeTranscriber:
        opened.append((backend, model))
        return FakeTranscriber({2: "the crack end release"})

    monkeypatch.setattr(cli, "require_supported", lambda: None)
    monkeypatch.setattr(cli, "open_transcriber", open_fake)
    result = CliRunner().invoke(cli.app, ["process", str(session.path)])
    assert result.exit_code == 0, result.output
    assert opened == [("parakeet-mlx", "mlx-community/my-model")]
    note = session.note_path.read_text(encoding="utf-8")
    assert "**Paul** `00:01`: words at 1" in note
    assert "the Kraken release" in note


def test_process_finds_a_session_id_in_the_config_sessions_folder(
    tmp_path: Path, started: datetime, consent: Consent, fake: FakeTranscriber, home: Path
):
    root = home / ".local" / "share" / "smolscribe" / "sessions"
    session = make_session(root, started, consent, Capture(mic_offset_s=0.0))
    write_wav(session.mic_wav, 24000, 2.0, [(0.5, 1.5)])
    result = CliRunner().invoke(cli.app, ["process", session.id])
    assert result.exit_code == 0, result.output


def test_a_bad_config_stops_process_with_the_reason(session: Session, fake: FakeTranscriber, home: Path):
    config_dir = home / ".config" / "smolscribe"
    config_dir.mkdir(parents=True)
    (config_dir / "config.toml").write_text("config_version = 1\n", encoding="utf-8")
    result = CliRunner().invoke(cli.app, ["process", str(session.path)])
    assert result.exit_code == 1
    assert "'general' is missing" in result.output
