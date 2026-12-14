from datetime import datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from smolscribe import cli
from smolscribe.asr.base import ModelMissingError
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
    monkeypatch.setattr(cli, "default_transcriber", lambda: "fake")
    monkeypatch.setattr(cli, "open_transcriber", lambda backend: transcriber)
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
    def missing(backend: str) -> FakeTranscriber:
        raise ModelMissingError("The ASR model m is not on this Mac. Download it once with: hf download m")

    monkeypatch.setattr(cli, "default_transcriber", lambda: "fake")
    monkeypatch.setattr(cli, "open_transcriber", missing)
    result = CliRunner().invoke(cli.app, ["process", str(session.path)])
    assert result.exit_code == 1
    assert "hf download m" in result.output
    assert not session.transcript_path.exists()


def test_a_folder_that_is_not_a_session_fails(tmp_path: Path, fake: FakeTranscriber):
    result = CliRunner().invoke(cli.app, ["process", str(tmp_path)])
    assert result.exit_code == 1
    assert "not a session folder" in result.output
