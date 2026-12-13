from datetime import UTC, datetime, timedelta

import pytest

from smolscribe.model import Consent


@pytest.fixture
def started() -> datetime:
    return datetime(2026, 12, 13, 14, 0, 5, tzinfo=UTC)


@pytest.fixture
def consent(started: datetime) -> Consent:
    return Consent(confirmed_at=started - timedelta(seconds=40), participants_consent=True, self_confirmed=True)
