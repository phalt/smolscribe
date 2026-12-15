# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "smolscribe",
#     "psutil==7.2.2",
#     "pyarrow==22.0.0",
#     "soundfile==0.14.0",
# ]
#
# [tool.uv.sources]
# smolscribe = { path = "..", editable = true }
# ///
"""Build step L4 spike: live text on a CPU with `onnx-parakeet` (D24, D52). Linux only.

Throwaway. It runs the real live engine (`process/live.py`) on two channels at real-time pace, with speech from
LibriSpeech (73 clips, 8 minutes), and measures time per pass, CPU use and the delay from speech to final text.

    uv run spikes/live_cpu.py --bench
    uv run spikes/live_cpu.py --mode both
    uv run spikes/live_cpu.py --mode talk --threads 2 --chunk 3 --window 12 --minutes 3

`--bench` times one pass on a full window at 1, 2, 4 and all threads. `--threads` is the app's value by default.
`talk` is a call: one channel speaks at a time. `both` is the worst case: both channels speak all the time. The
first run downloads the model (2.5 GB) and the clips (9 MB). Each run prints one JSON report and appends it to
spikes/out/live_cpu.jsonl.
"""

import argparse
import io
import json
import os
import platform
import re
import time
from pathlib import Path

import numpy as np
import psutil
import pyarrow.parquet as pq
import soundfile as sf
from huggingface_hub import hf_hub_download, snapshot_download

from smolscribe.asr.base import SAMPLE_RATE, Segment
from smolscribe.asr.catalog import model_files
from smolscribe.asr.onnx import MODEL, THREADS, OnnxParakeetTranscriber
from smolscribe.process.live import ChannelFeed, LiveEngine

CAPTURE_RATE = 48000
BLOCK_S = 0.1
GAP_S = 0.8
OUT = Path(__file__).parent / "out" / "live_cpu.jsonl"


def clips() -> list[tuple[np.ndarray, str]]:
    path = hf_hub_download(
        "hf-internal-testing/librispeech_asr_dummy", "clean/validation-00000-of-00001.parquet", repo_type="dataset"
    )
    found = []
    for row in pq.read_table(path).to_pylist():
        audio, rate = sf.read(io.BytesIO(row["audio"]["bytes"]), dtype="float32")
        assert rate == SAMPLE_RATE
        found.append((audio, row["text"]))
    return found


def tracks(mode: str, seconds: float) -> tuple[dict[str, np.ndarray], dict[str, list[str]]]:
    size = int(seconds * SAMPLE_RATE)
    audio = {"mic": np.zeros(size, np.float32), "system": np.zeros(size, np.float32)}
    text: dict[str, list[str]] = {"mic": [], "system": []}
    gap = int(GAP_S * SAMPLE_RATE)
    at = {"mic": gap, "system": gap}
    for i, (clip, words) in enumerate(clips() * 3):
        channel = ("mic", "system")[i % 2]
        if mode == "talk":
            at[channel] = max(at.values())
        if at[channel] + len(clip) > size:
            if all(a + len(clip) > size for a in at.values()):
                break
            continue
        audio[channel][at[channel] : at[channel] + len(clip)] = clip
        text[channel] += words.split()
        at[channel] += len(clip) + gap
    return audio, text


def to_capture(audio: np.ndarray) -> bytes:
    times = np.arange(int(len(audio) * CAPTURE_RATE / SAMPLE_RATE)) / CAPTURE_RATE
    up = np.interp(times, np.arange(len(audio)) / SAMPLE_RATE, audio)
    return (np.clip(up, -1, 1) * 32767).astype("<i2").tobytes()


class Timed:
    def __init__(self, backend: OnnxParakeetTranscriber) -> None:
        self.backend = backend
        self.passes: list[float] = []

    def tokens(self, audio: np.ndarray) -> list[Segment]:
        start = time.perf_counter()
        found = self.backend.tokens(audio)
        self.passes.append(time.perf_counter() - start)
        return found


class Log:
    def __init__(self, clock) -> None:
        self.clock = clock
        self.lines: list[tuple[str, float, str]] = []

    def append(self, line) -> None:
        self.lines.append((line.channel, self.clock() - line.end, line.text))

    def close(self) -> None:
        pass


