from datetime import datetime
from pathlib import Path

import pytest

from smolscribe.model import Consent
from smolscribe.store.session import Session


@pytest.fixture
def session(tmp_path: Path, started: datetime, consent: Consent) -> Session:
    return Session.create(tmp_path / "sessions", started, consent)
