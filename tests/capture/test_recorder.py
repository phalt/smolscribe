import time
import wave
from pathlib import Path

import pytest

from smolscribe import platform
from smolscribe.capture import recorder as recorder_module
from smolscribe.capture.recorder import NamedSource, Recorder, RecordError
from smolscribe.capture.wav import WavWriter
from smolscribe.model import Mute, Note, Pause
from smolscribe.store.session import Session
from tests.capture.fakes import FakeSource

SWITCH_SLACK_S = 0.05
SLOW_STOP_S = 1.5


def frames(path: Path) -> tuple[int, bytes]:
    with wave.open(str(path), "rb") as wav:
        return wav.getframerate(), wav.readframes(wav.getnframes())


def make(session: Session, mic: FakeSource | None = None, system: FakeSource | None = None) -> Recorder:
    return Recorder(
        session,
        {
            "mic": NamedSource("fake-mic", mic or FakeSource(24000, device="Fake mic")),
            "system": NamedSource("fake-tap", system or FakeSource(48000)),
        },
    )


def test_a_recording_writes_both_wavs_the_events_and_the_end_time(session: Session):
    recorder = make(session)
    assert recorder.start() == []
    recorder.note("Check quarterly targets")
    time.sleep(0.5)
    recorder.check()
    recorder.stop()

    # Upper bounds leave room for a slow CI runner: PR 15 saw a 0.727 s stop after a 0.5 s sleep.
    mic_rate, mic = frames(session.mic_wav)
    system_rate, system = frames(session.system_wav)
    assert (mic_rate, system_rate) == (24000, 48000)
    assert 0.4 < len(mic) / 2 / mic_rate < SLOW_STOP_S
    assert 0.4 < len(system) / 2 / system_rate < SLOW_STOP_S
    [note] = session.read_events()
    assert isinstance(note, Note) and note.text == "Check quarterly targets"
    meta = session.read_meta()
    assert not meta.unfinished
    assert meta.session.duration_s is not None and 0.4 < meta.session.duration_s < SLOW_STOP_S
    assert meta.capture is not None
    assert (meta.capture.mic_device, meta.capture.system_source) == ("Fake mic", "fake-tap")
    assert meta.capture.mic_offset_s is not None and meta.capture.mic_offset_s < 0.1
    assert meta.capture.system_offset_s is not None and meta.capture.system_offset_s < 0.1
    assert not meta.capture.system_missing
    assert recorder.system_heard_sound is True


def test_the_first_check_with_audio_on_each_track_saves_the_offsets(session: Session):
    recorder = make(session)
    recorder.start()
    time.sleep(0.1)
    recorder.check()
    capture = session.read_meta().capture
    recorder.stop()
    assert capture is not None and capture.mic_offset_s is not None and capture.system_offset_s is not None


def test_a_pause_writes_silence_and_logs_both_ends(session: Session):
    recorder = make(session)
    recorder.start()
    time.sleep(0.2)
    recorder.pause()
    recorder.pause()
    time.sleep(0.3)
    recorder.resume()
    recorder.resume()
    time.sleep(0.2)
    recorder.stop()

    start, end = session.read_events()
    assert start == Pause(t=start.t, action="start") and end == Pause(t=end.t, action="end")
    rate, mic = frames(session.mic_wav)
    paused = mic[int((start.t + SWITCH_SLACK_S) * rate) * 2 : int((end.t - SWITCH_SLACK_S) * rate) * 2]
    assert len(paused) > 0.1 * rate * 2
    assert paused.count(0) == len(paused)
    assert mic[int(0.05 * rate) * 2 : int(0.15 * rate) * 2].count(0) < 0.1 * rate
    assert len(mic) / 2 / rate > 0.6


