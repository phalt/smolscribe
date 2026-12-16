import dataclasses
import math
import os
import subprocess
import threading
import time
from array import array

import pytest

from smolscribe import platform
from smolscribe.capture import base, pulse
from smolscribe.model import Check
from tests.capture.pulse_server import CALL_SINK, MIC_SOURCE, ROOM_SINK, needs_pulseaudio

INFO = """Server String: /run/user/1000/pulse/native
Server Name: PulseAudio (on PipeWire 1.0.5)
Default Sink: alsa_output.pci-0000_00_1f.3.analog-stereo
Default Source: alsa_input.pci-0000_00_1f.3.analog-stereo
"""
SOURCES = (
    "55\talsa_output.pci-0000_00_1f.3.analog-stereo.monitor\tPipeWire\ts32le 2ch 48000Hz\tSUSPENDED\n"
    "56\talsa_input.pci-0000_00_1f.3.analog-stereo\tPipeWire\ts32le 2ch 48000Hz\tSUSPENDED\n"
    "80\tbluez_input.AC_80_0A_11_22_33.0\tPipeWire\tfloat32le 1ch 16000Hz\tSUSPENDED\n"
)
SINKS = """Sink #54
\tState: SUSPENDED
\tName: alsa_output.usb-Jabra.analog-stereo
\tActive Port: analog-output-speaker
Sink #55
\tState: SUSPENDED
\tName: alsa_output.pci-0000_00_1f.3.analog-stereo
\tPorts:
\t\tanalog-output-speaker: Speakers (type: Speaker, priority: 100, availability unknown)
\t\tanalog-output-headphones: Headphones (type: Headphones, priority: 200, available)
\tActive Port: {port}
"""


def fake_pactl(port: str = "analog-output-headphones", sources: str = SOURCES, info: str = INFO) -> pulse.Pactl:
    outputs = {("info",): info, ("list", "sources", "short"): sources, ("list", "sinks"): SINKS.format(port=port)}
    return lambda *args: outputs[args]


@pytest.fixture
def tools(monkeypatch: pytest.MonkeyPatch) -> None:
    """The checks look for `parec` and `pactl` first. CI and the Mac do not have them."""
    monkeypatch.setattr(pulse.shutil, "which", lambda tool: f"/usr/bin/{tool}")


def down(*args: str) -> str:
    raise subprocess.CalledProcessError(1, ["pactl", *args], stderr="Connection failure: Connection refused")


def test_the_mic_list_leaves_out_monitors():
    assert pulse.input_devices(fake_pactl()) == [
        "alsa_input.pci-0000_00_1f.3.analog-stereo", "bluez_input.AC_80_0A_11_22_33.0",
    ]  # fmt: skip


def test_no_audio_server_means_no_mics_and_no_speakers():
    assert pulse.input_devices(down) == []
    assert pulse.speakers_on(down) is False


def test_each_source_records_at_its_own_rate():
    rates = pulse.source_rates(fake_pactl())
    assert rates["bluez_input.AC_80_0A_11_22_33.0"] == 16000
    assert rates["alsa_output.pci-0000_00_1f.3.analog-stereo.monitor"] == 48000


@pytest.mark.parametrize(("port", "on"), [("analog-output-speaker", True), ("analog-output-headphones", False)])
def test_speakers_come_from_the_active_port_of_the_default_sink(port: str, on: bool):
    assert pulse.speakers_on(fake_pactl(port)) is on


def test_a_missing_mic_records_the_default_source_with_a_warning():
    assert pulse.named_or_default("default", fake_pactl()) == ("alsa_input.pci-0000_00_1f.3.analog-stereo", None)
    assert pulse.named_or_default("bluez_input.AC_80_0A_11_22_33.0", fake_pactl()) == (
        "bluez_input.AC_80_0A_11_22_33.0", None,
    )  # fmt: skip
    assert pulse.named_or_default("USB Mic", fake_pactl()) == (
        "alsa_input.pci-0000_00_1f.3.analog-stereo",
        "No mic USB Mic. Recording alsa_input.pci-0000_00_1f.3.analog-stereo.",
    )


def test_parec_records_mono_16_bit_at_the_given_rate():
    assert pulse.parec_command("mic", 44100) == [
        "parec", "--raw", "--format=s16le", "--channels=1", "--rate=44100", "--latency-msec=20", "-d", "mic",
    ]  # fmt: skip


def test_the_pump_sends_only_whole_samples():
    read, write = os.pipe()
    got: list[bytes] = []
    for part in (b"\x01", b"\x02\x03", b"\x04\x05\x06"):
        os.write(write, part)
        time.sleep(0.01)
    os.close(write)
    pulse._pump(read, got.append, threading.Event())
    os.close(read)
    assert all(len(chunk) % 2 == 0 for chunk in got)
    assert b"".join(got) == b"\x01\x02\x03\x04\x05\x06"


def test_mic_checks_report_the_server_the_mic_and_speakers(tools: None):
    found = pulse.mic_checks("default", fake_pactl("analog-output-speaker"), sound=lambda source: True)
    assert found == [
        Check("Audio server", "ok", "PulseAudio (on PipeWire 1.0.5)"),
        Check("Microphone", "ok", "alsa_input.pci-0000_00_1f.3.analog-stereo"),
        Check("Output", "warn", "Speakers", "Use headphones"),
    ]


