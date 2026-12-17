import queue
from pathlib import Path

import pytest
from typer.testing import CliRunner

from smolscribe import cli, platform
from smolscribe.capture.base import AudioSource
from smolscribe.capture.recorder import NamedSource, Recorder
from smolscribe.config.file import defaults_text
from smolscribe.model import Bookmark, Note, Pause, SpeakerMark
from smolscribe.store.session import Session, list_sessions
from tests.capture.fakes import FakeSource


class Typed(queue.Queue[str]):
    def __init__(self, *lines: str) -> None:
        super().__init__()
        for line in lines:
            self.put(line)

    def get(self, block: bool = True, timeout: float | None = None) -> str:
        if self.empty():
            raise KeyboardInterrupt
        return super().get(block, timeout)


def test_typed_lines_become_notes_and_slash_p_toggles_the_pause(session: Session):
    recorder = Recorder(
        session, {"mic": NamedSource("fake", FakeSource()), "system": NamedSource("fake", FakeSource())}
    )
    recorder.start()
    said: list[str] = []
    with pytest.raises(KeyboardInterrupt):
        cli.run(recorder, Typed("first note\n", "  \n", "/p\n", "/p\n", "  second note  \n"), said.append)
    recorder.stop()

    events = session.read_events()
    assert [type(e) for e in events] == [Note, Pause, Pause, Note]
    assert events[0] == Note(t=events[0].t, text="first note")
    assert events[3] == Note(t=events[3].t, text="second note")
    assert said[0].startswith("Paused.") and said[1] == "Resumed."


def test_slash_b_adds_a_bookmark_and_slash_s_a_speaker_mark_on_the_call_audio(session: Session):
    recorder = Recorder(
        session, {"mic": NamedSource("fake", FakeSource()), "system": NamedSource("fake", FakeSource())}
    )
    recorder.start()
    said: list[str] = []
    typed = Typed("/b  Decision on pricing \n", "/s Sam\n", "/b\n", "/x hello\n", "/s   \n")
    with pytest.raises(KeyboardInterrupt):
        cli.run(recorder, typed, said.append)
    recorder.stop()

    bookmark, mark = session.read_events()
    assert bookmark == Bookmark(t=bookmark.t, label="Decision on pricing")
    assert mark == SpeakerMark(t=mark.t, speaker="Sam", channel="system")
    assert said[:2] == ["Bookmark: Decision on pricing", "Speaker on the call audio: Sam"]
    assert said[2].startswith("/b needs text after it")
    assert said[3].startswith("Unknown command /x.")
    assert said[4].startswith("/s needs text after it")


@pytest.fixture
def fake_mac(monkeypatch: pytest.MonkeyPatch) -> None:
    sources: dict[str, AudioSource] = {
        "sounddevice": FakeSource(24000, device="Fake mic"),
        "coreaudio-tap": FakeSource(),
    }
    monkeypatch.setattr(cli, "default_sources", lambda: {"mic": "sounddevice", "system": "coreaudio-tap"})
    monkeypatch.setattr(cli, "open_source", lambda name, device="default": sources[name])
    monkeypatch.setattr(cli, "speakers_on", lambda: False)


def test_record_asks_for_consent_records_and_saves(tmp_path: Path, fake_mac: None, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(cli, "_stdin_lines", lambda: Typed("a note\n"))
    result = CliRunner().invoke(cli.app, ["record", "--sessions", str(tmp_path)], input="y\ny\n")

    assert result.exit_code == 0, result.output
    [session] = list_sessions(tmp_path)
    assert "consent to being recorded?" in result.output
    assert f"Recording to {session.path}" in result.output
    assert f"Saved {session.path}" in result.output
    assert "holds no sound" not in result.output
    assert [e.text for e in session.read_events() if isinstance(e, Note)] == ["a note"]
    meta = session.read_meta()
    assert meta.consent is not None
    assert not meta.unfinished and meta.consent.participants_consent and meta.consent.self_confirmed


def test_mic_only_records_a_voice_note_with_no_questions(
    tmp_path: Path, fake_mac: None, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(cli, "_stdin_lines", lambda: Typed("an idea\n"))
    result = CliRunner().invoke(cli.app, ["record", "--mic-only", "--sessions", str(tmp_path)])

    assert result.exit_code == 0, result.output
    assert "consent" not in result.output
    assert "holds no sound" not in result.output
    [session] = list_sessions(tmp_path)
    assert session.mic_wav.exists() and not session.system_wav.exists()
    meta = session.read_meta()
    assert meta.consent is None and not meta.unfinished
    assert meta.capture is not None
    assert (meta.capture.system_source, meta.capture.system_missing) == (None, False)


@pytest.mark.parametrize("answers", ["n\n", "y\nn\n"])
def test_without_consent_nothing_is_recorded(tmp_path: Path, fake_mac: None, answers: str):
    result = CliRunner().invoke(cli.app, ["record", "--sessions", str(tmp_path)], input=answers)
    assert result.exit_code == 1
    assert list_sessions(tmp_path) == []


def test_record_refuses_an_unsupported_machine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "linux-aarch64")
    result = CliRunner().invoke(cli.app, ["record", "--sessions", str(tmp_path)])
    assert result.exit_code == 1
    assert "smolscribe runs only on darwin-arm64 and linux-x86_64, not linux-aarch64" in result.output


def test_record_saves_in_the_config_sessions_folder(home: Path, fake_mac: None, monkeypatch: pytest.MonkeyPatch):
    config_dir = home / ".config" / "smolscribe"
    config_dir.mkdir(parents=True)
    text = defaults_text().replace("~/.local/share/smolscribe/sessions", "~/Recordings")
    (config_dir / "config.toml").write_text(text, encoding="utf-8")
    monkeypatch.setattr(cli, "_stdin_lines", lambda: Typed(""))
    result = CliRunner().invoke(cli.app, ["record", "--mic-only"])
    assert result.exit_code == 0, result.output
    assert len(list_sessions(home / "Recordings")) == 1
