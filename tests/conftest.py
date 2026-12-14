from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from smolscribe.model import Consent


@pytest.fixture(autouse=True)
def home(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(path))
    return path


@pytest.fixture
def started() -> datetime:
    return datetime(2026, 12, 13, 14, 0, 5, tzinfo=UTC)


@pytest.fixture
def consent(started: datetime) -> Consent:
    return Consent(confirmed_at=started - timedelta(seconds=40), participants_consent=True, self_confirmed=True)
