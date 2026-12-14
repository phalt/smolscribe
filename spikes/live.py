# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "catap==0.6.3 ; sys_platform == 'darwin'",
#     "numpy",
#     "parakeet-mlx==0.8.1",
#     "psutil==7.2.2",
#     "sounddevice==0.5.6",
#     "soundfile==0.14.0",
# ]
# ///
"""Build step P8a spike: live transcript of the mic and the system audio with parakeet-mlx streaming (D24).

Throwaway. Run it on the target Mac during a real or test call, once per engine:

    uv run spikes/live.py --engine shared --minutes 5
    uv run spikes/live.py --engine copies --minutes 5

`shared` is one worker thread with one model. It switches the model to local attention once and feeds both
channels in turn. `copies` is one worker thread and one model per channel. Each run writes mic.wav, system.wav,
live.jsonl, batch-<channel>.txt and report.json to spikes/out/live/<engine>/, and prints each final line.

Replay a recording at real-time pace, to try other settings without a call:

    uv run spikes/live.py --engine shared --replay spikes/out/live/shared --right 8

`uv run spikes/check_live.py` checks the logic in live_core.py with a fake model. It needs no Mac.
"""

import argparse
import json
import os
import platform
import re
import subprocess
import threading
import time
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import psutil
import soundfile as sf
from live_core import HOP, RATE, Agreement, Feed, Output, resample, spread, word_error_rate, words, worker

MODEL = "mlx-community/parakeet-tdt-0.6b-v3"
# Load the cached model with no network call. huggingface_hub reads this when parakeet_mlx first imports it.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
CHANNELS = ("mic", "system")
BATCH_CHUNK_S = 120.0
BATCH_OVERLAP_S = 15.0
DELAY_LIMIT_S = 5.0


_window = threading.local()


class WindowedStream:
    """A StreamingParakeet that normalizes each chunk's mel over the last --norm-window seconds of audio.

    parakeet's get_logmel normalizes each mel band over its own input (per_feature), and add_audio passes it one
    chunk. So each chunk gets its own scale. This feeds the chunk with its history, and keeps the chunk's frames.
    """

    def __init__(self, stream, window_s: float) -> None:
        self.stream, self.size = stream, round(window_s * RATE)
        self.history = np.zeros(0, dtype=np.float32)

    def __getattr__(self, name: str):
        return getattr(self.stream, name)

    def add_audio(self, audio) -> None:
        _window.history = self.history
        try:
            self.stream.add_audio(audio)
        finally:
            _window.history = None
        self.history = np.concatenate([self.history, np.asarray(audio, dtype=np.float32)])[-self.size :]


