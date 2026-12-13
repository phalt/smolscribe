from collections.abc import Buffer

import sounddevice as sd

from smolscribe.capture.base import FrameSink, SourceInfo


class SoundDeviceMic:
    def __init__(self) -> None:
        self._stream: sd.RawInputStream | None = None

    def start(self, sink: FrameSink) -> SourceInfo:
        device = sd.query_devices(kind="input")
        rate = int(device["default_samplerate"])

        def on_audio(indata: Buffer, frames: int, time: object, status: sd.CallbackFlags) -> None:
            sink(bytes(indata))

        self._stream = sd.RawInputStream(samplerate=rate, channels=1, dtype="int16", callback=on_audio)
        self._stream.start()
        return SourceInfo(device=str(device["name"]), sample_rate=rate)

    def stop(self) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
