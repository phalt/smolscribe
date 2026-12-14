from pathlib import Path

import pytest
from typer.testing import CliRunner

from smolscribe import upgrade
from smolscribe.cli import app


@pytest.fixture
def tool_env(tmp_path: Path) -> Path:
    (tmp_path / "uv-receipt.toml").write_text("[tool]\n")
    return tmp_path


def test_runs_uv_tool_upgrade(tool_env):
    calls = []
    code = upgrade.run(tool_env, uv=lambda: Path("/bin/uv"), call=lambda args: calls.append(args) or 0)
    assert code == 0
    assert calls == [["/bin/uv", "tool", "upgrade", "smolscribe"]]


def test_returns_the_uv_exit_code(tool_env):
    assert upgrade.run(tool_env, uv=lambda: Path("/bin/uv"), call=lambda args: 2) == 2


def test_refuses_an_install_that_is_not_a_uv_tool(tmp_path):
    with pytest.raises(upgrade.UpgradeError, match="Not installed with uv tool"):
        upgrade.run(tmp_path, uv=lambda: Path("/bin/uv"), call=lambda args: 0)


def test_names_the_installer_when_uv_is_missing(tool_env):
    with pytest.raises(upgrade.UpgradeError, match="smolscribe.dev/install.sh"):
        upgrade.run(tool_env, uv=lambda: None, call=lambda args: 0)


def test_finds_uv_in_local_bin_when_not_on_path(tmp_path, monkeypatch):
    (tmp_path / ".local/bin").mkdir(parents=True)
    (tmp_path / ".local/bin/uv").write_text("")
    monkeypatch.setenv("PATH", "")
    monkeypatch.delenv("UV_INSTALL_DIR", raising=False)
    monkeypatch.delenv("XDG_BIN_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    assert upgrade.find_uv() == tmp_path / ".local/bin/uv"


def test_command_in_a_dev_environment_exits_1():
    result = CliRunner().invoke(app, ["upgrade"])
    assert result.exit_code == 1
    assert "Not installed with uv tool" in result.output
