"""A simulated call on Linux, from the sound card to the note in the vault, with no fakes.

The call sink plays `audio/call.flac` and the room sink plays `audio/mic.flac`, so the two channels take turns as on a
real call. The clips come from LibriSpeech (`audio/README.md`).
"""

import re
import subprocess
import time
import wave
from dataclasses import replace
from pathlib import Path

from typer.testing import CliRunner

from smolscribe import api, cli, config
from smolscribe.model import Channel, Consent
from tests.capture.pulse_server import CALL_SINK, MIC_SOURCE, ROOM_SINK

AUDIO = Path(__file__).parent / "audio"
TURNS: list[tuple[Channel, str]] = [
    ("system", "Mister Quilter is the apostle of the middle classes and we are glad to welcome his gospel"),
    ("mic", "The little girl had been asleep but she heard the raps and opened the door"),
    ("system", "A man said to the universe sir I exist"),
    ("mic", "As for etchings they are of two kinds British and foreign"),
]
MIN_RECALL = 0.8


def words(text: str) -> list[str]:
    return re.findall(r"[a-z']+", text.lower())


def recall(expected: str, heard: str) -> float:
    """The share of the expected words that the text has, in any order."""
    pool = words(heard)
    found = 0
    for word in words(expected):
        if word in pool:
            pool.remove(word)
            found += 1
    return found / len(words(expected))


def rate(wav: Path) -> int:
    with wave.open(str(wav)) as file:
        return file.getframerate()


def settings_for(tmp_path: Path) -> config.Config:
    settings = config.load()
    general = replace(
        settings.general,
        user_name="Paul",
        sessions_dir=str(tmp_path / "sessions"),
        vault=str(tmp_path / "Vault"),
    )
    return replace(settings, general=general)


def play_call() -> None:
    players = [
        subprocess.Popen(["paplay", "-d", sink, str(AUDIO / name)])
        for sink, name in ((CALL_SINK, "call.flac"), (ROOM_SINK, "mic.flac"))
    ]
    for player in players:
        assert player.wait(timeout=60) == 0


def test_the_linux_defaults_pick_pulse_and_onnx(pulse_server: str, tmp_path: Path):
    settings = settings_for(tmp_path)
    assert (settings.asr.backend, settings.asr.model) == ("onnx-parakeet", "istupakov/parakeet-tdt-0.6b-v3-onnx")


def test_doctor_passes_on_the_real_server(pulse_server: str):
    result = CliRunner().invoke(cli.app, ["doctor"])
    assert "fail" not in result.output.lower(), result.output
    assert result.exit_code == 0, result.output


def test_a_call_becomes_a_note(pulse_server: str, tmp_path: Path, consent: Consent):
    settings = settings_for(tmp_path)
    recording, warnings = api.Recordings(settings).start("meeting", consent)
    try:
        assert warnings == []
        time.sleep(0.5)
        play_call()
        time.sleep(1.0)
        recording.note("Ask about the etchings")
        # The live text needs a pass after the last word.
        deadline = time.monotonic() + 30
        while recall(TURNS[-1][1], " ".join(line.text for line in recording.live_lines())) < MIN_RECALL:
            assert time.monotonic() < deadline, recording.live_lines()
            time.sleep(0.5)
    finally:
        recording.stop()

    session = api.Session.open(recording.path)
    capture = session.read_meta().capture
    assert capture is not None
    assert (capture.mic_device, capture.system_source) == (MIC_SOURCE, "pulse-monitor")
    assert (rate(session.mic_wav), rate(session.system_wav)) == (44100, 48000)
    live = {ch: " ".join(line.text for line in session.read_live() if line.channel == ch) for ch in ("mic", "system")}
    for channel, text in TURNS:
        assert recall(text, live[channel]) >= MIN_RECALL, (channel, live[channel])

    result = CliRunner().invoke(cli.app, ["process", str(session.path)])
    assert result.exit_code == 0, result.output
    heard = {ch: " ".join(u.text for u in session.read_transcript() if u.channel == ch) for ch in ("mic", "system")}
    for channel, text in TURNS:
        assert recall(text, heard[channel]) >= MIN_RECALL, (channel, heard[channel])
    starts = [min(u.start for u in session.read_transcript() if words(text)[-1] in words(u.text)) for _, text in TURNS]
    assert starts == sorted(starts)

    note = api.write(session, settings=settings)
    assert note.is_relative_to(tmp_path / "Vault" / "Meetings" / "Inbox")
    text = note.read_text(encoding="utf-8")
    assert "Ask about the etchings" in text
    assert "Paul" in text
    for _, line in TURNS:
        assert recall(line, text) >= MIN_RECALL


def test_a_voice_note_records_only_the_mic(pulse_server: str, tmp_path: Path):
    settings = settings_for(tmp_path)
    recording, _ = api.Recordings(settings).start("voice_note", None)
    try:
        time.sleep(0.5)
        player = subprocess.Popen(["paplay", "-d", ROOM_SINK, str(AUDIO / "mic.flac")])
        assert player.wait(timeout=60) == 0
    finally:
        recording.stop()
    session = api.Session.open(recording.path)
    assert not session.system_wav.exists()
    result = CliRunner().invoke(cli.app, ["process", str(session.path)])
    assert result.exit_code == 0, result.output
    heard = " ".join(u.text for u in session.read_transcript())
    assert {u.channel for u in session.read_transcript()} == {"mic"}
    for channel, text in TURNS:
        if channel == "mic":
            assert recall(text, heard) >= MIN_RECALL, heard
