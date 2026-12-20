import time
from dataclasses import replace
from pathlib import Path

import pytest

from smolscribe import api, config
from smolscribe.asr.base import ModelMissingError
from smolscribe.capture.recorder import NamedSource, RecordError
from smolscribe.model import Bookmark, Consent, Note, Pause
from tests.asr.fakes import FakeLive
from tests.capture.fakes import FakeSource


def recordings(
    tmp_path: Path, open_live=FakeLive, fail_mic: bool = False, speakers: bool = False, warn: bool = True
) -> api.Recordings:
    settings = config.load()
    general = replace(settings.general, sessions_dir=str(tmp_path / "sessions"))
    capture = replace(settings.capture, warn_speakers=warn)
    settings = replace(settings, general=general, capture=capture, live=config.LiveConfig(chunk_s=0.5, window_s=3.0))

    def sources(voice_note: bool) -> dict:
        found = {"mic": NamedSource("fake-mic", FakeSource(24000, fail=fail_mic))}
        if not voice_note:
            found["system"] = NamedSource("fake-tap", FakeSource(48000, zeros=True))
        return found

    return api.Recordings(settings, sources, open_live, speakers_on=lambda: speakers)


def wait_for(condition, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.02)


def test_a_meeting_records_events_and_live_text(tmp_path: Path, consent: Consent):
    recording, warnings = recordings(tmp_path).start("meeting", consent)
    assert warnings == []
    assert not recording.voice_note
    note = recording.note("Ask Sam")
    assert isinstance(note, Note)
    assert isinstance(recording.pause(), Pause)
    assert recording.paused
    recording.resume()
    recording.bookmark("Ship")
    wait_for(lambda: recording.live_status().state == "on")
    wait_for(lambda: recording.levels()["mic"] > 0.5)
    time.sleep(1.2)
    recording.stop()
    session = api.Session.open(recording.path)
    events = session.read_events()
    assert [type(e) for e in events] == [Note, Pause, Pause, Bookmark]
    assert not session.is_unfinished()
    lines = session.read_live()
    assert lines and {line.channel for line in lines} == {"mic"}  # the tap gave zeros, so no pass ran there
    assert session.read_meta().consent == consent


def test_a_voice_note_has_no_system_channel(tmp_path: Path):
    recording, _ = recordings(tmp_path).start("voice_note", None)
    assert recording.voice_note
    assert set(recording.levels()) == {"mic"}
    recording.stop()
    assert not (recording.path / "system.wav").exists()
    assert api.Session.open(recording.path).read_meta().consent is None


def test_no_model_still_records(tmp_path: Path):
    def missing():
        raise ModelMissingError("no model")

    recording, _ = recordings(tmp_path, missing).start("voice_note", None)
    wait_for(lambda: recording.live_status().state == "off")
    recording.note("still works")
    recording.stop()
    assert len(api.Session.open(recording.path).read_events()) == 1
    assert not (recording.path / "live.jsonl").exists()


@pytest.mark.parametrize(
    ("mode", "speakers", "warn", "expected"),
    [
        ("meeting", True, True, ["Speakers on. Use headphones."]),
        ("meeting", False, True, []),
        ("meeting", True, False, []),
        ("voice_note", True, True, []),
    ],
)
def test_a_meeting_through_speakers_warns(tmp_path: Path, consent: Consent, mode, speakers, warn, expected):
    recording, warnings = recordings(tmp_path, speakers=speakers, warn=warn).start(mode, consent)
    recording.stop()
    assert warnings == expected


def test_a_mic_that_does_not_start_raises(tmp_path: Path):
    with pytest.raises(RecordError, match="microphone"):
        recordings(tmp_path, fail_mic=True).start("voice_note", None)


def test_the_status_before_a_recording_says_when_the_model_is_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # huggingface-hub reads the cache path once, at import. Another test can import it before HOME moves (D31).
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    from huggingface_hub import constants

    monkeypatch.setattr(constants, "HF_HUB_CACHE", str(tmp_path / "hf-cache"))
    backend = api.Recordings(config.load())
    status = backend.live_status()
    assert status.state == "off"
    assert status.message == "No model installed"


def test_recent_speakers_come_from_past_sessions_newest_first(tmp_path: Path, started):
    from datetime import timedelta

    from smolscribe.model import SpeakerMark
    from smolscribe.recording import recent_speakers

    root = tmp_path / "sessions"
    for minutes, names in [(0, ["Sam", "Charlie"]), (10, ["charlie", "Dee"])]:
        session = api.Session.create(root, started + timedelta(minutes=minutes), None)
        with session.event_log() as log:
            for t, name in enumerate(names):
                log.append(SpeakerMark(float(t), name, "system"))
    broken = api.Session.create(root, started + timedelta(minutes=20), None)
    broken.events_path.write_text("not json\n{}\n")
    assert recent_speakers(root) == ["Dee", "charlie", "Sam"]
