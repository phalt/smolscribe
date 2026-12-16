import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.capture.pulse_server import pulse_server  # noqa: F401  (fixture)

HOMES = Path(__file__).parent / "homes"
# `make e2e-mine` sets this to your config folder. The tests then also run with a copy of it.
MINE = "SMOLSCRIBE_E2E_CONFIG"
# A home here that holds only some files gets the rest from the home it names.
BASES = {"linux": "lived-in"}


@pytest.fixture
def user_home(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A copy of a home folder from `homes/`, so a journey can change it. The app and the test both use it.

    The copy is in /tmp, not in pytest's deep temporary folder, so its paths are as long as a real home's.
    """
    path = Path(tempfile.mkdtemp(prefix="home-", dir="/tmp")) / "paul"
    if request.param == "mine":
        shutil.copytree(Path(os.environ[MINE]).expanduser(), path / ".config/smolscribe", symlinks=True)
    else:
        if request.param in BASES:
            shutil.copytree(HOMES / BASES[request.param], path, symlinks=True)
        shutil.copytree(HOMES / request.param, path, symlinks=True, dirs_exist_ok=True)
    monkeypatch.setenv("HOME", str(path))
    yield path
    shutil.rmtree(path.parent)
