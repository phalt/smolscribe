from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest

from smolscribe import config, platform
from smolscribe.config.file import defaults_text


def write(config_dir: Path, text: str) -> Path:
    config_dir.mkdir(parents=True, exist_ok=True)
    path = config_dir / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


def edited(old: str, new: str) -> str:
    text = defaults_text()
    assert old in text
    return text.replace(old, new, 1)


def test_a_missing_file_gives_the_shipped_defaults(tmp_path: Path):
    loaded = config.load(tmp_path)
    assert loaded.general.user_name == "Me"
    assert loaded.general.sessions_path == Path("~/.local/share/smolscribe/sessions").expanduser()
    assert loaded.asr.backend == "parakeet-mlx"
    assert loaded.llm.enabled is False
    assert list(loaded.profiles) == ["meeting", "voice_note"]
    assert loaded.profile("voice_note").summary is False


def test_save_then_load_gives_the_same_config(tmp_path: Path):
    changed = replace(
        config.load(tmp_path),
        dictionary=config.DictionaryConfig(terms=("Nimbus",), replace={"nim bus": "Nimbus"}),
    )
    config.save(changed, tmp_path)
    assert config.load(tmp_path) == changed


def test_a_save_without_changes_keeps_the_file_byte_for_byte(tmp_path: Path):
    path = write(tmp_path, "# my own comment\n" + defaults_text())
    before = path.read_text(encoding="utf-8")
    config.save(config.load(tmp_path), tmp_path)
    assert path.read_text(encoding="utf-8") == before


def test_a_save_keeps_comments_and_changes_only_the_new_value(tmp_path: Path):
    path = write(tmp_path, "# my own comment\n" + defaults_text())
    loaded = config.load(tmp_path)
    config.save(replace(loaded, general=replace(loaded.general, user_name="Paul")), tmp_path)
    text = path.read_text(encoding="utf-8")
    assert text.startswith("# my own comment\n")
    assert 'user_name = "Paul" # your name in the transcript' in text
    assert "# the Obsidian vault" in text


def test_a_save_adds_and_removes_profiles(tmp_path: Path):
    loaded = config.load(tmp_path)
    standup = config.Profile("standup", "Standup", "default.md.j2", "Meetings/Standups", summary=False)
    config.save(replace(loaded, profiles={"meeting": loaded.profile("meeting"), "standup": standup}), tmp_path)
    text = (tmp_path / "config.toml").read_text(encoding="utf-8")
    assert "[profiles.standup]" in text
    assert "voice_note" not in text
    assert list(config.load(tmp_path).profiles) == ["meeting", "standup"]


def test_backups_rotate_at_five(tmp_path: Path):
    loaded = config.load(tmp_path)
    assert config.save(loaded, tmp_path) is None
    for second in range(7):
        names = replace(loaded.general, user_name=f"User {second}")
        backup = config.save(replace(loaded, general=names), tmp_path, now=datetime(2026, 12, 13, 10, 0, second))
        assert backup == tmp_path / f"config.toml.bak-20261213-1000{second:02d}"
    kept = config.backups(tmp_path)
    assert [p.name[-2:] for p in kept] == ["02", "03", "04", "05", "06"]
    assert 'user_name = "User 5"' in kept[-1].read_text(encoding="utf-8")


def test_two_saves_in_one_second_keep_both_backups(tmp_path: Path):
    loaded = config.load(tmp_path)
    config.save(loaded, tmp_path)
    now = datetime(2026, 12, 13, 10, 0, 0)
    first = config.save(loaded, tmp_path, now=now)
    second = config.save(loaded, tmp_path, now=now)
    assert first is not None and second is not None
    assert first != second
    assert len(config.backups(tmp_path)) == 2


