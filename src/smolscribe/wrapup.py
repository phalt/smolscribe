"""After stop: the wizard choices, processing with progress, and the write to the vault (P10)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Step = Literal["mic", "system", "summary", "write"]


@dataclass(frozen=True)
class ProfileChoice:
    name: str
    label: str
    folder: str
    append: bool
    summary: bool


@dataclass(frozen=True)
class Choices:
    """What the wizard asks. `note` is the running note of an `append` profile (D32), else None."""

    profile: str
    title: str
    folder: str
    note: str | None
    keep_audio: bool
    summary: bool


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Written:
    """`path` is the note in the vault. When the write fails, `path` is None, `error` says why, and the note is
    in `fallback` in the session folder (handoff §13). `summary_error` says why there is no summary.
    """

    path: Path | None
    fallback: Path | None = None
    error: str | None = None
    summary_error: str | None = None
