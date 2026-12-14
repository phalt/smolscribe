import subprocess
import sys
from pathlib import Path

import pytest

import smolscribe
from smolscribe.config.file import defaults_text

FIXTURE = Path(__file__).parent / "fixtures" / "2026-12-13_140005"
GOLDEN = Path(__file__).parent / "render" / "golden" / "default.md"


def paul_config(config_dir: Path) -> Path:
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / "config.toml").write_text(defaults_text().replace('"Me"', '"Paul"', 1), encoding="utf-8")
    return config_dir


def test_render_uses_the_profile_template_and_the_config_user_name(tmp_path: Path):
    note = smolscribe.render(smolscribe.Session.open(FIXTURE), "meeting", config_dir=paul_config(tmp_path))
    assert note == GOLDEN.read_text(encoding="utf-8")


def test_render_finds_a_user_template_first(tmp_path: Path):
    templates = paul_config(tmp_path) / "templates"
    templates.mkdir()
    (templates / "default.md.j2").write_text("{{ title }}: {{ participants | join(', ') }}\n", encoding="utf-8")
    note = smolscribe.render(smolscribe.Session.open(FIXTURE), "voice_note", config_dir=tmp_path)
    assert note == "Sprint planning: Kraken: Them, Paul, Sam, Alex\n"


def test_render_with_an_unknown_profile_fails(tmp_path: Path):
    with pytest.raises(KeyError, match="no profile 'standup'"):
        smolscribe.render(smolscribe.Session.open(FIXTURE), "standup", config_dir=tmp_path)


def test_session_create_open_and_list(tmp_path: Path, started):
    created = smolscribe.Session.create(tmp_path, started, None)
    assert isinstance(created, smolscribe.Session)
    assert smolscribe.Session.open(created.path) == created
    assert smolscribe.Session.list(tmp_path) == [created]


def test_session_list_defaults_to_the_config_sessions_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, started):
    monkeypatch.setenv("HOME", str(tmp_path))
    created = smolscribe.Session.create(tmp_path / ".local/share/smolscribe/sessions", started, None)
    assert smolscribe.Session.list() == [created]


def test_import_and_render_without_textual(tmp_path: Path):
    script = (
        "import sys, pathlib, smolscribe\n"
        f"note = smolscribe.render(smolscribe.Session.open(pathlib.Path({str(FIXTURE)!r})), 'meeting')\n"
        "assert note.startswith('---')\n"
        "assert 'textual' not in sys.modules\n"
    )
    subprocess.run([sys.executable, "-c", script], check=True, env={"HOME": str(tmp_path)})


def test_render_without_a_profile_uses_the_meeting_profile_for_a_session_with_consent(tmp_path: Path):
    templates = paul_config(tmp_path) / "templates"
    templates.mkdir()
    (templates / "voice.md.j2").write_text("voice\n", encoding="utf-8")
    text = (tmp_path / "config.toml").read_text(encoding="utf-8")
    text = text.replace(
        'template = "default.md.j2"\nfolder = "Voice notes"', 'template = "voice.md.j2"\nfolder = "Voice notes"'
    )
    (tmp_path / "config.toml").write_text(text, encoding="utf-8")
    session = smolscribe.Session.open(FIXTURE)
    assert smolscribe.render(session, config_dir=tmp_path) == GOLDEN.read_text(encoding="utf-8")
    assert smolscribe.render(session, "voice_note", config_dir=tmp_path) == "voice\n"


def test_render_without_a_profile_uses_the_voice_note_profile_without_consent(tmp_path: Path, started):
    from smolscribe.api import default_profile
    from smolscribe.config import load

    session = smolscribe.Session.create(tmp_path / "sessions", started, None)
    assert default_profile(session, load(tmp_path)) == "voice_note"
