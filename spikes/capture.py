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

Throwaway. Run it twice on the target Mac, with a video playing and you talking:

    uv run spikes/capture.py --seconds 30             # headphones on
    uv run spikes/capture.py --seconds 30 --speakers  # headphones off

Each run writes mic.wav, system.wav, and report.json to spikes/out/headphones/
or spikes/out/speakers/.
The report answers the step 1 questions: does each channel hold sound, what
sample rate does each source give, and how far apart do the first samples land.

The speakers run lets the mic hear the video too, so its `alignment` block
gives the mic-to-system lag at the start and at the end of the recording. The
difference between them is the drift.

If system.wav is silent, grant the terminal app permission in System Settings,
Privacy & Security, Screen & System Audio Recording, under "System Audio
Recording Only". Some terminals do not show a prompt.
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
ALIGN_RATE = 8000
ALIGN_WINDOW_S = 10.0
SILENT_CHANNEL = 0.9
PERMISSION_HINT = (
    "system.wav is silent. Grant your terminal app permission in System Settings, "
    "Privacy & Security, Screen & System Audio Recording, under System Audio Recording Only. "
    "Then quit and reopen the terminal, and run this again."
)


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


def load_mono(path: Path, rate: int) -> np.ndarray:
    data, source_rate = sf.read(path, dtype="float32", always_2d=True)
    mono = data.mean(axis=1)
    n = int(len(mono) * rate / source_rate)
    return np.interp(np.linspace(0, len(mono) - 1, n), np.arange(len(mono)), mono)


def lag_ms(mic: np.ndarray, system: np.ndarray, start: int, length: int) -> float:
    """Milliseconds the mic trails the system channel in one window, by cross-correlation."""
    a = mic[start : start + length]
    b = system[start : start + length]
    size = 1 << (2 * length - 1).bit_length()
    corr = np.fft.irfft(np.fft.rfft(a, size) * np.conj(np.fft.rfft(b, size)), size)
    shift = int(np.argmax(np.abs(corr)))
    if shift > size // 2:
        shift -= size
    return round(1000 * shift / ALIGN_RATE, 1)


def alignment(out: Path, report: dict) -> dict:
    silent = [ch for ch in ("mic", "system") if report[ch]["silent_fraction"] > SILENT_CHANNEL]
    if silent:
        return {"skipped": f"silent channel: {', '.join(silent)}"}
    if report["mode"] != "speakers":
        return {"skipped": "needs the --speakers run, so the mic hears the system audio"}
    mic = load_mono(out / "mic.wav", ALIGN_RATE)
    system = load_mono(out / "system.wav", ALIGN_RATE)
    total = min(len(mic), len(system))
    window = int(ALIGN_WINDOW_S * ALIGN_RATE)
    if total < 2 * window:
        return {"skipped": f"needs at least {2 * ALIGN_WINDOW_S:.0f}s of audio"}
    start = lag_ms(mic, system, 0, window)
    end = lag_ms(mic, system, total - window, window)
    span_s = (total - window) / ALIGN_RATE
    return {"lag_start_ms": start, "lag_end_ms": end, "drift_ms": round(end - start, 1), "drift_span_s": span_s}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--speakers", action="store_true", help="Play the video through speakers, not headphones.")
    args = parser.parse_args()
    mode = "speakers" if args.speakers else "headphones"
    out = Path(__file__).parent / "out" / mode
    out.mkdir(parents=True, exist_ok=True)

    print(f"Recording {args.seconds:.0f}s. Talk, and play a video through your {mode}.")
    report: dict = {"mode": mode, "macos": platform.mac_ver()[0], "machine": platform.machine()}
    report |= record(out, args.seconds)
    report["mic"] = describe(out / "mic.wav")
    report["system"] = describe(out / "system.wav")
    report["alignment"] = alignment(out, report)

    text = json.dumps(report, indent=2, default=str)
    (out / "report.json").write_text(text + "\n")
    print(text)
    if report["system_captured_only_silence"]:
        print(f"\nWARNING: {PERMISSION_HINT}")
    elif report["system"]["silent_fraction"] > SILENT_CHANNEL:
        print("\nNote: system.wav is mostly quiet. That is fine if little audio played.")
    elif mode == "headphones":
        print("\nNext: take your headphones off and run again with --speakers.")


if __name__ == "__main__":
    main()
