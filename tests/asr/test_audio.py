from pathlib import Path

import numpy as np
import pytest

from smolscribe.asr.audio import load_16k, read_wav, to_16k, wav_seconds
from smolscribe.capture.wav import WavWriter
from tests.asr.fakes import tone_pcm


def write_wav(path: Path, rate: int, pcm: bytes) -> Path:
    with WavWriter(path, rate) as wav:
        wav.write(pcm)
    return path


def test_read_wav_gives_float_samples_and_the_rate(tmp_path: Path):
    pcm = np.array([0, 16384, -32768, 32767], dtype="<i2").tobytes()
    samples, rate = read_wav(write_wav(tmp_path / "a.wav", 24000, pcm))
    assert rate == 24000
    assert samples.dtype == np.float32
    assert samples.tolist() == [0.0, 0.5, -1.0, 32767 / 32768]


def test_read_wav_refuses_stereo(tmp_path: Path):
    import wave

    path = tmp_path / "stereo.wav"
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\0" * 8)
    with pytest.raises(ValueError, match="mono 16-bit"):
        read_wav(path)


@pytest.mark.parametrize("rate", [16000, 24000, 44100, 48000])
def test_to_16k_keeps_the_duration_and_the_time_of_each_sound(tmp_path: Path, rate: int):
    path = write_wav(tmp_path / "tone.wav", rate, tone_pcm(rate, 3.0, [(1.25, 2.0)]))
    audio = load_16k(path)
    assert audio.dtype == np.float32
    assert abs(len(audio) / 16000 - 3.0) < 1 / 8000
    assert wav_seconds(path) == pytest.approx(3.0)
    loud = np.flatnonzero(np.abs(audio) > 0.1)
    assert loud[0] / 16000 == pytest.approx(1.25, abs=0.002)
    assert loud[-1] / 16000 == pytest.approx(2.0, abs=0.002)


def test_to_16k_keeps_the_pitch_of_a_tone():
    rate = 48000
    t = np.arange(rate) / rate
    audio = to_16k(np.sin(2 * np.pi * 440 * t).astype(np.float32), rate)
    peak_hz = np.argmax(np.abs(np.fft.rfft(audio))) * 16000 / len(audio)
    assert peak_hz == pytest.approx(440, abs=1)


def test_to_16k_works_in_blocks_without_a_seam():
    rate = 48000
    ramp = np.linspace(-1, 1, rate * 130, dtype=np.float32)
    audio = to_16k(ramp, rate)
    assert np.all(np.diff(audio) > 0)
    assert audio[0] == ramp[0]
    assert audio[-1] == pytest.approx(ramp[-3], abs=1e-6)


def test_to_16k_of_nothing_is_nothing():
    assert len(to_16k(np.zeros(0, dtype=np.float32), 48000)) == 0
