import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

INSTALLER = "curl -fsSL https://smolscribe.dev/install.sh | sh"


class UpgradeError(Exception):
    pass


def is_uv_tool(prefix: Path) -> bool:
    """uv writes this receipt into the environment of each tool that `uv tool install` makes."""
    return (prefix / "uv-receipt.toml").is_file()


def find_uv() -> Path | None:
    found = shutil.which("uv")
    if found:
        return Path(found)
    for folder in (os.environ.get("UV_INSTALL_DIR"), os.environ.get("XDG_BIN_HOME"), Path.home() / ".local/bin"):
        if folder and (Path(folder) / "uv").is_file():
            return Path(folder) / "uv"
    return None


def run(
    prefix: Path = Path(sys.prefix),
    uv: Callable[[], Path | None] = find_uv,
    call: Callable[[list[str]], int] = subprocess.call,
) -> int:
    """Run `uv tool upgrade smolscribe` and return its exit code."""
    if not is_uv_tool(prefix):
        raise UpgradeError("Not installed with uv tool. Upgrade with the tool that installed smolscribe.")
    binary = uv()
    if binary is None:
        raise UpgradeError(f"uv not found. Run: {INSTALLER}")
    return call([str(binary), "tool", "upgrade", "smolscribe"])
