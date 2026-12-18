# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "numpy",
#     "sherpa-onnx==2.0.4",
#     "soundfile==0.14.0",
# ]
# ///
"""Speaker suggestions spike, batch run: before and after on every session that still has its audio.

Throwaway. Run it on the Mac:

    uv run spikes/diarise_report.py
    uv run spikes/diarise_report.py --limit 5 --no-ollama

It reads ~/.config/smolscribe/config.toml for sessions_dir, user_name and the summary model. For each session with
system.wav and transcript.jsonl, it splits the call channel into voices once per threshold, and once with the
count of people in your speaker marks. "Before" is the speaker that the note shows today: a review label, else the
last speaker mark, else "Them". "After" is the voice letter and the suggested name.

Three name sources, per voice:
- marks: your speaker marks. The voice that speaks first after a mark gets a vote for that name.
- cues: the text. "Priya, can you..." votes for the next voice, "Thanks Sam" for the voice before, "I'm Henry" for
  the voice that says it. Only names in your marks or capitalised inside a sentence count.
- llm: Ollama picks a name per voice from the names in your marks (or else the names said in the call).

Scores, where the session has review labels: against those labels. Else against the first 2 call lines after each
mark, because a mark stays on every line until the next mark. "mark check" names the voice at each mark from the
other marks only, and counts how often it gives the name of that mark.

Output:
- stdout: one table row per session and setting, with counts only and no transcript text. Paste it in the thread.
- spikes/out/diarise/report.md: the same table, then before and after lines per session. It holds transcript text,
  so it stays on your Mac.
"""

import argparse
import json
import time
import tomllib
from collections import Counter
from pathlib import Path

import diarise

CONFIG = Path("~/.config/smolscribe/config.toml").expanduser()
DEFAULT_SESSIONS = "~/.local/share/smolscribe/sessions"
NOT_PEOPLE = {"All", "Everyone", "Them", "Others", "Room"}
MARK_REACH_S = 15.0
"""A mark names the first call line that starts within this many seconds after it."""


def read_marks(session: Path) -> list[tuple[float, str]]:
    events = session / "events.jsonl"
    if not events.exists():
        return []
    rows = [json.loads(line) for line in events.read_text().splitlines() if line.strip()]
    return sorted((r["t"], r["speaker"]) for r in rows if r.get("type") == "speaker_mark" and r["channel"] == "system")


def before_speakers(utterances: list[dict], marks: list[tuple[float, str]]) -> dict[str, str]:
    """Speaker per call utterance, as process/merge.py gives it."""
    out = {}
    for u in (u for u in utterances if u["channel"] == "system"):
        speaker = u.get("speaker") or "Them"
        if not u.get("speaker"):
            for t, name in marks:
                if t > u["start"]:
                    break
                speaker = name
        out[u["id"]] = speaker
    return out


def first_lines(utterances: list[dict], t: float, count: int) -> list[dict]:
    after = [u for u in utterances if u["channel"] == "system" and t - 1.0 <= u["start"] <= t + MARK_REACH_S]
    return after[:count]


def truth_lines(utterances: list[dict], marks: list[tuple[float, str]]) -> tuple[dict[str, str], str]:
    labels = {u["id"]: u["speaker"] for u in utterances if u["channel"] == "system" and u.get("speaker")}
    if labels:
        return labels, "labels"
    near = {u["id"]: name for t, name in marks if name not in NOT_PEOPLE for u in first_lines(utterances, t, 2)}
    return near, "near marks"


def mark_names(
    utterances: list[dict], clusters: dict[str, str | None], marks: list[tuple[float, str]]
) -> dict[str, Counter[str]]:
    votes: dict[str, Counter[str]] = {}
    for t, name in marks:
        lines = first_lines(utterances, t, 1)
        voice = clusters.get(lines[0]["id"]) if lines else None
        if voice and name not in NOT_PEOPLE:
            votes.setdefault(voice, Counter())[name] += 1
    return votes


def mark_check(utterances: list[dict], clusters: dict[str, str | None], marks: list[tuple[float, str]]) -> str:
    """Leave one mark out: name the voice at that mark from the other marks."""
    right = wrong = none = 0
    people = [(t, n) for t, n in marks if n not in NOT_PEOPLE]
    for i, (t, name) in enumerate(people):
        lines = first_lines(utterances, t, 1)
        voice = clusters.get(lines[0]["id"]) if lines else None
        votes = mark_names(utterances, clusters, people[:i] + people[i + 1 :]).get(voice) if voice else None
        if not votes:
            none += 1
        elif votes.most_common(1)[0][0] == name:
            right += 1
        else:
            wrong += 1
    return f"{right} right, {wrong} wrong, {none} no vote"


def score(clusters: dict[str, str | None], truth: dict[str, str], names: dict[str, str | None]) -> tuple[str, str]:
    """Purity: lines in a voice whose main person is theirs. Names: per truth line, the name its voice got."""
    pairs = [(clusters.get(i), who) for i, who in truth.items()]
    pure = sum(Counter(w for v, w in pairs if v == voice).most_common(1)[0][1] for voice in {v for v, _ in pairs})
    named = Counter(
        "empty" if not names.get(v) else "right" if names[v].casefold() == w.casefold() else "wrong" for v, w in pairs
    )
    return f"{pure}/{len(pairs)}", f"{named['right']} right, {named['wrong']} wrong, {named['empty']} empty"


