from dataclasses import replace
from pathlib import Path

import pytest
from typer.testing import CliRunner

from smolscribe import config, templates
from smolscribe.cli import app
from smolscribe.config.file import defaults_text


@pytest.fixture
def config_dir(home: Path) -> Path:
    return home / ".config" / "smolscribe"


def test_seed_copies_the_templates_as_md_and_points_the_config_at_them(home: Path, config_dir: Path):
    folder = home / "Vault" / "Templates"
    result = templates.seed(folder)
    assert result.copied == ["default.md"]
    assert result.profiles == ["meeting", "voice_note"]
    assert (folder / "default.md").read_bytes() == config.SHIPPED_TEMPLATES.joinpath("default.md.j2").read_bytes()
    settings = config.load()
    assert settings.general.templates_dir == "~/Vault/Templates"
    assert config.templates_dir(settings.general) == folder
    assert {p.template for p in settings.profiles.values()} == {"default.md"}
    assert "# note templates" in (config_dir / "config.toml").read_text(encoding="utf-8")


def test_seed_never_changes_a_template_that_exists(home: Path):
    folder = home / "Templates"
    folder.mkdir()
    (folder / "default.md").write_text("mine\n", encoding="utf-8")
    result = templates.seed(folder)
    assert (result.copied, result.skipped) == ([], ["default.md"])
    assert (folder / "default.md").read_text(encoding="utf-8") == "mine\n"


def test_seed_keeps_a_profile_that_uses_its_own_template(home: Path, config_dir: Path):
    config_dir.mkdir(parents=True)
    (config_dir / "templates").mkdir()
    (config_dir / "templates" / "standup.md.j2").write_text("{{ title }}\n", encoding="utf-8")
    text = defaults_text().replace('template = "default.md.j2"', 'template = "standup.md.j2"', 1)
    (config_dir / "config.toml").write_text(text, encoding="utf-8")
    result = templates.seed(home / "Templates")
    assert result.copied == ["default.md", "standup.md.j2"]
    assert result.profiles == ["voice_note"]
    assert config.load().profile("meeting").template == "standup.md.j2"


def test_an_absolute_templates_dir_is_used_as_it_is(tmp_path: Path):
    general = config.load().general
    assert config.templates_dir(general, tmp_path) == tmp_path / "templates"
    absolute = replace(general, templates_dir="/srv/templates")
    assert config.templates_dir(absolute, tmp_path) == Path("/srv/templates")


def test_a_config_without_templates_dir_uses_the_config_folder(tmp_path: Path):
    text = defaults_text().replace('templates_dir = "templates"', "")
    (tmp_path / "config.toml").write_text(text, encoding="utf-8")
    assert config.load(tmp_path).general.templates_dir == "templates"


def test_an_empty_templates_dir_is_an_error(tmp_path: Path):
    text = defaults_text().replace('templates_dir = "templates"', 'templates_dir = ""')
    (tmp_path / "config.toml").write_text(text, encoding="utf-8")
    with pytest.raises(config.FormatError, match="'templates_dir' must not be empty"):
        config.load(tmp_path)


def test_preview_writes_a_new_note_and_never_replaces_one(tmp_path: Path):
    first = templates.preview("default.md.j2", tmp_path)
    second = templates.preview("default.md.j2", tmp_path)
    assert (first.name, second.name) == ("default preview.md", "default preview 2.md")
    note = first.read_text(encoding="utf-8")
    assert 'title: "Sprint planning"' in note
    assert 'participants: ["Me", "Alex", "Sam"]' in note
    assert "## Summary" in note
    assert "> ^t-00-55" in note
    assert "*Paused from 02:00 to 06:50.*" in note


def test_preview_with_append_holds_two_sessions_under_one_frontmatter(tmp_path: Path):
    note = templates.preview("default.md.j2", tmp_path, append=True).read_text(encoding="utf-8")
    assert note.count("source: smolscribe") == 1
    assert "## 2026-12-14 10:00 Sprint planning" in note
    assert "## 2026-12-21 10:00 Sprint planning" in note


def test_preview_uses_a_template_from_the_templates_folder(home: Path, tmp_path: Path):
    templates.seed(home / "Templates")
    (home / "Templates" / "weekly.md").write_text("# {{ title }} with {{ participants | join(', ') }}\n")
    path = templates.preview("weekly.md", tmp_path)
    assert path.name == "weekly preview.md"
    assert path.read_text(encoding="utf-8") == "# Sprint planning with Me, Alex, Sam\n"


def test_preview_of_an_unknown_template_is_an_error(tmp_path: Path):
    with pytest.raises(ValueError, match="no template 'nope.md'"):
        templates.preview("nope.md", tmp_path)


def test_the_cli_seeds_and_previews(home: Path):
    runner = CliRunner()
    seeded = runner.invoke(app, ["templates", "seed", str(home / "Vault" / "Templates")])
    assert seeded.exit_code == 0, seeded.output
    assert "Copied   default.md" in seeded.output
    assert "Templates folder: ~/Vault/Templates" in seeded.output
    previewed = runner.invoke(app, ["templates", "preview", "--out", str(home / "Vault")])
    assert previewed.exit_code == 0, previewed.output
    assert previewed.output == "Wrote ~/Vault/default preview.md\n"
    missing = runner.invoke(app, ["templates", "preview", "nope.md"])
    assert missing.exit_code == 1
    assert "no template 'nope.md'" in missing.output


def test_seed_moves_a_user_template_that_replaces_a_shipped_one(home: Path, config_dir: Path):
    (config_dir / "templates").mkdir(parents=True)
    (config_dir / "templates" / "default.md.j2").write_text("mine\n", encoding="utf-8")
    result = templates.seed(home / "Templates")
    assert result.copied == ["default.md.j2"]
    assert result.profiles == []
    assert config.load().profile("meeting").template == "default.md.j2"
