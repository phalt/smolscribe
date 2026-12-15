"""Measures smolscribe's memory, stage by stage, on audio from a session you already have. Mac only.

    uv run python spikes/memory.py               # newest session, first 10 minutes
    uv run python spikes/memory.py --fix         # the same, with the proposed MLX cache fix
    uv run python spikes/memory.py PATH --minutes 5

It runs the live window engine (D24) on a worker thread, as a recording does, then the wrap-up transcription.
`footprint` is the number that Activity Monitor shows. `mlx cache` is memory that MLX keeps after use.
"""

import argparse
import ctypes
import gc
import os
import sys
import threading
import time
from pathlib import Path

import mlx.core as mx

from smolscribe import config
from smolscribe.asr.audio import load_16k
from smolscribe.asr.base import SAMPLE_RATE, open_transcriber
from smolscribe.asr.live import LiveChannel
from smolscribe.process.pipeline import channel_wavs
from smolscribe.store.session import Session, list_sessions

CACHE_LIMIT = 256 * 2**20


def footprint() -> int:
    """ri_phys_footprint of rusage_info_v2: 16 bytes of uuid, then uint64 fields, footprint is the 8th."""
    if sys.platform != "darwin":  # resident size, for a dry run
        return int(Path("/proc/self/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    buffer = (ctypes.c_uint64 * 32)()
    libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib")  # in the dyld cache, not on disk, but dlopen finds it
    if libc.proc_pid_rusage(os.getpid(), 2, ctypes.byref(buffer)) != 0:
        return 0
    return buffer[2 + 7]


def report(stage: str) -> None:
    gb = 1e9
    print(
        f"{stage:<30} footprint {footprint() / gb:6.2f} GB   mlx active {mx.get_active_memory() / gb:5.2f}"
        f"   cache {mx.get_cache_memory() / gb:5.2f}   peak {mx.get_peak_memory() / gb:5.2f}",
        flush=True,
    )


def tidy(fix: bool) -> None:
    gc.collect()
    if fix:
        mx.clear_cache()


def live(audio: dict[str, object], settings: config.Config, fix: bool) -> None:
    """The live engine: one model on a worker thread, a pass per channel every `chunk_s` of audio."""
    chunk = round(settings.live.chunk_s * SAMPLE_RATE)

    def run() -> None:
        model = open_transcriber(settings.asr.backend, settings.asr.model)
        mx.eval(model._parakeet.parameters())  # weights load lazily, so make them real before the report
        tidy(fix)
        report("live model loaded")
        channels = {name: LiveChannel(name, settings.live.window_s, 0.0) for name in audio}
        started, passes = time.perf_counter(), 0
        longest = max(len(samples) for samples in audio.values())
        for start in range(0, longest, chunk):
            for name, samples in audio.items():
                part = samples[start : start + chunk]
                if len(part):
                    channels[name].add(part, model)
                    passes += 1
                    if fix:
                        mx.clear_cache()
        seconds = time.perf_counter() - started
        report(f"live, {passes} passes")
        budget = chunk / SAMPLE_RATE / len(audio) * 1000
        print(f"  {seconds / max(passes, 1) * 1000:.0f} ms per pass, budget {budget:.0f} ms")
        del model

    worker = threading.Thread(target=run, name="live")
    worker.start()
    worker.join()
    tidy(fix)
    report("live model dropped")


def wrap_up(audio: dict[str, object], settings: config.Config, fix: bool) -> None:
    mx.reset_peak_memory()
    model = open_transcriber(settings.asr.backend, settings.asr.model)
    for name, samples in audio.items():
        started = time.perf_counter()
        model.transcribe(samples)
        report(f"process {name}")
        print(f"  {time.perf_counter() - started:.1f} s")
        tidy(fix)
    del model
    tidy(fix)
    report("wrap-up model dropped")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("session", nargs="?", type=Path, help="a session folder, default the newest")
    parser.add_argument("--minutes", type=float, default=10.0, help="audio to use from each channel")
    parser.add_argument("--fix", action="store_true", help=f"cache limit {CACHE_LIMIT >> 20} MB and clear_cache")
    args = parser.parse_args()

    settings = config.load()
    path = args.session or list_sessions(settings.general.sessions_path)[-1].path
    session = Session.open(path)
    keep = round(args.minutes * 60 * SAMPLE_RATE)
    audio = {name: load_16k(wav)[:keep].copy() for name, wav in channel_wavs(session).items()}
    seconds = max(len(samples) for samples in audio.values()) / SAMPLE_RATE
    print(f"{path.name}: {', '.join(audio)}, {seconds / 60:.1f} min each, fix {'on' if args.fix else 'off'}")
    if args.fix:
        mx.set_cache_limit(CACHE_LIMIT)
    report("start")
    live(audio, settings, args.fix)
    wrap_up(audio, settings, args.fix)


if __name__ == "__main__":
    main()
