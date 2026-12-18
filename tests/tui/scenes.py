"""Screens filled with sample data, for screenshots and for `python -m tests.tui.demo`."""

import threading
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from smolscribe.ask.service import AskError
from smolscribe.model import Bookmark, Channel, Check, LiveLine, Note, SpeakerMark, Utterance, VoiceSpan
from smolscribe.process.voices import assign_voices
from smolscribe.sessions import SessionRow, State
from smolscribe.store.session import Session
from smolscribe.tui.backend import LiveStatus
from tests.tui.fakes import OK_CHECKS, FakeAsker, FakeBackend, FakeRecording

ROOT = Path("~/.local/share/smolscribe/sessions").expanduser()
NO_MODEL = LiveStatus("off", "No model installed")


MEETING = [
    LiveLine("system", 3.2, 6.1, "Morning. Shall we start with the release?"),
    LiveLine("mic", 7.0, 11.4, "Yes. The export fix is merged, it just needs a review."),
    LiveLine("system", 12.3, 14.0, "I can take that after lunch."),
    LiveLine("mic", 15.1, 16.9, "Great. And the Safari bug?"),
    LiveLine("system", 24.0, 27.6, "Still on it. It's the blob URL thing again."),
    LiveLine("mic", 28.4, 33.9, "OK. Let's ship the rest on Thursday and leave Safari for next week."),
    LiveLine("system", 35.0, 38.2, "Works for me. I'll write it up in the channel."),
]
DRAFT = "Thanks. Anything else before we"


def meeting(recording: FakeRecording) -> None:
    """Notes and marks go through the recording, the same way the keys add them."""
    recording.pending_lines = list(MEETING)
    recording.now = 16.2
    recording.note("Ask Sam for the review")
    recording.now = 21.0
    recording.speaker("Sam")
    recording.now = 34.5
    recording.bookmark("Ship on Thursday")
    recording.now = 252.0
    recording.drafts = {"mic": DRAFT}
    recording.level = {"mic": 0.7, "system": 0.15}


LONG_TALK = [
    "Next item is the onboarding survey. The results came in on Friday.",
    "How many answers did we get?",
    "About four hundred. Most people liked the new welcome screen.",
    "And the drop-off at the team step?",
    "Still high. Solo users skip it or close the app.",
    "Then we should make that step optional for them.",
    "Design has a mock for that. I'll share it after this call.",
    "Good. Who owns the copy changes?",
    "Priya said she can take them this sprint.",
]


def long_meeting(recording: FakeRecording) -> None:
    meeting(recording)
    start = 40.0
    for n in range(24):
        channel: Channel = "mic" if n % 2 else "system"
        text = LONG_TALK[n % len(LONG_TALK)]
        recording.pending_lines.append(LiveLine(channel, start, start + 3.5, text))
        start += 5.0
    recording.now = start
    recording.drafts = {}


VOICE_NOTE = [
    LiveLine("mic", 1.4, 6.8, "Idea for the onboarding flow: skip the team step for solo users."),
    LiveLine("mic", 7.9, 12.5, "They can add a team later from settings, so nothing is lost."),
    LiveLine("mic", 14.0, 19.2, "Check with design if the empty state needs a new picture."),
]


def voice_note(recording: FakeRecording) -> None:
    recording.pending_lines = list(VOICE_NOTE)
    recording.now = 12.9
    recording.bookmark("Solo users")
    recording.now = 21.4
    recording.drafts = {"mic": "And maybe a"}
    recording.level = {"mic": 0.55}


PROBLEMS = [
    *OK_CHECKS[:2],
    Check("Microphone", "warn", "Silent", "System Settings > Privacy & Security > Microphone"),
    *OK_CHECKS[3:5],
    Check(
        "ASR model",
        "fail",
        "No model installed (parakeet-tdt-0.6b-v3)",
        "uvx --from huggingface-hub hf download mlx-community/parakeet-tdt-0.6b-v3 config.json model.safetensors",
    ),
    Check("Ollama", "warn", "Not running at http://localhost:11434", "ollama serve"),
]

LINUX_CHECKS = [
    Check("Platform", "ok", "linux-x86_64"),
    Check("Audio server", "ok", "PulseAudio (on PipeWire 1.0.5)"),
    Check("Microphone", "ok", "alsa_input.usb-Generic_Blue_Microphones_2021-00.analog-stereo"),
    Check("Call audio", "ok", "alsa_output.pci-0000_00_1f.3.analog-stereo.monitor"),
    *OK_CHECKS[4:5],
    Check("ASR model", "ok", "parakeet-tdt-0.6b-v3-onnx"),
    *OK_CHECKS[6:],
]


def asker(
    *, reading: tuple[int, int] | None = None, gate: bool = False, problem: tuple[str, str] | None = None
) -> FakeAsker:
    """`reading` holds the screen at that progress, and `gate` holds it while Smol thinks."""
    return FakeAsker(
        reading=reading,
        gate=threading.Event() if gate or reading else None,
        problem=AskError(*problem) if problem else None,
    )


def backend(**kwargs) -> FakeBackend:
    return FakeBackend(ROOT, **kwargs)


