from array import array

from smolscribe.capture.pcm import float32_to_int16


def test_float32_becomes_int16_and_clips():
    data = array("f", [0.0, 0.5, -0.5, 1.0, -1.0, 2.0, -3.0]).tobytes()
    assert list(array("h", float32_to_int16(data))) == [0, 16383, -16383, 32767, -32767, 32767, -32767]
