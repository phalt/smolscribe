# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "numpy",
#     "sherpa-onnx==2.0.4",
#     "soundfile==0.14.0",
# ]
# ///
"""Speaker suggestions spike: split the system channel into voices, then ask Ollama to name each voice.

Throwaway. Run it on a session folder that has system.wav and transcript.jsonl:

    uv run spikes/diarise.py ~/.local/share/smolscribe/sessions/2026-12-18_101500
    uv run spikes/diarise.py SESSION --ollama llama3.2:3b

Step 1 runs sherpa-onnx offline diarisation (pyannote segmentation 3.0 and a speaker embedding model, ONNX, CPU) on
system.wav. Each system utterance gets the voice cluster that overlaps it most: Speaker A, B, C in order of first
speech. Mic utterances stay with the user. Step 2 names each voice from cues in the text: "Priya, can you..." votes
for the next voice, "Thanks Sam" for the voice before. With --ollama, the model also picks a name per voice from the
names said in the call, or null.

The first run downloads about 47 MB of models to ~/.cache/smolscribe-spike/diarise/. The script does not change the
session folder. It writes clusters.json to spikes/out/diarise/<session>/.
"""

import argparse
import json
import re
import string
import tarfile
import time
import urllib.request
from collections import Counter
from pathlib import Path

import numpy as np
import sherpa_onnx
import soundfile as sf

RATE = 16000
CACHE = Path.home() / ".cache" / "smolscribe-spike" / "diarise"
RELEASES = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
SEGMENTATION = (f"{RELEASES}/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2", "model.onnx")
EMBEDDINGS = {
    "titanet": f"{RELEASES}/speaker-recongition-models/nemo_en_titanet_small.onnx",
    "wespeaker": f"{RELEASES}/speaker-recongition-models/wespeaker_en_voxceleb_resnet34_LM.onnx",
}
# The transcript never goes through a proxy, as in smolscribe.summary.ollama.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

SYSTEM_PROMPT = """You label the speakers in a meeting transcript.
The lines labelled "{user}" are the user. A voice model split the other people into voices: {voices}.
The voice model can be wrong on short lines.
Names said in the call: {names}.
For each voice, pick the name of that person from the list, or null.
Use only what the text says. A person who is addressed by name usually speaks next.
A person who is thanked or greeted by name usually spoke just before. Use each name for one voice at most.
Use null when the text does not show who it is.
For "evidence", copy the time of the line that proves the name."""


def fetch_models(embedding: str) -> tuple[Path, Path]:
    CACHE.mkdir(parents=True, exist_ok=True)
    seg_dir = CACHE / "sherpa-onnx-pyannote-segmentation-3-0"
    if not (seg_dir / SEGMENTATION[1]).exists():
        archive = CACHE / "seg.tar.bz2"
        urllib.request.urlretrieve(SEGMENTATION[0], archive)
        with tarfile.open(archive) as tar:
            tar.extractall(CACHE, filter="data")
        archive.unlink()
    emb = CACHE / Path(EMBEDDINGS[embedding]).name
    if not emb.exists():
        urllib.request.urlretrieve(EMBEDDINGS[embedding], emb)
    return seg_dir / SEGMENTATION[1], emb


def load_16k(path: Path) -> np.ndarray:
    samples, rate = sf.read(path, dtype="float32", always_2d=True)
    samples = samples[:, 0]
    if rate == RATE:
        return samples
    positions = np.arange(int((len(samples) - 1) * RATE / rate) + 1) * (rate / RATE)
    return np.interp(positions, np.arange(len(samples)), samples).astype(np.float32)


def diarise(audio: np.ndarray, seg: Path, emb: Path, speakers: int, threshold: float) -> list[tuple[float, float, int]]:
    config = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(seg)), num_threads=4
        ),
        embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(emb), num_threads=4),
        clustering=sherpa_onnx.FastClusteringConfig(num_clusters=speakers, threshold=threshold),
        min_duration_on=0.3,
        min_duration_off=0.5,
    )
    if not config.validate():
        raise SystemExit("sherpa-onnx rejected the diarisation config")
    result = sherpa_onnx.OfflineSpeakerDiarization(config).process(audio).sort_by_start_time()
    return [(r.start, r.end, r.speaker) for r in result]


