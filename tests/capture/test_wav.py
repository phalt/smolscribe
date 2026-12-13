import shutil
import wave
from pathlib import Path

import pytest

from smolscribe.capture.wav import WavWriter


def read(path: Path) -> tuple[int, bytes]:
    with wave.open(str(path), "rb") as wav:
        assert (wav.getnchannels(), wav.getsampwidth()) == (1, 2)
        return wav.getframerate(), wav.readframes(wav.getnframes())


def test_a_closed_file_holds_every_sample(tmp_path: Path):
    path = tmp_path / "mic.wav"
    with WavWriter(path, 24000) as writer:
        writer.write(b"\x01\x00\x02\x00")
        writer.write(b"\x03\x00")
    assert read(path) == (24000, b"\x01\x00\x02\x00\x03\x00")


def test_a_copy_taken_before_close_plays_up_to_the_last_sync(tmp_path: Path):
    path = tmp_path / "mic.wav"
    writer = WavWriter(path, 48000)
    writer.write(b"\x01\x00" * 10)
    writer.sync()
    writer.write(b"\x02\x00" * 5)
    writer._file.flush()
    crashed = tmp_path / "crashed.wav"
    shutil.copy(path, crashed)
    writer.close()

    assert read(crashed) == (48000, b"\x01\x00" * 10)
    assert crashed.stat().st_size == 44 + 30


def test_it_never_replaces_a_file(tmp_path: Path):
    path = tmp_path / "mic.wav"
    path.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        WavWriter(path, 16000)
    assert path.read_bytes() == b"keep"


def test_it_refuses_half_a_sample(tmp_path: Path):
    with WavWriter(tmp_path / "mic.wav", 16000) as writer, pytest.raises(ValueError, match="whole 16-bit samples"):
        writer.write(b"\x01")