def test_a_save_that_names_a_missing_template_fails_and_writes_nothing(tmp_path: Path):
    loaded = config.load(tmp_path)
    broken = replace(loaded.profile("meeting"), template="nothing.md.j2")
    with pytest.raises(config.FormatError, match="nothing.md.j2"):
        config.save(replace(loaded, profiles={"meeting": broken}), tmp_path)
    assert not (tmp_path / "config.toml").exists()


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('user_name = "Me"', "user_name = 5", r"\[general\]: 'user_name' must be a string, got int"),
        ('vault = "~/Vault"', "", r"\[general\]: 'vault' is missing"),
        ("warn_speakers = true", "warn_speakers = true\nspeakers = 2", r"\[capture\]: unknown keys: speakers"),
        ("audio_retention_days = 7", "audio_retention_days = -1", "'audio_retention_days' must be 0 or more"),
        ("audio_retention_days = 7", "audio_retention_days = 7.5", "'audio_retention_days' must be a whole number"),
        ("transcript_retention_days = 0 ", "transcript_retention_days = -1 ", "'transcript_retention_days' must be 0"),
        ("num_ctx = 32768", "num_ctx = 0", "'num_ctx' must be more than 0"),
        ("terms = []", 'terms = ["a", 1]', "'terms' must be a list of strings"),
        ("replace = {}", 'replace = { "a" = 1 }', "'replace' must be a table of strings"),
        ("replace = {}", 'replace = { " " = "b" }', "'replace' has an empty source phrase"),
        ("enabled = false", "enabled = true", "'model' must name an Ollama model"),
        (
            'backend = "parakeet-mlx"',
            'backend = "mlx-whisper"',
            "'backend' must be one of parakeet-mlx.*, got 'mlx-whisper'",
        ),
        ('model = "mlx-community/parakeet-tdt-0.6b-v3"', 'model = " "', "'model' must not be empty"),
        ("config_version = 1", "config_version = 2", "'config_version' must be 1, got 2"),
        ('label = "Meeting"', "", r"\[profiles\] \[meeting\]: 'label' is missing"),
        ('template = "default.md.j2"', 'template = "standup.md.j2"', r"'template' 'standup.md.j2' is not in"),
        ("[general]", "[general", "not valid TOML"),
        ('write = "new"', 'write = "replace"', "'write' must be one of new, append, got 'replace'"),
    ],
)
def test_a_bad_file_names_the_file_the_key_and_the_reason(tmp_path: Path, old: str, new: str, message: str):
    path = write(tmp_path, edited(old, new))
    with pytest.raises(config.FormatError, match=message) as error:
        config.load(tmp_path)
    assert str(path) in str(error.value)


def test_a_config_needs_a_profile(tmp_path: Path):
    text = defaults_text()
    write(tmp_path, text[: text.index("[profiles.meeting]")] + "[profiles]\n")
    with pytest.raises(config.FormatError, match="needs at least one profile"):
        config.load(tmp_path)


def test_an_unknown_profile_name_lists_the_known_ones(tmp_path: Path):
    with pytest.raises(KeyError, match="meeting, voice_note"):
        config.load(tmp_path).profile("standup")


def test_a_user_template_is_found_before_the_shipped_ones(tmp_path: Path):
    write(tmp_path, edited('template = "default.md.j2"', 'template = "standup.md.j2"'))
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates" / "standup.md.j2").write_text("{{ title }}\n", encoding="utf-8")
    assert config.load(tmp_path).profile("meeting").template == "standup.md.j2"
    assert config.template_exists("default.md.j2", tmp_path / "templates")
    assert not config.template_exists("planning.md.j2", tmp_path / "templates")


def test_write_defaults_to_new_and_can_be_append(tmp_path: Path):
    text = defaults_text()
    write(
        tmp_path,
        text.replace('write = "new"\n', "", 2).replace("summary = false\n", 'summary = false\nwrite = "append"\n'),
    )
    loaded = config.load(tmp_path)
    assert loaded.profile("meeting").write == "new"
    assert loaded.profile("voice_note").write == "append"


def test_a_mac_config_fails_with_a_clear_message_on_linux(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "linux-x86_64")
    mac = defaults_text().replace('backend = "onnx-parakeet"', 'backend = "parakeet-mlx"')
    with pytest.raises(
        config.FormatError,
        match=r"\[asr\]: 'backend' 'parakeet-mlx' runs only on darwin-arm64. Use 'onnx-parakeet' on linux-x86_64",
    ):
        config.parse_config(mac, "mine.toml")


def test_linux_defaults_name_the_linux_backend_and_model(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "linux-x86_64")
    assert config.load().asr == config.AsrConfig("onnx-parakeet", "istupakov/parakeet-tdt-0.6b-v3-onnx")


def test_a_linux_config_fails_with_a_clear_message_on_the_mac(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: "darwin-arm64")
    linux = defaults_text().replace('backend = "parakeet-mlx"', 'backend = "onnx-parakeet"')
    with pytest.raises(
        config.FormatError,
        match=r"\[asr\]: 'backend' 'onnx-parakeet' runs only on linux-x86_64. Use 'parakeet-mlx' on darwin-arm64",
    ):
        config.parse_config(linux, "mine.toml")