VAULT_FOLDERS = [
    "Meetings",
    "Meetings/Inbox",
    "Meetings/Planning",
    "Meetings/Retros",
    "People",
    "Projects/Kraken",
    "Projects/Safari export",
    "Voice notes",
]
PEOPLE_NOTES = ["Sam 1-1", "Priya 1-1", "Alex 1-1"]


def wrap_up(wrap) -> None:
    wrap.vault_folders = list(VAULT_FOLDERS)
    wrap.vault_notes = {"People": list(PEOPLE_NOTES)}


CREATED = datetime(2026, 12, 14, 9, 30, tzinfo=UTC)
TRANSCRIPT: list[tuple[Channel, float, str]] = [
    ("system", 3.2, "Morning. Shall we start with the release?"),
    ("mic", 7.0, "Yes. The export fix is merged, it just needs a review."),
    ("system", 12.3, "I can take that after lunch."),
    ("mic", 15.1, "Great. And the Safari bug?"),
    ("system", 24.0, "Still on it. It's the blob URL thing again."),
    ("system", 27.9, "Safari revokes the URL before the download starts."),
    ("mic", 28.4, "OK. Let's ship the rest on Thursday and leave Safari for next week."),
    ("system", 35.0, "Works for me. I'll write it up in the channel."),
    ("system", 41.2, "Can I add one thing about the flu mocks rollout?"),
    ("mic", 44.8, "Sure, go ahead."),
    ("system", 46.1, "The backfill finished last night. Error rate is flat."),
    ("system", 51.7, "So we can turn off the old reader on Monday."),
    ("mic", 56.3, "Nice. Who tells support?"),
    ("system", 58.9, "I will. I'll send them the date today."),
    ("mic", 63.0, "Good. Anything else?"),
    ("system", 65.4, "Not from me."),
    ("system", 67.2, "Nothing here either."),
    ("mic", 69.8, "Then that's it. Thanks, both."),
]


def transcript(wrap, root: Path) -> None:
    session = Session.create(root, CREATED, None)
    utterances = [
        Utterance(f"u{n:04d}", start, start + 2.5, channel, text, text)
        for n, (channel, start, text) in enumerate(TRANSCRIPT, start=1)
    ]
    session.write_transcript(utterances)
    with session.event_log() as log:
        log.append(Note(16.2, "Ask Sam for the review"))
        log.append(SpeakerMark(21.0, "Sam", "system"))
        log.append(Bookmark(34.5, "Ship on Thursday"))
        log.append(SpeakerMark(41.0, "Priya", "system"))
        log.append(SpeakerMark(58.5, "Sam", "system"))
    wrap.review_path = session.path


VOICES = {3.2: "A", 12.3: "A", 24.0: "B", 27.9: "B", 35.0: "B", 41.2: "A", 46.1: "A", 51.7: "A", 58.9: "B"}
VOICES.update({65.4: "A", 67.2: "C"})
"""The voice split of `TRANSCRIPT` (D54). The speaker marks suggest Sam for B and Priya for A. C has no mark."""


def transcript_with_voices(wrap, root: Path) -> None:
    transcript(wrap, root)
    session = Session(wrap.review_path)
    session.write_voices(VoiceSpan(start, start + 2.5, voice) for start, voice in VOICES.items())
    assign_voices(session)


def _at(day: int, hour: int, minute: int) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


def _row(stamp: datetime, state: State, **fields) -> SessionRow:
    return SessionRow(ROOT / stamp.strftime("%Y-%m-%d_%H%M%S"), state, created=stamp, **fields)


SESSIONS = [
    _row(
        _at(14, 9, 30),
        "transcribed",
        title="Release sync",
        duration=2530.0,
        audio_size=486_000_000,
        delete_after=date(2026, 12, 21),
        transcript_size=312_000,
    ),
    _row(_at(14, 8, 58), "empty", duration=0.0),
    _row(_at(13, 16, 5), "unprocessed", voice_note=True, duration=192.0, audio_size=18_400_000),
    _row(_at(13, 11, 0), "unfinished", title="Kraken planning", audio_size=311_000_000),
    _row(
        _at(12, 14, 0),
        "transcribed",
        title="Sam 1:1",
        duration=1745.0,
        audio_size=335_000_000,
        keep_audio=True,
        transcript_size=201_000,
    ),
    _row(
        _at(11, 10, 2),
        "transcribed",
        title="Onboarding idea",
        voice_note=True,
        duration=410.0,
        audio_deleted=True,
        transcript_size=48_000,
    ),
    _row(
        _at(8, 9, 30),
        "transcribed",
        title="Design review with the platform team",
        duration=3320.0,
        audio_deleted=True,
        transcript_size=405_000,
    ),
    _row(_at(5, 15, 0), "scrubbed", title="Hiring sync", duration=1810.0, audio_deleted=True),
]


TODAY = date(2026, 12, 15)
MEETING_TITLES = ["Release sync", "Sam 1:1", "Kraken planning", "Design review", "Priya 1:1", "Retro", "Standup"]