def test_a_mute_silences_the_mic_only_and_a_pause_keeps_it(session: Session):
    recorder = make(session)
    recorder.start()
    time.sleep(0.2)
    recorder.mute()
    assert recorder.mute() is None
    time.sleep(0.1)
    recorder.pause()
    recorder.resume()
    time.sleep(0.3)
    recorder.unmute()
    assert recorder.unmute() is None
    time.sleep(0.2)
    recorder.stop()

    muted, _, resumed, unmuted = session.read_events()
    assert muted == Mute(t=muted.t, action="start") and unmuted == Mute(t=unmuted.t, action="end")
    rate, mic = frames(session.mic_wav)
    silent = mic[int((resumed.t + SWITCH_SLACK_S) * rate) * 2 : int((unmuted.t - SWITCH_SLACK_S) * rate) * 2]
    assert len(silent) > 0.1 * rate * 2
    assert silent.count(0) == len(silent)
    rate, system = frames(session.system_wav)
    heard = system[int((resumed.t + SWITCH_SLACK_S) * rate) * 2 : int((unmuted.t - SWITCH_SLACK_S) * rate) * 2]
    assert heard.count(0) < len(heard) / 2


def test_a_source_warning_is_a_start_warning(session: Session):
    recorder = make(session, mic=FakeSource(24000, device="Built-in", warning="No mic Studio. Recording Built-in."))
    warnings = recorder.start()
    recorder.stop()
    assert warnings == ["No mic Studio. Recording Built-in."]
    capture = session.read_meta().capture
    assert capture is not None and capture.mic_device == "Built-in"


def test_without_system_audio_the_mic_records_alone(session: Session):
    recorder = make(session, system=FakeSource(fail=True))
    [warning] = recorder.start()
    time.sleep(0.2)
    recorder.stop()

    assert "System audio did not start: no such device" in warning
    assert session.mic_wav.exists()
    assert not session.system_wav.exists()
    capture = session.read_meta().capture
    assert capture is not None and capture.system_missing
    assert recorder.system_heard_sound is None


def test_without_a_mic_the_session_ends_with_an_error(session: Session):
    with pytest.raises(RecordError, match="The microphone did not start: no such device"):
        make(session, mic=FakeSource(fail=True)).start()
    assert not session.read_meta().unfinished


def test_digital_silence_on_the_system_track_warns_once(session: Session, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(recorder_module, "SILENCE_WARNING_S", 0.2)
    recorder = make(session, system=FakeSource(48000, zeros=True))
    recorder.start()
    assert recorder.check() == []
    time.sleep(0.4)
    [warning] = recorder.check()
    assert recorder.check() == []
    recorder.stop()
    assert "System Audio Recording" in warning
    assert recorder.system_heard_sound is False


def test_the_silence_warning_on_linux_names_the_output_and_not_macos(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "machine", lambda: platform.LINUX.machine)
    hint = recorder_module.silence_hint()
    assert "records the default output" in hint
    assert "System Settings" not in hint and "terminal" not in hint


def test_paused_silence_does_not_count_as_missing_permission(session: Session, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(recorder_module, "SILENCE_WARNING_S", 0.2)
    recorder = make(session, system=FakeSource(48000, zeros=True))
    recorder.start()
    recorder.pause()
    time.sleep(0.4)
    assert recorder.check() == []
    recorder.stop()


def test_an_existing_wav_is_never_replaced(session: Session):
    session.mic_wav.write_bytes(b"not mine")
    with pytest.raises(RecordError, match="The microphone did not start: .*File exists"):
        make(session).start()
    assert session.mic_wav.read_bytes() == b"not mine"


def test_a_write_error_stops_the_recording(session: Session, monkeypatch: pytest.MonkeyPatch):
    def full(self: WavWriter, pcm: bytes) -> None:
        raise OSError("No space left on device")

    monkeypatch.setattr(WavWriter, "write", full)
    recorder = make(session)
    recorder.start()
    time.sleep(0.1)
    with pytest.raises(RecordError, match="Cannot write mic.wav: No space left on device"):
        recorder.check()
    with pytest.raises(RecordError, match="cannot write mic.wav"):
        recorder.stop()
    assert not session.read_meta().unfinished