def assign(utterances: list[dict], segments: list[tuple[float, float, int]]) -> dict[str, str | None]:
    """Cluster with the most overlap per system utterance. Letters follow the order of first speech."""
    letters: dict[int, str] = {}
    out: dict[str, str | None] = {}
    for u in utterances:
        if u["channel"] != "system":
            continue
        overlap: dict[int, float] = {}
        for start, end, cluster in segments:
            seconds = min(u["end"], end) - max(u["start"], start)
            if seconds > 0:
                overlap[cluster] = overlap.get(cluster, 0.0) + seconds
        if not overlap:
            out[u["id"]] = None
            continue
        best = max(overlap, key=overlap.__getitem__)
        letters.setdefault(best, string.ascii_uppercase[len(letters)])
        out[u["id"]] = f"Speaker {letters[best]}"
    return out


def transcript_lines(utterances: list[dict], clusters: dict[str, str | None], user: str) -> list[str]:
    lines = []
    for u in utterances:
        who = user if u["channel"] == "mic" else clusters.get(u["id"]) or "Unknown"
        minutes, seconds = divmod(int(u["start"]), 60)
        lines.append(f"[{minutes:02}:{seconds:02}] {who}: {u['text']}")
    return lines


NOT_NAMES = {
    "Okay",
    "Ok",
    "Yes",
    "Yeah",
    "No",
    "So",
    "Sure",
    "Well",
    "Great",
    "Perfect",
    "Right",
    "Thanks",
    "Morning",
    "Hi",
    "Hey",
    "Sorry",
    "And",
    "But",
    "Also",
    "Actually",
    "Cool",
    "Good",
    "Fine",
    "Look",
    "Now",
    "Then",
    "Just",
}
VOCATIVE = re.compile(r"(?:^|[.?!]\s+)([A-Z][a-z]+),\s|,\s+([A-Z][a-z]+)\s*[?.!]")
GREETING = re.compile(r"\b(?:[Tt]hanks|[Tt]hank you|[Mm]orning|[Hh]i|[Hh]ey|[Hh]ello),?\s+([A-Z][a-z]+)\b")
SELF = re.compile(r"\b(?:I'm|I am|[Tt]his is|[Mm]y name is|[Mm]y name's)\s+([A-Z][a-z]+)\b")
MID_SENTENCE = re.compile(r"(?<![.?!]\s)(?<!^)\b([A-Z][a-z]+)\b")


def proper_nouns(utterances: list[dict]) -> set[str]:
    """Capitalised words seen at least once inside a sentence. Parakeet capitalises names, not "Um" or "Oh"."""
    found = {m.group(1) for u in utterances for m in MID_SENTENCE.finditer(u["text"].strip())}
    return found - NOT_NAMES - {"I"}


def name_cues(
    utterances: list[dict], clusters: dict[str, str | None], user: str, roster: set[str] = frozenset()
) -> dict[str, tuple[str, int]]:
    """Votes from the text alone. "Priya, can you..." votes Priya for the next other voice. "Thanks Sam" and
    "Morning Sam" vote Sam for the voice before. "I'm Henry" votes Henry for the voice that says it. A name must be
    in the roster or a proper noun of the call. Each voice takes its top name, and a name goes to one voice only.
    """
    allowed = (set(roster) | proper_nouns(utterances)) - {user}
    who = [user if u["channel"] == "mic" else clusters.get(u["id"]) for u in utterances]
    votes: dict[str, Counter[str]] = {}

    def vote(voice: str | None, name: str) -> None:
        if name in allowed and voice and voice != user:
            votes.setdefault(voice, Counter())[name] += 1

    for i, u in enumerate(utterances):
        for match in VOCATIVE.finditer(u["text"]):
            vote(next((w for w in who[i + 1 : i + 3] if w and w != who[i]), None), match.group(1) or match.group(2))
        for match in GREETING.finditer(u["text"]):
            vote(next((w for w in reversed(who[max(0, i - 2) : i]) if w and w != who[i]), None), match.group(1))
        for match in SELF.finditer(u["text"]):
            vote(who[i], match.group(1))
    ranked = sorted(((n, v, name) for v, c in votes.items() for name, n in c.items()), reverse=True)
    out: dict[str, tuple[str, int]] = {}
    for n, voice, name in ranked:
        if voice not in out and name not in {x for x, _ in out.values()}:
            out[voice] = (name, n)
    return out


