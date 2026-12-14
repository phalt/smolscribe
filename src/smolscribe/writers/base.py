from collections.abc import Callable
from pathlib import Path
from typing import Protocol


class Writer(Protocol):
    def write(self, folder: str, stem: str, content: str) -> Path:
        """Writes a new note and returns its path. It never replaces a file that exists (D5)."""
        ...

    def append(self, folder: str, stem: str, render: Callable[[bool], str]) -> Path:
        """Adds an entry at the end of `<stem>.md`, or creates the note. `render(appending)` gives the text.
        It never changes the bytes that are already in the note (D5).
        """
        ...
