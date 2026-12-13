from pathlib import Path

import pytest

from smolscribe.writers.base import Writer
from smolscribe.writers.file import FileWriter, safe_stem


def test_writes_a_new_note_in_a_new_folder(tmp_path: Path):
    writer: Writer = FileWriter(tmp_path)
    path = writer.write("Meetings/Inbox", "2026-12-13 Sprint planning", "# hi\n")
    assert path == tmp_path / "Meetings" / "Inbox" / "2026-12-13 Sprint planning.md"
    assert path.read_text(encoding="utf-8") == "# hi\n"


def test_never_replaces_an_existing_note(tmp_path: Path):
    writer = FileWriter(tmp_path)
    first = writer.write("", "Note", "edited in Obsidian\n")
    second = writer.write("", "Note", "second\n")
    third = writer.write("", "Note", "third\n")
    assert [first.name, second.name, third.name] == ["Note.md", "Note 2.md", "Note 3.md"]
    assert first.read_text(encoding="utf-8") == "edited in Obsidian\n"


def test_a_folder_outside_the_vault_is_an_error(tmp_path: Path):
    writer = FileWriter(tmp_path / "vault")
    for folder in ("../outside", "/etc", "a/../../b"):
        with pytest.raises(ValueError, match="inside the vault"):
            writer.write(folder, "Note", "x")


def test_a_symlink_out_of_the_vault_is_an_error(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "escape").symlink_to(tmp_path)
    with pytest.raises(ValueError, match="inside the vault"):
        FileWriter(vault).write("escape", "Note", "x")


@pytest.mark.parametrize(
    ("stem", "safe"),
    [
        ("Sprint planning: Kraken", "Sprint planning Kraken"),
        ("a/b\\c#d^e[f]g|h?", "a b c d e f g h"),
        ("..hidden", "hidden"),
        ("x" * 200, "x" * 120),
    ],
)
def test_names_lose_characters_that_obsidian_does_not_allow(stem: str, safe: str):
    assert safe_stem(stem) == safe


def test_a_name_with_no_usable_characters_is_an_error():
    with pytest.raises(ValueError, match="no usable characters"):
        safe_stem(":/?")
