import os
from pathlib import Path

from textual.suggester import Suggester


class PathSuggester(Suggester):
    """Completes the last part of a path to a folder that exists, or to a file with `files`. A relative path starts
    in `base`. The text before the last part stays as typed, so `~/Va` gives `~/Vault/`.
    """

    def __init__(self, base: Path, *, files: bool = False) -> None:
        # No cache: the folders can change while the prompt is open.
        super().__init__(use_cache=False, case_sensitive=True)
        self.base = base
        self.files = files

    async def get_suggestion(self, value: str) -> str | None:
        if not value:
            return None
        head, _, part = value.rpartition("/")
        folder = Path(head + "/" if head or value.startswith("/") else ".").expanduser()
        if not folder.is_absolute():
            folder = self.base / folder
        try:
            entries = sorted(os.scandir(folder), key=lambda e: e.name.casefold())
        except OSError:
            return None
        for entry in entries:
            if entry.name.startswith(".") and not part.startswith("."):
                continue
            if entry.name == part:
                if entry.is_dir() and part:
                    return f"{value}/"
                continue
            if not entry.name.casefold().startswith(part.casefold()):
                continue
            if entry.is_dir():
                return f"{value[: len(value) - len(part)]}{entry.name}/"
            if self.files and entry.is_file():
                return f"{value[: len(value) - len(part)]}{entry.name}"
        return None
