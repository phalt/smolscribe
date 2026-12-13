# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "catap==0.6.3",
#     "numpy",
#     "sounddevice==0.5.6",
#     "soundfile==0.14.0",
# ]
# ///
"""Build step 1 spike: record the mic and the system audio mix at the same time.

Throwaway. Run on the target Mac with headphones on and a video playing:

    uv run spikes/capture.py --seconds 30

It writes spikes/out/mic.wav, spikes/out/system.wav, and spikes/out/report.json.
The report answers the step 1 questions: does each channel hold sound, what
sample rate does each source give, and how far apart do the first samples land.
"""

import argparse
import json
import platform
import threading
import time
from pathlib import Path

import catap
import numpy as np
import sounddevice as sd
import soundfile as sf

SILENCE_DBFS = -60.0


def record(out: Path, seconds: float) -> dict:
    session_start = time.monotonic()
    first_sample: dict[str, float] = {}
    lock = threading.Lock()

    def mark(channel: str) -> None:
        with lock:
            first_sample.setdefault(channel, time.monotonic() - session_start)

    mic_info = sd.query_devices(kind="input")
    mic_rate = int(mic_info["default_samplerate"])
    mic_file = sf.SoundFile(out / "mic.wav", "w", samplerate=mic_rate, channels=1, subtype="PCM_16")

    def on_mic(indata, frames, time_info, status):
        mark("mic")
        mic_file.write(indata.copy())

    def on_system(buffer: catap.AudioBuffer) -> None:
        mark("system")

    system = catap.record_system_audio(out / "system.wav", mono=True, on_buffer=on_system)
    mic = sd.InputStream(samplerate=mic_rate, channels=1, dtype="int16", callback=on_mic)

    mic.start()
    system.start()
    try:
        time.sleep(seconds)
    finally:
        system.stop()
        mic.stop()
        mic.close()
        mic_file.close()

    return {
        "mic_device": mic_info["name"],
        "first_sample_offset_s": first_sample,
        "system_captured_only_silence": system.captured_only_silence,
        "system_stream_format": str(system.stream_format),
    }


def describe(path: Path) -> dict:
    data, rate = sf.read(path, dtype="float32", always_2d=True)
    mono = data.mean(axis=1)
    rms = float(np.sqrt(np.mean(mono**2))) if mono.size else 0.0
    dbfs = 20 * np.log10(rms) if rms > 0 else float("-inf")
    block = max(rate // 10, 1)
    blocks = mono[: len(mono) // block * block].reshape(-1, block)
    block_dbfs = 20 * np.log10(np.sqrt((blocks**2).mean(axis=1)) + 1e-12)
    return {
        "sample_rate": rate,
        "channels": data.shape[1],
        "duration_s": round(len(mono) / rate, 3),
        "rms_dbfs": round(dbfs, 1),
        "peak": round(float(np.abs(mono).max(initial=0.0)), 4),
        "silent_fraction": round(float((block_dbfs < SILENCE_DBFS).mean()) if len(blocks) else 1.0, 3),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "out")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    print(f"Recording {args.seconds:.0f}s. Talk, and play a video with headphones on.")
    report = {"macos": platform.mac_ver()[0], "machine": platform.machine()}
    report |= record(args.out, args.seconds)
    report["mic"] = describe(args.out / "mic.wav")
    report["system"] = describe(args.out / "system.wav")

    text = json.dumps(report, indent=2, default=str)
    (args.out / "report.json").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
