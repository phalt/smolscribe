import signal
import subprocess
import sys
import time
import wave
from pathlib import Path

from smolscribe.model import Note
from smolscribe.store.session import Session

RUN_S = 2.5


def test_after_kill_9_the_wavs_play_up_to_the_last_second_and_the_events_survive(tmp_path: Path):
    root = Path(__file__).parents[2]
    child = subprocess.Popen(
        [sys.executable, "-m", "tests.capture.crash_child", str(tmp_path)], cwd=root, stdout=subprocess.PIPE, text=True
    )
    assert child.stdout is not None
    path = Path(child.stdout.readline().strip())
    time.sleep(RUN_S)
    child.send_signal(signal.SIGKILL)
    child.wait()

    session = Session.open(path)
    assert session.is_unfinished()
    assert session.read_events() == [Note(t=session.read_events()[0].t, text="before the kill")]
    capture = session.read_meta().capture
    assert capture is not None and capture.mic_offset_s is not None and capture.system_offset_s is not None
    for wav_path in (session.mic_wav, session.system_wav):
        with wave.open(str(wav_path), "rb") as wav:
            seconds = wav.getnframes() / wav.getframerate()
            assert len(wav.readframes(wav.getnframes())) == 2 * wav.getnframes()
        assert RUN_S - 1.5 < seconds <= RUN_S + 0.5
