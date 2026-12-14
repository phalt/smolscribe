from collections.abc import Iterable
from importlib import resources
from pathlib import Path

from smolscribe import config
from smolscribe.model import Bookmark, Note
from smolscribe.process.merge import Line, Paused, Timeline, merge
from smolscribe.render.render import clock
from smolscribe.store.session import Session
from smolscribe.summary.base import Prompt, SummaryError

DEFAULT_PROMPT_FILE = "prompts/summary.md"
SHIPPED_PROMPT = resources.files("smolscribe.summary").joinpath("prompts", "summary.md")
FORMAT = (
    "Each transcript line starts with the session time. A line with a name is speech. "
    "A Note or Bookmark line is text that the user typed at that time."
)


def prompt_path(llm: config.LlmConfig, config_dir: Path | None = None) -> Path:
    path = Path(llm.prompt_file).expanduser()
    return path if path.is_absolute() else (config_dir or config.default_dir()) / path


def instructions(llm: config.LlmConfig, config_dir: Path | None = None) -> str:
    path = prompt_path(llm, config_dir)
    if path.is_file():
        return path.read_text(encoding="utf-8")
    if _uses_shipped_prompt(llm):
        return SHIPPED_PROMPT.read_text(encoding="utf-8")
    raise SummaryError(f"The summary prompt file {path} does not exist. Check llm.prompt_file.")


def _uses_shipped_prompt(llm: config.LlmConfig) -> bool:
    """Only the default name falls back, so a typing error in a custom name is an error, not the shipped prompt."""
    return llm.prompt_file == DEFAULT_PROMPT_FILE


def build_prompt(
    session: Session, *, instructions: str, user_name: str, profile_label: str, terms: Iterable[str] = ()
) -> Prompt:
    meta = session.read_meta()
    timeline = merge(session.read_transcript(), session.read_timeline_events(), user_name=user_name)
    header = [f"Session type: {profile_label}", f"Title: {meta.session.title or meta.session.id}"]
    spelled = list(dict.fromkeys(t for t in terms if t.strip()))
    if spelled:
        header.append(f"Spell these names and terms like this: {', '.join(spelled)}")
    body = "\n".join(transcript_lines(timeline))
    return Prompt(system=instructions.strip(), user="\n".join(header) + f"\n\n{FORMAT}\n\nTranscript:\n{body}\n")


def transcript_lines(timeline: Timeline) -> list[str]:
    lines = []
    for entry in (*timeline.before, *timeline.entries):
        match entry:
            case Line(utterance, speaker):
                lines.append(f"[{clock(utterance.start)}] {speaker}: {utterance.text}")
            case Note(t, text):
                lines.append(f"[{clock(t)}] Note: {' '.join(text.split())}")
            case Bookmark(t, label):
                lines.append(f"[{clock(t)}] Bookmark: {' '.join(label.split())}")
            case Paused(start, end):
                until = "the end" if end is None else clock(end)
                lines.append(f"[{clock(start)}] Paused, off the record, until {until}")
    return lines
