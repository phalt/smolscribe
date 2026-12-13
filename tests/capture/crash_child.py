import sys
import time
from datetime import datetime
from pathlib import Path

from smolscribe.capture.recorder import NamedSource, Recorder
from smolscribe.model import Consent
from smolscribe.store.session import Session
from tests.capture.fakes import FakeSource

now = datetime.now().astimezone()
session = Session.create(
    Path(sys.argv[1]), now, Consent(confirmed_at=now, participants_consent=True, self_confirmed=True)
)
recorder = Recorder(
    session, {"mic": NamedSource("fake", FakeSource(24000)), "system": NamedSource("fake", FakeSource(48000))}
)
recorder.start()
recorder.note("before the kill")
while True:
    time.sleep(0.1)
    recorder.check()
    print(session.path, flush=True)
