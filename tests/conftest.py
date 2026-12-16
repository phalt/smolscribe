from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from smolscribe import platform
from smolscribe.model import Consent


@pytest.fixture(autouse=True)
def home(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(path))
    return path


@pytest.fixture(autouse=True)
def mac(monkeypatch: pytest.MonkeyPatch) -> None:
    """The tests run as on the Mac on every machine, so CI on Ubuntu tests the same as the pre-push hook on the Mac.
    A test for another machine patches `platform.machine` or `platform.profile` itself.
    """
    monkeypatch.setattr(platform, "machine", lambda: platform.MAC.machine)


@pytest.fixture
def started() -> datetime:
    return datetime(2026, 12, 13, 14, 0, 5, tzinfo=UTC)


@pytest.fixture
def consent(started: datetime) -> Consent:
    return Consent(confirmed_at=started - timedelta(seconds=40), participants_consent=True, self_confirmed=True)