def windowed_logmel(original):
    import mlx.core as mx

    def get_logmel(x, config):
        history = getattr(_window, "history", None)
        if history is None:
            return original(x, config)
        mel = original(mx.concatenate([mx.array(history, dtype=x.dtype), x]) if len(history) else x, config)
        return mel[:, -(x.shape[0] // HOP) :, :]

    return get_logmel


def parakeet_streams(names, args):
    import mlx.core as mx
    import parakeet_mlx.parakeet
    from parakeet_mlx import from_pretrained
    from parakeet_mlx.audio import get_logmel

    model = from_pretrained(MODEL)
    context = (args.left, args.right)
    # One attention switch for all streams on this model. keep_original_attention stops each stream's
    # __enter__ and __exit__ from switching it again (parakeet_mlx 0.8.1 StreamingParakeet).
    model.encoder.set_attention_model("rel_pos_local_attn", context)
    streams = {n: model.transcribe_stream(context, args.depth, keep_original_attention=True) for n in names}
    chunk = mx.zeros(round(RATE * args.chunk), dtype=mx.float32)
    frames_per_chunk = get_logmel(chunk, model.preprocessor_config).shape[1]
    if args.norm_window:
        # add_audio looks up get_logmel in parakeet_mlx.parakeet at call time. The patch acts only while a
        # WindowedStream sets this thread's history, so other callers get the original.
        parakeet_mlx.parakeet.get_logmel = windowed_logmel(get_logmel)
        streams = {n: WindowedStream(stream, args.norm_window) for n, stream in streams.items()}
        frames_per_chunk = chunk.shape[0] // HOP

    def close() -> None:
        model.encoder.set_attention_model("rel_pos")
        mx.clear_cache()

    return streams.__getitem__, frames_per_chunk, lambda a: mx.array(a, dtype=mx.float32), close


class WindowStream:
    """Transcribes the last --window seconds again at each chunk, with full attention, and keeps the tokens
    that two passes in a row agree on. It needs no attention switch, so the model stays as batch uses it.
    """

    absolute = True
    mel_buffer = None

    def __init__(self, transcribe: Callable[[np.ndarray], list], window_s: float) -> None:
        self.transcribe, self.size = transcribe, round(window_s * RATE)
        self.audio = np.zeros(0, dtype=np.float32)
        self.total = 0
        self.agreement = Agreement()
        self.finalized_tokens: list[SimpleNamespace] = []

    def add_audio(self, audio: np.ndarray) -> None:
        self.audio = np.concatenate([self.audio, audio])[-self.size :]
        self.total += len(audio)
        offset = (self.total - len(self.audio)) / RATE
        passed = [(offset + t.start, offset + t.end, t.text) for t in self.transcribe(self.audio)]
        self._keep(self.agreement.update(passed))

    def flush(self) -> None:
        self._keep(self.agreement.flush())

    def _keep(self, tokens: list) -> None:
        self.finalized_tokens += [SimpleNamespace(start=start, end=end, text=text) for start, end, text in tokens]


def window_streams(names, args):
    import mlx.core as mx
    from parakeet_mlx import from_pretrained
    from parakeet_mlx.audio import get_logmel

    model = from_pretrained(MODEL)

    def transcribe(audio: np.ndarray) -> list:
        return model.generate(get_logmel(mx.array(audio, dtype=mx.float32), model.preprocessor_config))[0].tokens

    streams = {n: WindowStream(transcribe, args.window) for n in names}
    return streams.__getitem__, round(args.chunk * RATE) // HOP, lambda a: a, mx.clear_cache


class LiveSources:
    """The mic through sounddevice and the output mix through a catap Core Audio tap, as in spikes/capture.py."""

    def __init__(self, feeds: dict[str, Feed], out: Path, clock: Callable[[], float]) -> None:
        self.feeds, self.out, self.clock = feeds, out, clock
        self.info: dict = {"mic_overflows": 0}
        self._system_wav: sf.SoundFile | None = None

    def start(self) -> None:
        import catap
        import sounddevice as sd

        device = sd.query_devices(kind="input")
        rate = int(device["default_samplerate"])
        self.info |= {"mic_device": device["name"], "mic_rate": rate}
        self._mic_wav = sf.SoundFile(self.out / "mic.wav", "w", samplerate=rate, channels=1, subtype="PCM_16")

        def on_mic(indata, frames, time_info, status) -> None:
            self.info["mic_overflows"] += bool(status.input_overflow)
            samples = indata[:, 0].copy()
            self._mic_wav.write(samples)
            self.feeds["mic"].push(samples, rate, self.clock())

        def on_system(buffer: catap.AudioBuffer) -> None:
            fmt = buffer.format
            if fmt.is_float:
                samples = np.frombuffer(buffer.data, dtype=np.float32).copy()
            else:
                samples = np.frombuffer(buffer.data, dtype=np.int16).astype(np.float32) / 32768
            system_rate = int(fmt.sample_rate)
            if self._system_wav is None:
                path = self.out / "system.wav"
                self._system_wav = sf.SoundFile(path, "w", samplerate=system_rate, channels=1, subtype="PCM_16")
            self._system_wav.write(samples)
            self.feeds["system"].push(samples, system_rate, self.clock())

        self._tap = catap.record_system_audio(mono=True, on_buffer=on_system)
        self._mic = sd.InputStream(samplerate=rate, channels=1, dtype="float32", callback=on_mic)
        self._mic.start()
        self._tap.start()

    def stop(self) -> None:
        self._tap.stop()
        self._mic.stop()
        self._mic.close()
        self._mic_wav.close()
        if self._system_wav is not None:
            self._system_wav.close()
        self.info["system_captured_only_silence"] = self._tap.captured_only_silence


def load_mono(path: Path) -> tuple[np.ndarray, int]:
    data, rate = sf.read(path, dtype="float32", always_2d=True)
    return data.mean(axis=1), rate


def replay(folder: Path, feeds: dict[str, Feed], clock: Callable[[], float], stop: threading.Event, fast: bool) -> None:
    """Push the recording into the feeds in 0.1 s blocks, at real-time pace unless fast."""
    audio = {name: load_mono(folder / f"{name}.wav") for name in CHANNELS}
    started = clock()
    for k in range(int(10 * max(len(a) / rate for a, rate in audio.values()))):
        if stop.is_set():
            return
        if not fast:
            time.sleep(max(0.0, started + k / 10 - clock()))
        for name, (samples, rate) in audio.items():
            block = samples[k * rate // 10 : (k + 1) * rate // 10]
            if len(block):
                feeds[name].push(block, rate, clock())
    stop.set()


def gpu_percent() -> float | None:
    """Apple Silicon GPU use from ioreg. Needs no sudo, unlike powermetrics."""
    try:
        command = ["ioreg", "-r", "-d", "1", "-w", "0", "-c", "IOAccelerator"]
        text = subprocess.run(command, capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(r'"Device Utilization %"\s*=\s*(\d+)', text)
    return float(match[1]) if match else None


def sample_usage(stop: threading.Event, usage: dict[str, list[float]]) -> None:
    process = psutil.Process()
    process.cpu_percent(None)
    psutil.cpu_percent(None)
    while not stop.wait(1.0):
        usage["process_cpu_pct"].append(process.cpu_percent(None))
        usage["system_cpu_pct"].append(psutil.cpu_percent(None))
        usage["rss_mb"].append(process.memory_info().rss / 2**20)
        gpu = gpu_percent()
        if gpu is not None:
            usage["gpu_pct"].append(gpu)


def batch_text(path: Path) -> str:
    """The batch transcript of one WAV, with parakeet's own chunk loop and merge, without ffmpeg."""
    import mlx.core as mx
    from parakeet_mlx import from_pretrained
    from parakeet_mlx.alignment import merge_longest_common_subsequence, merge_longest_contiguous
    from parakeet_mlx.audio import get_logmel

    model = from_pretrained(MODEL)
    samples, rate = load_mono(path)
    audio = resample(samples, rate, int(len(samples) * RATE / rate))
    size, step = int(BATCH_CHUNK_S * RATE), int((BATCH_CHUNK_S - BATCH_OVERLAP_S) * RATE)
    tokens: list = []
    for start in range(0, len(audio), step):
        chunk = audio[start : start + size]
        if len(chunk) < HOP:
            break
        result = model.generate(get_logmel(mx.array(chunk, dtype=mx.float32), model.preprocessor_config))[0]
        for token in result.tokens:
            token.start += start / RATE
            token.end = token.start + token.duration
        if not tokens:
            tokens = result.tokens
        else:
            try:
                tokens = merge_longest_contiguous(tokens, result.tokens, overlap_duration=BATCH_OVERLAP_S)
            except RuntimeError:
                tokens = merge_longest_common_subsequence(tokens, result.tokens, overlap_duration=BATCH_OVERLAP_S)
        if start + size >= len(audio):
            break
    return "".join(token.text for token in tokens).strip()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=["shared", "copies", "window"], required=True)
    parser.add_argument("--minutes", type=float, default=10.0)
    parser.add_argument("--chunk", type=float, default=1.0, help="Seconds of audio per add_audio call.")
    parser.add_argument("--left", type=int, default=256, help="Left attention context, in encoder frames (80 ms).")
    parser.add_argument("--right", type=int, default=16, help="Right attention context, in encoder frames.")
    parser.add_argument("--depth", type=int, default=1)
    parser.add_argument("--norm-window", type=float, default=0.0, help="Normalize the mel over this many seconds.")
    parser.add_argument("--window", type=float, default=12.0, help="Seconds that --engine window transcribes again.")
    parser.add_argument("--reference", type=Path, help="Text file of what was said on the mic, for a true WER.")
    parser.add_argument("--replay", type=Path, help="Folder with mic.wav and system.wav from an earlier run.")
    parser.add_argument(
        "--fast", action="store_true", help="Replay with no pacing. Word errors stay valid, delays do not."
    )
    parser.add_argument("--no-batch", action="store_true", help="Skip the batch transcript comparison.")
    args = parser.parse_args()
    if round(args.chunk * RATE) % HOP:
        parser.error(f"--chunk must be a multiple of {HOP / RATE} s, or add_audio drops the rest")
    if args.engine == "window" and args.window < 3 * args.chunk:
        parser.error("--window must be at least 3 chunks, so two passes see each word")
    if args.reference and not args.reference.is_file():
        parser.error(f"no reference file at {args.reference}. Paste the text you read into it first.")
    if args.fast and not args.replay:
        parser.error("--fast needs --replay")
    settings = f"c{args.chunk:g}-l{args.left}-r{args.right}-d{args.depth}-n{args.norm_window:g}-w{args.window:g}"
    name = f"{args.engine}-replay-{settings}" if args.replay else args.engine
    out = Path(__file__).parent / "out" / "live" / name
    out.mkdir(parents=True, exist_ok=True)
    wavs = args.replay or out

    idle_gpu = [gpu for gpu in (gpu_percent() for _ in range(3)) if gpu is not None]
    origin = time.monotonic()

    def clock() -> float:
        return time.monotonic() - origin

    feeds = {channel: Feed(args.chunk) for channel in CHANNELS}
    output = Output(out / "live.jsonl")
    stop, results, errors = threading.Event(), {}, []
    groups = [(channel,) for channel in CHANNELS] if args.engine == "copies" else [CHANNELS]
    open_stream = window_streams if args.engine == "window" else parakeet_streams
    threads, readies = [], []
    print(f"Loading {len(groups)} model(s)...")
    for group in groups:
        ready = threading.Event()
        worker_args = (group, feeds, open_stream, args, clock, ready, stop, output, results, errors)
        threads.append(threading.Thread(target=worker, args=worker_args, daemon=True))
        readies.append(ready)
        threads[-1].start()
    for ready in readies:
        ready.wait()
    report: dict = {"engine": args.engine, "context_size": [args.left, args.right], "depth": args.depth}
    report |= {
        "chunk_s": args.chunk,
        "norm_window_s": args.norm_window,
        "window_s": args.window,
        "replay": str(args.replay) if args.replay else None,
    }
    report |= {"macos": platform.mac_ver()[0], "machine": platform.machine(), "mlx": version("mlx")}
    report["model_load_s"] = round(clock(), 1)
    report["fast"] = args.fast

    usage: dict[str, list[float]] = {"process_cpu_pct": [], "system_cpu_pct": [], "rss_mb": [], "gpu_pct": []}
    sampler = threading.Thread(target=sample_usage, args=(stop, usage), daemon=True)
    sources = LiveSources(feeds, out, clock)
    if args.replay:
        threading.Thread(target=replay, args=(args.replay, feeds, clock, stop, args.fast), daemon=True).start()
    elif not errors:
        sources.start()
        print(f"Recording {args.minutes:g} min. Talk, and let the others in the call talk. Ctrl-C stops early.")
    sampler.start()
    try:
        stop.wait(args.minutes * 60)
    except KeyboardInterrupt:
        pass
    if not args.replay and not errors:
        sources.stop()
    stop.set()
    for thread in threads:
        thread.join()
    output.close()

    import mlx.core as mx

    report["usage"] = {key: spread(values) for key, values in usage.items()} | {
        "mlx_peak_mb": round(mx.get_peak_memory() / 2**20),
        "idle_gpu_pct": spread(idle_gpu),
    }
    report |= sources.info
    report["channels"] = {}
    for channel in CHANNELS:
        live = " ".join(line.text for line in output.lines if line.channel == channel)
        entry = results.get(channel, {}) | {"max_backlog_s": round(feeds[channel].max_backlog_s, 2)}
        entry["live_words"] = len(words(live))
        if not args.no_batch and (wavs / f"{channel}.wav").is_file() and not errors:
            saved = wavs / f"batch-{channel}.txt"
            # A replay reuses the batch transcript of its recording. It is the same audio, and the batch is slow.
            batch = (
                saved.read_text().strip() if args.replay and saved.is_file() else batch_text(wavs / f"{channel}.wav")
            )
            (out / f"batch-{channel}.txt").write_text(batch + "\n")
            entry["batch_words"] = len(words(batch))
            entry["wer_live_vs_batch"] = word_error_rate(words(batch), words(live))
            if channel == "mic" and args.reference:
                truth = words(args.reference.read_text())
                entry["wer_live_vs_reference"] = word_error_rate(truth, words(live))
                entry["wer_batch_vs_reference"] = word_error_rate(truth, words(batch))
        report["channels"][channel] = entry
    report["errors"] = errors

    text = json.dumps(report, indent=2, default=str)
    (out / "report.json").write_text(text + "\n")
    print(text)
    print(f"\nFiles are in {out}. Paste report.json, and say if the call stuttered.")
    for channel, entry in report["channels"].items():
        delay = entry.get("final_delay_s", {})
        print(
            f"SUMMARY {args.engine} {settings} {channel}: wer={entry.get('wer_live_vs_batch')} "
            f"p50={delay.get('p50')} p90={delay.get('p90')} rtf={entry.get('rtf')} "
            f"ref_live={entry.get('wer_live_vs_reference')} ref_batch={entry.get('wer_batch_vs_reference')}"
        )
    if report.get("system_captured_only_silence"):
        print("Note: the tap gave only zeros. That is normal if nothing played. Else check the terminal's")
        print("System Audio Recording permission in System Settings, Privacy & Security.")
    slow = [c for c, e in report["channels"].items() if e.get("final_delay_s", {}).get("p90", 0) > DELAY_LIMIT_S]
    if slow:
        print(f"WARNING: the p90 delay is over {DELAY_LIMIT_S:g} s on {', '.join(slow)}.")


if __name__ == "__main__":
    main()