def test_a_silent_mic_warns(tools: None):
    found = pulse.mic_checks("default", fake_pactl(), sound=lambda source: False)
    assert found[-1] == Check("Microphone", "warn", "Silent", "Unmute the microphone")


def test_a_monitor_as_the_default_source_is_no_mic(tools: None):
    info = INFO.replace("Default Source: alsa_input", "Default Source: alsa_output").replace(
        "analog-stereo\n", "analog-stereo.monitor\n", 2
    )
    found = pulse.mic_checks("default", fake_pactl(info=info), sound=lambda source: True)
    assert found[-1] == Check("Microphone", "warn", "No microphone", pulse.MIC_FIX)


def test_no_audio_server_fails_the_mic_check(tools: None):
    assert pulse.mic_checks("default", down) == [Check("Audio server", "fail", "Not running", pulse.SERVER_FIX)]


def test_missing_tools_fail_the_mic_check(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(pulse.shutil, "which", lambda tool: None if tool == "parec" else f"/usr/bin/{tool}")
    assert pulse.mic_checks("default", fake_pactl()) == [
        Check("Audio tools", "fail", "parec or pactl missing", pulse.PACKAGE_FIX)
    ]


def test_the_monitor_check_needs_the_default_sink_monitor():
    assert pulse.monitor_checks(fake_pactl()) == [
        Check("Call audio", "ok", "alsa_output.pci-0000_00_1f.3.analog-stereo.monitor")
    ]
    no_monitor = SOURCES.splitlines(keepends=True)[1]
    assert pulse.monitor_checks(fake_pactl(sources=no_monitor))[0].status == "warn"


# Real PulseAudio from here on: a private server with null sinks (tests/capture/pulse_server.py).


def tone(rate: int, seconds: float) -> bytes:
    return array(
        "h", (int(8000 * math.sin(2 * math.pi * 440 * i / rate)) for i in range(int(rate * seconds)))
    ).tobytes()


def play(sink: str, rate: int, seconds: float) -> subprocess.Popen[bytes]:
    player = subprocess.Popen(
        ["pacat", "--raw", "--format=s16le", "--channels=1", f"--rate={rate}", "-d", sink],
        stdin=subprocess.PIPE,
    )
    assert player.stdin is not None
    player.stdin.write(tone(rate, seconds))
    player.stdin.close()
    return player


def record_while_playing(source: pulse.ParecSource, sink: str, rate: int) -> tuple[pulse.SourceInfo, bytes]:
    got: list[bytes] = []
    lock = threading.Lock()

    def collect(pcm: bytes) -> None:
        with lock:
            got.append(pcm)

    info = source.start(collect)
    player = play(sink, rate, 1.0)
    player.wait(timeout=10)
    time.sleep(0.3)
    source.stop()
    return info, b"".join(got)


@needs_pulseaudio
def test_the_call_source_records_what_the_default_sink_plays(pulse_server: str):
    info, pcm = record_while_playing(pulse.call(), CALL_SINK, 48000)
    assert info == pulse.SourceInfo(device=f"{CALL_SINK}.monitor", sample_rate=48000)
    assert max(abs(s) for s in array("h", pcm)) > 4000


@needs_pulseaudio
def test_the_mic_source_records_the_default_source_at_its_rate(pulse_server: str):
    info, pcm = record_while_playing(pulse.mic(), ROOM_SINK, 44100)
    assert info == pulse.SourceInfo(device=MIC_SOURCE, sample_rate=44100)
    assert max(abs(s) for s in array("h", pcm)) > 4000


@needs_pulseaudio
def test_a_missing_named_mic_records_the_default_one(pulse_server: str):
    info, _ = record_while_playing(pulse.mic("USB Mic"), ROOM_SINK, 44100)
    assert info.device == MIC_SOURCE
    assert info.warning == f"No mic USB Mic. Recording {MIC_SOURCE}."


@needs_pulseaudio
def test_the_real_server_lists_mics_and_passes_the_checks(pulse_server: str):
    assert pulse.input_devices() == [MIC_SOURCE]
    assert pulse.speakers_on() is False
    assert pulse.monitor_checks() == [Check("Call audio", "ok", f"{CALL_SINK}.monitor")]
    player = play(ROOM_SINK, 44100, 2.0)
    found = pulse.mic_checks()
    player.wait(timeout=10)
    assert [check.status for check in found] == ["ok", "ok"]
    assert found[1] == Check("Microphone", "ok", MIC_SOURCE)


@needs_pulseaudio
def test_a_source_that_is_gone_does_not_start(pulse_server: str):
    source = pulse.ParecSource(lambda: ("gone", None))
    with pytest.raises(RuntimeError, match="no PulseAudio source gone"):
        source.start(lambda pcm: None)


@needs_pulseaudio
def test_a_quiet_null_sink_mic_is_silent(pulse_server: str):
    assert not pulse.has_sound(MIC_SOURCE, seconds=0.5)


def test_a_linux_profile_lists_mics_and_finds_speakers_with_pactl(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "config_profile", lambda: dataclasses.replace(platform.LINUX, supported=True))
    monkeypatch.setattr(pulse, "input_devices", lambda: ["alsa_input.usb-Rode_NT-USB.analog-stereo"])
    monkeypatch.setattr(pulse, "speakers_on", lambda: True)
    assert base.input_devices() == ["alsa_input.usb-Rode_NT-USB.analog-stereo"]
    assert base.speakers_on() is True
