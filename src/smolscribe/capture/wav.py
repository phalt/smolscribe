import os
import struct
from pathlib import Path
from types import TracebackType
from typing import Self

_HEADER = struct.Struct("<4sI4s4sIHHIIHH4sI")
_RIFF_SIZE_AT = 4
_DATA_SIZE_AT = _HEADER.size - 4
_PCM = 1
_CHANNELS = 1
_SAMPLE_BYTES = 2


class WavWriter:
    """Mono 16-bit PCM. After a crash the file plays up to the last `sync` (D20)."""

    def __init__(self, path: Path, sample_rate: int) -> None:
        self._file = path.open("xb")
        self._data_bytes = 0
        block = _CHANNELS * _SAMPLE_BYTES
        self._file.write(
            _HEADER.pack(
                b"RIFF", _HEADER.size - 8, b"WAVE", b"fmt ", 16, _PCM, _CHANNELS,
                sample_rate, sample_rate * block, block, _SAMPLE_BYTES * 8, b"data", 0,
            )
        )  # fmt: skip

    def write(self, pcm: bytes) -> None:
        if len(pcm) % _SAMPLE_BYTES:
            raise ValueError(f"PCM data must be whole 16-bit samples, got {len(pcm)} bytes")
        self._file.write(pcm)
        self._data_bytes += len(pcm)

    def sync(self) -> None:
        self._file.flush()
        fd = self._file.fileno()
        os.pwrite(fd, struct.pack("<I", _HEADER.size - 8 + self._data_bytes), _RIFF_SIZE_AT)
        os.pwrite(fd, struct.pack("<I", self._data_bytes), _DATA_SIZE_AT)
        os.fsync(fd)

    def close(self) -> None:
        if self._file.closed:
            return
        self.sync()
        self._file.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, traceback: TracebackType | None
    ) -> None:
        self.close()
