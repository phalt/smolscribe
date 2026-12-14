import asyncio
from pathlib import Path

from smolscribe.tui.paths import PathSuggester


def suggest(base: Path, value: str, *, files: bool = False) -> str | None:
    return asyncio.run(PathSuggester(base, files=files).get_suggestion(value))


def test_it_completes_the_last_part_and_keeps_the_typed_start(home: Path):
    (home / "Vault" / "Templates").mkdir(parents=True)
    (home / ".hidden").mkdir()
    assert suggest(home, "~/Va") == "~/Vault/"
    assert suggest(home, "~/va") == "~/Vault/"
    assert suggest(home, "~/Vault") == "~/Vault/"
    assert suggest(home, "~/Vault/") == "~/Vault/Templates/"
    assert suggest(home, "~/.h") == "~/.hidden/"
    assert suggest(home, "~/h") is None
    assert suggest(home, "") is None


def test_a_relative_path_starts_in_the_base_and_files_need_files(tmp_path: Path):
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "summary.md").write_text("x")
    assert suggest(tmp_path, "pro") == "prompts/"
    assert suggest(tmp_path, "prompts/su") is None
    assert suggest(tmp_path, "prompts/su", files=True) == "prompts/summary.md"
    assert suggest(tmp_path, "missing/x") is None
