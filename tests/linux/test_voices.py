from pathlib import Path

import numpy as np

from smolscribe.asr.audio import load_16k, to_16k
from smolscribe.asr.base import SAMPLE_RATE
from smolscribe.asr.voices import VoiceSplitter

VOICE = Path(__file__).parent / "audio" / "voice.wav"


def test_two_voices_on_one_channel_get_two_numbers():
    first = load_16k(VOICE)
    # The same speech at 1.4 times the speed has a higher voice, which the model hears as another person.
    second = to_16k(first, round(SAMPLE_RATE * 1.4))
    gap = np.zeros(SAMPLE_RATE, dtype=np.float32)
    done: list[float] = []
    parts = VoiceSplitter().split(np.concatenate([gap, first, gap, second, gap, first, gap]), 2, done.append)

    a, b, again = parts
    assert a.voice == again.voice != b.voice
    turns = [(1.0, 6.9), (7.9, 12.1), (13.1, 19.0)]
    for part, (start, end) in zip(parts, turns, strict=True):
        assert start <= part.start < part.end <= end, parts
    assert done[-1] == 1.0