def said_names(utterances: list[dict], user: str) -> list[str]:
    allowed = proper_nouns(utterances) - {user}
    found = []
    for u in utterances:
        for match in [*VOCATIVE.finditer(u["text"]), *GREETING.finditer(u["text"]), *SELF.finditer(u["text"])]:
            name = next(g for g in match.groups() if g)
            if name in allowed and name not in found:
                found.append(name)
    return found


def ask_ollama(lines: list[str], voices: list[str], names: list[str], user: str, model: str, url: str) -> dict:
    schema = {
        "type": "object",
        "properties": {
            v: {
                "type": "object",
                "properties": {"name": {"enum": [*names, None]}, "evidence": {"type": "string"}},
                "required": ["name", "evidence"],
            }
            for v in voices
        },
        "required": voices,
    }
    body = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT.format(user=user, voices=", ".join(voices), names=", ".join(names) or "none"),
            },
            {"role": "user", "content": "Transcript:\n" + "\n".join(lines)},
        ],
        "stream": False,
        "keep_alive": 0,
        "format": schema,
        "think": False,
        "options": {"temperature": 0, "num_ctx": 16384},
    }
    request = urllib.request.Request(
        f"{url.rstrip('/')}/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with OPENER.open(request, timeout=900) as response:
        return json.loads(json.load(response)["message"]["content"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("session", type=Path)
    parser.add_argument("--speakers", type=int, default=-1, help="voices on the system channel, if you know it")
    parser.add_argument("--threshold", type=float, default=0.7, help="higher gives fewer voices (default 0.7)")
    parser.add_argument("--embedding", choices=sorted(EMBEDDINGS), default="wespeaker")
    parser.add_argument("--user", default="You", help="the name on mic lines")
    parser.add_argument("--ollama", metavar="MODEL", help="ask this Ollama model to name each voice")
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--truth", type=Path, help="JSON list of true speakers per utterance, for a scored run")
    args = parser.parse_args()

    utterances = [json.loads(line) for line in (args.session / "transcript.jsonl").read_text().splitlines() if line]
    seg, emb = fetch_models(args.embedding)
    audio = load_16k(args.session / "system.wav")
    started = time.monotonic()
    segments = diarise(audio, seg, emb, args.speakers, args.threshold)
    seconds = time.monotonic() - started
    clusters = assign(utterances, segments)
    voices = sorted({c for c in clusters.values() if c})
    print(f"system.wav {len(audio) / RATE:.0f} s, diarised in {seconds:.1f} s, {len(voices)} voices\n")
    lines = transcript_lines(utterances, clusters, args.user)
    print("\n".join(lines))

    if args.truth:
        truth = json.loads(args.truth.read_text())
        print(f"\n{score(utterances, clusters, truth)}")

    cues = name_cues(utterances, clusters, args.user)
    print("\nName cues from the text:")
    for voice in voices:
        print(f"  {voice}: {cues.get(voice, (None, 0))[0]}  ({cues.get(voice, (None, 0))[1]} votes)")

    names = {}
    if args.ollama:
        started = time.monotonic()
        names = ask_ollama(lines, voices, said_names(utterances, args.user), args.user, args.ollama, args.ollama_url)
        print(f"\nOllama {args.ollama}, {time.monotonic() - started:.1f} s:")
        for voice in voices:
            guess = names.get(voice, {})
            print(f"  {voice}: {guess.get('name')}  ({guess.get('evidence', '')})")

    out = Path(__file__).parent / "out" / "diarise" / args.session.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "clusters.json").write_text(
        json.dumps(
            {"seconds": seconds, "segments": segments, "clusters": clusters, "cues": cues, "names": names}, indent=2
        )
    )


def score(utterances: list[dict], clusters: dict[str, str | None], truth: list[str]) -> str:
    """Purity: each voice counts as its most common true speaker."""
    pairs = [(clusters[u["id"]], who) for u, who in zip(utterances, truth, strict=True) if u["channel"] == "system"]
    right = 0
    for voice in {v for v, _ in pairs}:
        people = [who for v, who in pairs if v == voice]
        right += max(people.count(p) for p in set(people))
    return f"{right} of {len(pairs)} system utterances in a voice whose main speaker is theirs"


if __name__ == "__main__":
    main()