def spread(values: list[float]) -> dict:
    if not values:
        return {}
    v = np.array(values)
    return {k: round(float(np.percentile(v, p)), 3) for k, p in (("p50", 50), ("p90", 90), ("max", 100))}


def words(text: str) -> list[str]:
    return re.sub(r"[^a-z' ]", " ", text.lower()).split()


def wer(reference: list[str], hypothesis: list[str]) -> float:
    ref = [w.lower() for w in reference]
    row = list(range(len(hypothesis) + 1))
    for i, r in enumerate(ref, 1):
        prev, row[0] = row[0], i
        for j, h in enumerate(hypothesis, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (r != h))
    return round(row[-1] / max(1, len(ref)), 3)


def bench(threads: list[int], window: float) -> None:
    audio = np.concatenate([clip for clip, _ in clips()])[: int(window * SAMPLE_RATE)]
    for n in threads:
        backend = OnnxParakeetTranscriber(MODEL, threads=n)
        backend.tokens(audio)
        times = []
        for _ in range(5):
            start = time.perf_counter()
            backend.tokens(audio)
            times.append(time.perf_counter() - start)
        report({"bench": True, "threads": n, "window_s": window, "pass_s": spread(times)})


def run(args: argparse.Namespace) -> None:
    seconds = args.minutes * 60
    audio, reference = tracks(args.mode, seconds)
    pcm = {channel: to_capture(samples) for channel, samples in audio.items()}
    feeds = {channel: ChannelFeed() for channel in pcm}
    t0 = time.monotonic()

    def clock() -> float:
        return time.monotonic() - t0

    timed = Timed(OnnxParakeetTranscriber(MODEL, threads=args.threads))
    log = Log(clock)
    engine = LiveEngine(feeds, lambda: timed, lambda: log, chunk_s=args.chunk, window_s=args.window)
    for feed in feeds.values():
        feed.begin(CAPTURE_RATE)
    engine.start()
    while engine.state.state == "loading":
        time.sleep(0.01)
    t0 = time.monotonic()
    me = psutil.Process()
    me.cpu_percent()
    cpu: list[float] = []
    backlog: list[float] = []
    block = 2 * int(BLOCK_S * CAPTURE_RATE)
    blocks = len(pcm["mic"]) // block
    for i in range(blocks):
        while clock() < (i + 1) * BLOCK_S:
            time.sleep(0.005)
        for channel, feed in feeds.items():
            feed.push(clock(), pcm[channel][i * block : (i + 1) * block])
        if i % 5 == 4:
            cpu.append(me.cpu_percent() / psutil.cpu_count())
            backlog.append(max(f._size for f in feeds.values()) / 2 / CAPTURE_RATE)
    stopped = clock()
    engine.stop()
    found = {c: [w for ch, _, text in log.lines if ch == c for w in words(text)] for c in feeds}
    report(
        {
            "mode": args.mode,
            "threads": args.threads,
            "chunk_s": args.chunk,
            "window_s": args.window,
            "seconds": seconds,
            "passes": len(timed.passes),
            "pass_s": spread(timed.passes),
            "busy": round(sum(timed.passes) / stopped, 3),
            "cpu_percent": spread(cpu),
            "backlog_s": spread(backlog),
            "finish_s": round(clock() - stopped, 2),
            "delay_s": spread([d for _, d, _ in log.lines]),
            "wer": {c: wer(reference[c], found[c]) for c in feeds},
            "rss_gb": round(me.memory_info().rss / 1e9, 2),
            "state": engine.state.state,
        }
    )


def report(data: dict) -> None:
    data = {"machine": f"{platform.machine()} {os.cpu_count()} CPU", **data}
    print(json.dumps(data))
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("a") as out:
        out.write(json.dumps(data) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bench", action="store_true")
    parser.add_argument("--mode", choices=("talk", "both"), default="talk")
    parser.add_argument("--threads", type=int, default=THREADS, help="0 is all cores")
    parser.add_argument("--chunk", type=float, default=2.0)
    parser.add_argument("--window", type=float, default=12.0)
    parser.add_argument("--minutes", type=float, default=3.0)
    args = parser.parse_args()
    snapshot_download(MODEL, allow_patterns=list(model_files(MODEL)))
    os.environ["HF_HUB_OFFLINE"] = "1"
    if args.bench:
        bench([1, 2, 4, 0], args.window)
    else:
        run(args)


if __name__ == "__main__":
    main()
