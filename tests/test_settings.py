import shutil
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest

from smolscribe import config
from smolscribe.config.file import defaults_text
from smolscribe.settings import Settings, vault_folders
from smolscribe.summary.base import SummaryError
from smolscribe.wrapup import Backend

FIXTURE = Path(__file__).parent / "fixtures" / "2026-12-13_140005"
NOW = datetime(2026, 12, 14, 10, 0, 0)


@pytest.fixture
def config_dir(tmp_path: Path) -> Path:
    path = tmp_path / "config"
    path.mkdir()
    text = defaults_text().replace('user_name = "Me"', 'user_name = "Paul"  # my name')
    (path / "config.toml").write_text(text, encoding="utf-8")
    return path


def test_save_keeps_comments_makes_a_backup_and_tells_the_backend(config_dir: Path):
    seen: list[config.Config] = []
    editor = Settings(on_change=seen.append, config_dir=config_dir)
    settings = editor.load()
    changed = replace(settings, live=replace(settings.live, chunk_s=1.5))
    editor.save(changed)

    text = (config_dir / "config.toml").read_text(encoding="utf-8")
    assert "chunk_s = 1.5" in text
    assert 'user_name = "Paul"  # my name' in text
    assert "# seconds between passes" in text
    assert len(config.backups(config_dir)) == 1
    assert seen == [settings, changed]
    assert config.load(config_dir) == changed


def test_save_checks_the_config_first(config_dir: Path):
    editor = Settings(config_dir=config_dir)
    settings = editor.load()
    before = (config_dir / "config.toml").read_bytes()
    bad = replace(settings, live=replace(settings.live, chunk_s=5.0))
    with pytest.raises(config.FormatError, match="window_s"):
        editor.save(bad)
    assert (config_dir / "config.toml").read_bytes() == before
    assert config.backups(config_dir) == []


def test_a_saved_config_is_used_by_the_next_session_with_no_restart(home: Path):
    backend = Backend()
    changed = replace(backend.settings, live=replace(backend.settings.live, chunk_s=1.0, window_s=9.0))
    backend.editor.save(changed)
    assert backend.settings == changed
    assert backend.models.settings == changed
    assert backend.wrap_up(FIXTURE).settings == changed


def test_ollama_down_is_a_runtime_error(config_dir: Path):
    def down(url: str) -> list[str]:
        raise SummaryError(f"Ollama is not running at {url}")

    editor = Settings(config_dir=config_dir, models=down)
    with pytest.raises(RuntimeError, match="not running at http://localhost:11434"):
        editor.ollama_models(editor.load())


def test_the_dictionary_test_marks_replacements(config_dir: Path):
    editor = Settings(config_dir=config_dir)
    assert editor.test_sentence({"crack end": "Kraken"}, "ship crack end") == [("ship ", False), ("Kraken", True)]
    assert editor.one_word_sources({"crack end": "Kraken", "pria": "Priya"}) == ["pria"]


def test_templates_list_the_user_and_shipped_templates(config_dir: Path):
    (config_dir / "templates").mkdir()
    (config_dir / "templates" / "one-on-one.md.j2").write_text("x", encoding="utf-8")
    (config_dir / "templates" / "weekly.md").write_text("x", encoding="utf-8")
    (config_dir / "templates" / "notes.txt").write_text("x", encoding="utf-8")
    editor = Settings(config_dir=config_dir)
    assert editor.templates(editor.load()) == ["default.md.j2", "one-on-one.md.j2", "weekly.md"]


def test_the_prompt_starts_as_the_shipped_prompt_and_saves_with_a_backup(config_dir: Path):
    editor = Settings(config_dir=config_dir)
    settings = editor.load()
    assert editor.prompt(settings).startswith("You write the summary part")
    assert editor.save_prompt(settings, "First.", now=NOW) is None
    backup = editor.save_prompt(settings, "Second.", now=NOW)
    path = config_dir / "prompts" / "summary.md"
    assert path.read_text(encoding="utf-8") == "Second."
    assert backup is not None and backup.read_text(encoding="utf-8") == "First."
    assert editor.prompt(settings) == "Second."


def test_the_preview_uses_the_newest_session_with_a_transcript(config_dir: Path, tmp_path: Path):
    editor = Settings(config_dir=config_dir)
    settings = editor.load()
    sessions = tmp_path / "sessions"
    settings = replace(settings, general=replace(settings.general, sessions_dir=str(sessions)))
    assert editor.preview(settings, "Summarise.") is None

    shutil.copytree(FIXTURE, sessions / FIXTURE.name)
    (sessions / "2026-12-14_090000").mkdir()
    found = editor.preview(settings, "Summarise.")
    assert found is not None
    title, user = found
    assert title == "Sprint planning: Kraken"
    assert "[00:14] Them: So for Kraken we need to ship." in user


def test_vault_folders_skip_hidden_folders(tmp_path: Path):
    for folder in ("Meetings/Inbox", ".obsidian/plugins", "People"):
        (tmp_path / folder).mkdir(parents=True)
    assert vault_folders(tmp_path) == ["Meetings", "Meetings/Inbox", "People"]
