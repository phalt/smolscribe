import os
import shutil
import subprocess
import time
from collections.abc import Iterator

import pytest

CALL_SINK = "call"
ROOM_SINK = "room"
MIC_SOURCE = "mic"
HAS_PULSEAUDIO = all(shutil.which(tool) for tool in ("pulseaudio", "pactl", "parec", "pacat"))
needs_pulseaudio = pytest.mark.skipif(not HAS_PULSEAUDIO, reason="needs pulseaudio and pulseaudio-utils")


@pytest.fixture(scope="session")
def pulse_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """A private PulseAudio server with null sinks, so the tests never touch the desktop's own audio."""
    folder = tmp_path_factory.mktemp("pulse")
    socket = folder / "native"
    server = subprocess.Popen(
        [
            "pulseaudio", "-n", "--daemonize=no", "--exit-idle-time=-1", "--disable-shm=yes",
            "-L", f"module-native-protocol-unix socket={socket} auth-anonymous=1",
            "-L", f"module-null-sink sink_name={CALL_SINK} rate=48000",
            "-L", f"module-null-sink sink_name={ROOM_SINK} rate=44100",
            "-L", f"module-remap-source master={ROOM_SINK}.monitor source_name={MIC_SOURCE}",
        ],
        env=os.environ | {"PULSE_RUNTIME_PATH": str(folder)},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )  # fmt: skip
    old = os.environ.get("PULSE_SERVER")
    os.environ["PULSE_SERVER"] = f"unix:{socket}"
    try:
        deadline = time.monotonic() + 10
        while subprocess.run(["pactl", "info"], capture_output=True).returncode != 0:
            if time.monotonic() > deadline or server.poll() is not None:
                pytest.fail("PulseAudio did not start")
            time.sleep(0.1)
        subprocess.run(["pactl", "set-default-sink", CALL_SINK], check=True)
        subprocess.run(["pactl", "set-default-source", MIC_SOURCE], check=True)
        yield os.environ["PULSE_SERVER"]
    finally:
        if old is None:
            del os.environ["PULSE_SERVER"]
        else:
            os.environ["PULSE_SERVER"] = old
        server.terminate()
        server.wait()