def run(
    session: Path, args: argparse.Namespace, user: str, model: str | None, url: str
) -> tuple[list[dict], list[str]]:
    utterances = [json.loads(line) for line in (session / "transcript.jsonl").read_text().splitlines() if line]
    marks = read_marks(session)
    before = before_speakers(utterances, marks)
    truth, truth_kind = truth_lines(utterances, marks)
    roster = sorted({n for _, n in marks} - NOT_PEOPLE - {user})
    audio = diarise.load_16k(session / "system.wav")
    seg, emb = diarise.fetch_models(args.embedding)
    base = {"session": session.name, "minutes": round(len(audio) / diarise.RATE / 60, 1), "call lines": len(before)}
    base["truth"] = f"{len(truth)} {truth_kind}, {len(set(truth.values()))} people"
    settings = [(f"thr {t}", -1, t) for t in args.thresholds] + ([("count", len(roster), 0.5)] if roster else [])
    rows, detail = [], []
    for label, count, threshold in settings:
        started = time.monotonic()
        clusters = diarise.assign(utterances, diarise.diarise(audio, seg, emb, count, threshold))
        voices = sorted({c for c in clusters.values() if c})
        row = {**base, "setting": label, "voices": len(voices), "split s": round(time.monotonic() - started)}
        sources = {
            "marks": {v: c.most_common(1)[0][0] for v, c in mark_names(utterances, clusters, marks).items()},
            "cues": {v: n for v, (n, _) in diarise.name_cues(utterances, clusters, user, set(roster)).items()},
        }
        if model and voices:
            started = time.monotonic()
            lines = diarise.transcript_lines(utterances, clusters, user)
            choices = roster or diarise.said_names(utterances, user)
            try:
                answer = diarise.ask_ollama(lines, voices, choices, user, model, url)
                sources["llm"] = {v: answer.get(v, {}).get("name") for v in voices}
            except OSError as error:
                sources["llm"] = {}
                row["llm error"] = str(error)[:60]
            row["llm s"] = round(time.monotonic() - started)
        if truth:
            row["purity"] = score(clusters, truth, {})[0]
            for source, names in sources.items():
                row[f"{source} names"] = score(clusters, truth, names)[1]
        if marks:
            row["mark check"] = mark_check(utterances, clusters, marks)
        rows.append(row)
        if label == ("count" if roster else settings[0][0]):
            detail = render(session, label, utterances, clusters, voices, sources, before, user)
    return rows, detail


def render(session, label, utterances, clusters, voices, sources, before, user) -> list[str]:
    out = [f"### {session.name} ({label})", ""]
    out += [f"- {v}: " + ", ".join(f"{s} {names.get(v)}" for s, names in sources.items()) for v in voices]
    out += ["", "| time | before | after | text |", "|---|---|---|---|"]
    for u in utterances:
        minutes, seconds = divmod(int(u["start"]), 60)
        if u["channel"] == "mic":
            who_before = who_after = user
        else:
            voice = clusters.get(u["id"])
            name = next((names.get(voice) for names in sources.values() if names.get(voice)), None)
            who_before, who_after = before[u["id"]], f"{voice} ({name})" if name else voice or "?"
        out.append(f"| {minutes:02}:{seconds:02} | {who_before} | {who_after} | {u['text'].replace('|', '/')} |")
    return [*out, ""]


def table(rows: list[dict]) -> list[str]:
    keys = list(dict.fromkeys(k for r in rows for k in r))
    return [
        "| " + " | ".join(keys) + " |",
        "|" + "---|" * len(keys),
        *("| " + " | ".join(str(r.get(k, "")) for k in keys) + " |" for r in rows),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sessions", type=Path, help="default: sessions_dir from the config")
    parser.add_argument("--limit", type=int, default=20, help="newest sessions with audio to run (default 20)")
    parser.add_argument(
        "--thresholds", default="0.8,0.9", help="higher gives fewer voices (default 0.8,0.9; each is one more run)"
    )
    parser.add_argument("--embedding", choices=sorted(diarise.EMBEDDINGS), default="wespeaker")
    parser.add_argument("--ollama", metavar="MODEL", help="default: llm.model from the config")
    parser.add_argument("--no-ollama", action="store_true")
    args = parser.parse_args()
    args.thresholds = [float(t) for t in args.thresholds.split(",")]

    config = tomllib.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    general, llm = config.get("general", {}), config.get("llm", {})
    root = (args.sessions or Path(general.get("sessions_dir", DEFAULT_SESSIONS))).expanduser()
    user = general.get("user_name", "Me")
    model = None if args.no_ollama else args.ollama or llm.get("model") or None
    url = llm.get("base_url", "http://localhost:11434")

    all_sessions = sorted((p for p in root.iterdir() if (p / "transcript.jsonl").exists()), reverse=True)
    with_audio = [p for p in all_sessions if (p / "system.wav").exists()][: args.limit]
    print(f"{len(all_sessions)} sessions in {root}, {len(with_audio)} to run. Ollama model: {model or 'none'}\n")

    rows, details = [], []
    for session in with_audio:
        print(f"{session.name} ...", flush=True)
        try:
            session_rows, detail = run(session, args, user, model, url)
        except Exception as error:  # a spike: one bad session must not stop the rest
            session_rows, detail = [{"session": session.name, "error": f"{type(error).__name__}: {error}"}], []
        rows += session_rows
        details += detail

    out = Path(__file__).parent / "out" / "diarise"
    out.mkdir(parents=True, exist_ok=True)
    settings = f"embedding {args.embedding}, ollama {model or 'none'}"
    (out / "report.md").write_text("\n".join(["# Speaker suggestions", "", settings, "", *table(rows), "", *details]))
    print("\n" + settings + "\n")
    print("\n".join(table(rows)))
    print(f"\nBefore and after lines: {out / 'report.md'} (has transcript text, keep it local)")


if __name__ == "__main__":
    main()
