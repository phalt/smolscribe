import sys
from array import array


def float32_to_int16(data: bytes) -> bytes:
    samples = array("f")
    samples.frombytes(data)
    if sys.byteorder == "big":
        samples.byteswap()
    out = array("h", [int(max(-1.0, min(1.0, s)) * 32767) for s in samples])
    if sys.byteorder == "big":
        out.byteswap()
    return out.tobytes()