def test_a_config_without_a_live_table_gets_the_live_defaults():
    start = defaults_text().index("[live]")
    end = defaults_text().index("[profiles.meeting]")
    text = defaults_text()[:start] + defaults_text()[end:]
    assert config.parse_config(text, "old.toml").live == config.LiveConfig(2.0, 12.0)


def test_a_live_window_shorter_than_three_chunks_fails():
    text = defaults_text().replace("window_s = 12.0", "window_s = 5.0")
    with pytest.raises(config.FormatError, match="window_s"):
        config.parse_config(text, "bad.toml")


def test_a_config_without_a_ui_table_gets_the_default_theme():
    start = defaults_text().index("[ui]")
    end = defaults_text().index("[profiles.meeting]")
    text = defaults_text()[:start] + defaults_text()[end:]
    assert config.parse_config(text, "old.toml").ui.theme == "catppuccin-mocha"


def test_an_unknown_theme_stays_in_the_config_so_no_command_stops():
    text = defaults_text().replace('theme = "catppuccin-mocha"', 'theme = "neon"')
    assert config.parse_config(text, "mine.toml").ui.theme == "neon"


def test_the_default_theme_is_a_built_in_theme():
    assert config.DEFAULT_THEME in config.THEMES


def test_a_config_without_a_mascot_table_gets_the_defaults():
    start = defaults_text().index("[mascot]")
    end = defaults_text().index("[profiles.meeting]")
    text = defaults_text()[:start] + defaults_text()[end:]
    assert config.parse_config(text, "old.toml").mascot == config.MascotConfig()


def test_an_unknown_item_fails():
    text = defaults_text().replace('item = "none"', 'item = "monocle"')
    with pytest.raises(config.FormatError, match="item"):
        config.parse_config(text, "bad.toml")


def test_an_unknown_mascot_fails():
    text = defaults_text().replace('body = "blob"', 'body = "dragon"')
    with pytest.raises(config.FormatError, match="body"):
        config.parse_config(text, "bad.toml")


def test_a_folder_with_an_unknown_placeholder_fails_and_writes_nothing(tmp_path: Path):
    loaded = config.load(tmp_path)
    broken = replace(loaded.profile("meeting"), folder="Meetings/{{ week }}")
    with pytest.raises(config.FormatError, match=r"\[profiles.meeting\]: 'folder' 'Meetings/\{\{ week \}\}': 'week'"):
        config.save(replace(loaded, profiles={"meeting": broken}), tmp_path)
    assert not (tmp_path / "config.toml").exists()


def test_a_folder_placeholder_in_the_default_folder_is_checked(tmp_path: Path):
    (tmp_path / "config.toml").write_text(
        defaults_text().replace('"Meetings/Inbox"  #', '"Meetings/{{ date"  #', 1), encoding="utf-8"
    )
    with pytest.raises(config.FormatError, match=r"\[general\]: 'default_folder'"):
        config.load(tmp_path)


def test_an_old_config_without_transcript_retention_days_keeps_transcripts(tmp_path: Path):
    text = defaults_text().replace("transcript_retention_days = 0", "")
    assert config.parse_config(text, "old").general.transcript_retention_days == 0


def test_a_vault_for_this_run_replaces_the_config_vault(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    write(tmp_path, defaults_text())
    monkeypatch.setenv(config.VAULT_ENV, "/Users/paul/Obsidian/Nimbus")
    assert config.load(tmp_path).general.vault_path == Path("/Users/paul/Obsidian/Nimbus")


def test_a_save_keeps_the_config_vault_when_a_vault_is_set_for_this_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    path = write(tmp_path, defaults_text())
    before = path.read_text(encoding="utf-8")
    monkeypatch.setenv(config.VAULT_ENV, "/Users/paul/Obsidian/Nimbus")
    loaded = config.load(tmp_path)
    config.save(loaded, tmp_path)
    assert path.read_text(encoding="utf-8") == before
    config.save(replace(loaded, general=replace(loaded.general, user_name="Paul")), tmp_path)
    monkeypatch.delenv(config.VAULT_ENV)
    assert config.load(tmp_path).general.vault == "~/Vault"
    assert config.load(tmp_path).general.user_name == "Paul"


def test_a_vault_changed_in_settings_is_saved_even_with_a_vault_for_this_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    write(tmp_path, defaults_text())
    monkeypatch.setenv(config.VAULT_ENV, "/Users/paul/Obsidian/Nimbus")
    loaded = config.load(tmp_path)
    config.save(replace(loaded, general=replace(loaded.general, vault="~/Notes")), tmp_path)
    monkeypatch.delenv(config.VAULT_ENV)
    assert config.load(tmp_path).general.vault == "~/Notes"
