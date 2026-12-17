import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
import tomlkit
from tomlkit.items import Table

from smolscribe import platform
from tests.capture.pulse_server import pulse_server  # noqa: F401  (fixture)

HOMES = Path(__file__).parent / "homes"
# `make e2e-mine` sets this to your config folder. The tests then also run with a copy of it.
MINE = "SMOLSCRIBE_E2E_CONFIG"
# A home here that holds only some files gets the rest from the home it names.
BASES = {"linux": "lived-in"}


@pytest.fixture
def mac() -> None:
    """The real app runs as on this machine, so the test process does too."""


def _asr_for_this_machine(path: Path) -> None:
    """The lived-in home is a Mac home. On Linux it names the Linux backend, as a Linux user's config does."""
    here = platform.profile()
    if not path.is_file() or here is None:
        return
    document = tomlkit.parse(path.read_text(encoding="utf-8"))
    asr = document["asr"]
    assert isinstance(asr, Table)
    if asr["backend"] not in here.backends:
        asr["backend"], asr["model"] = here.backend, here.default_model
        path.write_text(tomlkit.dumps(document), encoding="utf-8")


def copy_home(name: str, path: Path) -> None:
    if name in BASES:
        shutil.copytree(HOMES / BASES[name], path, symlinks=True)
    shutil.copytree(HOMES / name, path, symlinks=True, dirs_exist_ok=True)
    _asr_for_this_machine(path / ".config/smolscribe/config.toml")


@pytest.fixture
def user_home(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A copy of a home folder from `homes/`, so a journey can change it. The app and the test both use it.

    The copy is in /tmp, not in pytest's deep temporary folder, so its paths are as long as a real home's.
    """
    path = Path(tempfile.mkdtemp(prefix="home-", dir="/tmp")) / "paul"
    if request.param == "mine":
        shutil.copytree(Path(os.environ[MINE]).expanduser(), path / ".config/smolscribe", symlinks=True)
    else:
        copy_home(request.param, path)
    monkeypatch.setenv("HOME", str(path))
    yield path
    shutil.rmtree(path.parent)
