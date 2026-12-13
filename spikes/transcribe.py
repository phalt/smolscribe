# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "mlx-whisper==0.4.3",
#     "numpy",
#     "parakeet-mlx==0.8.1",
#     "soundfile==0.14.0",
# ]
# ///
"""Build step 2 spike: compare mlx-whisper and parakeet-mlx on one recording.

Throwaway. Record 5 minutes with spikes/capture.py first, reading the line
"For Kraken we need to ship the Kraken release before Friday." at least twice.
Then run on the target Mac:

    uv run spikes/transcribe.py spikes/out/headphones --times-read 2

The first run downloads both models (several GB). Each backend runs twice per
channel: once plain, and once with the dictionary bias (Whisper initial_prompt,
Parakeet beam search with a word booster). It writes one JSON Lines transcript
per run to <recording>/asr/ and prints a table of wall time, real-time factor,
and "Kraken" hits before and after dictionary replacement.
"""

import argparse
import json
import re
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import soundfile as sf

RATE = 16000
TERMS = ["Kraken"]
REPLACE = {"crack end": "Kraken"}
WHISPER_MODEL = "mlx-community/whisper-large-v3-turbo"
PARAKEET_MODEL = "mlx-community/parakeet-tdt-0.6b-v3"

Segment = tuple[float, float, str]


def load_16k(path: Path) -> np.ndarray:
    data, rate = sf.read(path, dtype="float32", always_2d=True)
    mono = data.mean(axis=1)
    n = int(len(mono) * RATE / rate)
    return np.interp(np.linspace(0, len(mono) - 1, n), np.arange(len(mono)), mono).astype(np.float32)


def whisper_runner(biased: bool) -> Callable[[np.ndarray], list[Segment]]:
    import mlx_whisper

    def run(audio: np.ndarray) -> list[Segment]:
        result = mlx_whisper.transcribe(
            audio,
            path_or_hf_repo=WHISPER_MODEL,
            language="en",
            word_timestamps=True,
            initial_prompt=", ".join(TERMS) + "." if biased else None,
        )
        return [(s["start"], s["end"], s["text"].strip()) for s in result["segments"]]

    return run


def parakeet_runner(biased: bool) -> Callable[[np.ndarray], list[Segment]]:
    import mlx.core as mx
    from parakeet_mlx import Beam, DecodingConfig, Greedy, boost, from_pretrained
    from parakeet_mlx.audio import get_logmel

    model = from_pretrained(PARAKEET_MODEL)
    if biased:
        weights = {term.lower(): 4.0 for term in TERMS}
        booster = boost.lift(boost.prebind(str.lower, boost.words(weights, boundary=True)), model.vocabulary)
        config = DecodingConfig(decoding=Beam(booster=booster))
    else:
        config = DecodingConfig(decoding=Greedy())

    def run(audio: np.ndarray) -> list[Segment]:
        # float32 like parakeet's own load_audio. get_logmel views the complex STFT in the input dtype.
        mel = get_logmel(mx.array(audio, dtype=mx.float32), model.preprocessor_config)
        result = model.generate(mel, decoding_config=config)[0]
        return [(s.start, s.end, s.text.strip()) for s in result.sentences]

    return run


RUNNERS = {
    "whisper": whisper_runner,
    "parakeet": parakeet_runner,
}


def replace_terms(text: str) -> str:
    for source, target in REPLACE.items():
        text = re.sub(rf"\b{re.escape(source)}\b", target, text, flags=re.IGNORECASE)
    return text


def kraken_hits(segments: list[Segment]) -> int:
    return sum(len(re.findall(r"\bkraken\b", text, flags=re.IGNORECASE)) for _, _, text in segments)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("recording", type=Path, help="Folder with mic.wav and system.wav from spikes/capture.py.")
    parser.add_argument("--times-read", type=int, default=2, help="How many times you read the Kraken line.")
    args = parser.parse_args()
    missing = [name for name in ("mic.wav", "system.wav") if not (args.recording / name).is_file()]
    if missing:
        hint = "Record first: uv run spikes/capture.py --seconds 300"
        parser.error(f"{args.recording} has no {' or '.join(missing)}. {hint}")
    out = args.recording / "asr"
    out.mkdir(exist_ok=True)

    audio = {channel: load_16k(args.recording / f"{channel}.wav") for channel in ("mic", "system")}
    seconds = {channel: len(samples) / RATE for channel, samples in audio.items()}
    rows = []
    for backend, make in RUNNERS.items():
        for biased in (False, True):
            name = f"{backend}-{'biased' if biased else 'plain'}"
            started = time.perf_counter()
            run = make(biased)
            load_s = time.perf_counter() - started
            for channel, samples in audio.items():
                started = time.perf_counter()
                segments = run(samples)
                wall_s = time.perf_counter() - started
                replaced = [(start, end, replace_terms(text)) for start, end, text in segments]
                with (out / f"{name}-{channel}.jsonl").open("w") as f:
                    for (start, end, raw), (_, _, text) in zip(segments, replaced, strict=True):
                        f.write(json.dumps({"start": start, "end": end, "text": text, "raw": raw}) + "\n")
                rows.append(
                    {
                        "run": name,
                        "channel": channel,
                        "load_s": round(load_s, 1),
                        "wall_s": round(wall_s, 1),
                        "rtf": round(wall_s / seconds[channel], 3),
                        "segments": len(segments),
                        "kraken_raw": kraken_hits(segments),
                        "kraken_replaced": kraken_hits(replaced),
                        "kraken_expected": 2 * args.times_read if channel == "mic" else None,
                    }
                )
                print(json.dumps(rows[-1]))

    (out / "report.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"\nTranscripts and report.json are in {out}. Paste report.json, and skim the mic transcripts for errors.")


if __name__ == "__main__":
    main()
