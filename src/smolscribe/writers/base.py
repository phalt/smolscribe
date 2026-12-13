from pathlib import Path
from typing import Protocol


class Writer(Protocol):
    def write(self, folder: str, stem: str, content: str) -> Path:
        """Writes a new note and returns its path. It never replaces a file that exists (D5)."""
        ...