def _history() -> list[SessionRow]:
    rows = []
    for back in range(1, 190):
        day = TODAY - timedelta(days=back)
        if day.weekday() >= 5 and back % 3:
            continue
        count = (back * 7 + day.day * 3) % (5 if back < 60 else 3)
        for n in range(count):
            stamp = datetime(day.year, day.month, day.day, 9 + 2 * n, 30, tzinfo=UTC)
            voice = (back + n) % 5 == 0
            title = None if voice else MEETING_TITLES[(back + n) % len(MEETING_TITLES)]
            seconds = 180.0 if voice else 900.0 + ((back * 13 + n * 7) % 9) * 300
            talk = () if voice else _talk(back + n, seconds)
            rows.append(
                _row(
                    stamp,
                    "transcribed",
                    title=title,
                    voice_note=voice,
                    duration=seconds,
                    words=int(seconds * 2.3),
                    talk=talk,
                )
            )
    return rows


PEOPLE = ["Sam", "Priya", "Jeremy Fairweather", "Alex", "Morgan", "Chris", "Dana"]
TALKY = [1.6, 0.9, 1.1, 0.5, 1.4, 0.4, 0.8]


def _talk(seed: int, seconds: float) -> tuple[tuple[str, float], ...]:
    first = [0, 0, 1, 0, 2, 1, 3, 0, 4, 1, 5, 2, 6][seed % 13]
    names = {PEOPLE[first], PEOPLE[(first + seed // 13) % len(PEOPLE)]}
    share = seconds * 0.6 / len(names)
    return (("Paul", seconds * 0.3), ("All", 20.0), *((name, share * TALKY[PEOPLE.index(name)]) for name in names))


HISTORY = [
    _row(
        datetime(2026, 12, 15, 9, 30, tzinfo=UTC),
        "transcribed",
        title="Kraken release sync",
        duration=2890.0,
        words=6650,
    ),
    _row(datetime(2026, 12, 15, 8, 45, tzinfo=UTC), "transcribed", title="Sam 1:1", duration=1860.0, words=4280),
    _row(
        datetime(2026, 12, 15, 8, 2, tzinfo=UTC), "unprocessed", voice_note=True, duration=130.0, audio_size=9_000_000
    ),
    *_history(),
]


PREVIEW = (
    "Session type: Meeting\n"
    "Title: Release sync\n"
    "Spell these names and terms like this: Kraken, Priya, Samson\n\n"
    "Each transcript line starts with the session time. A line with a name is speech. "
    "A Note or Bookmark line is text that the user typed at that time.\n\n"
    "Transcript:\n"
    + "\n".join(
        f"[00:{int(line.start):02}] {'Paul' if line.channel == 'mic' else 'Sam'}: {line.text}" for line in MEETING
    )
    + "\n"
)


def settings(editor) -> None:
    from dataclasses import replace

    from smolscribe.config import Profile

    s = editor.settings
    profiles = dict(s.profiles)
    profiles = {
        "meeting": profiles["meeting"],
        "one_on_one": Profile("one_on_one", "1:1", "one-on-one.md.j2", "People", summary=True, write="append"),
        "voice_note": profiles["voice_note"],
    }
    editor.settings = replace(
        s,
        general=replace(s.general, user_name="Paul", templates_dir="~/Vault/Templates"),
        dictionary=replace(
            s.dictionary,
            terms=("Kraken", "Priya", "Samson"),
            replace={"crack end": "Kraken", "pria": "Priya", "sam son": "Samson"},
        ),
        llm=replace(s.llm, enabled=True, model="qwen2.5:14b"),
        profiles=profiles,
    )
    editor.template_dir = _template_dir()
    editor.vault_folders = list(VAULT_FOLDERS)
    editor.prompt_text = Path(__file__).parents[2].joinpath("src/smolscribe/summary/prompts/summary.md").read_text()
    editor.session = ("Release sync", PREVIEW)


ONE_ON_ONE = """\
{% if not running_note %}
---
title: {{ title | yaml }}
date: {{ date }}
---
{% else %}
## {{ date }} {{ title }}
{% endif %}

### Actions

{% for b in key_points %}
- [ ] {{ b.text }} ([[#^{{ b.block_id }}|{{ b.clock }}]])
{% endfor %}
"""


def _template_dir() -> Path:
    import tempfile

    from smolscribe.config import SHIPPED_TEMPLATES

    folder = Path(tempfile.mkdtemp(prefix="smolscribe-templates-"))
    (folder / "default.md").write_bytes(SHIPPED_TEMPLATES.joinpath("default.md.j2").read_bytes())
    (folder / "one-on-one.md.j2").write_text(ONE_ON_ONE, encoding="utf-8")
    (folder / "standup.md").write_text("## {{ title }}\n\n{% for b in body %}\n- {{ b.text }\n{% endfor %}\n")
    return folder


def fake_home() -> Path:
    import tempfile

    home = Path(tempfile.mkdtemp(prefix="smolscribe-home-"))
    for folder in VAULT_FOLDERS:
        (home / "Vault" / folder).mkdir(parents=True)
    return home
