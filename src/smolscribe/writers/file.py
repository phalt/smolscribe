import os
import re
from collections.abc import Callable
from pathlib import Path, PurePosixPath

MAX_COPIES = 1000
MAX_STEM_LENGTH = 120

# Obsidian does not allow these characters in a file name, because links use them.
_NOT_IN_NAMES = re.compile(r'[\\/:*?"<>|#^\[\]\x00-\x1f]')


class FileWriter:
    def __init__(self, vault: Path) -> None:
        self.vault = vault

    def write(self, folder: str, stem: str, content: str) -> Path:
        """`folder` is relative to the vault, for example `Meetings/Inbox`. If `<stem>.md` exists, the note
        goes to `<stem> 2.md`, then `<stem> 3.md`, and so on (D5).
        """
        target = self._folder(folder)
        target.mkdir(parents=True, exist_ok=True)
        name = safe_stem(stem)
        data = content.encode()
        for copy in range(1, MAX_COPIES + 1):
            path = target / (f"{name}.md" if copy == 1 else f"{name} {copy}.md")
            try:
                _write_new(path, data)
            except FileExistsError:
                continue
            return path
        raise FileExistsError(f"{MAX_COPIES} notes named {name!r} already exist in {target}")

    def append(self, folder: str, stem: str, render: Callable[[bool], str]) -> Path:
        target = self._folder(folder)
        target.mkdir(parents=True, exist_ok=True)
        path = target / f"{safe_stem(stem)}.md"
        try:
            _write_new(path, render(False).encode())
            return path
        except FileExistsError:
            pass
        data = render(True).encode()
        # Mode "a" puts every write at the end, so no write can change the bytes before it.
        with path.open("a+b") as file:
            size = file.seek(0, os.SEEK_END)
            if size:
                file.seek(size - 1)
                if file.read(1) != b"\n":
                    data = b"\n" + data
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        return path

    def _folder(self, folder: str) -> Path:
        relative = PurePosixPath(folder)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"folder must be inside the vault: {folder!r}")
        path = self.vault.joinpath(*relative.parts)
        if not path.resolve().is_relative_to(self.vault.resolve()):
            raise ValueError(f"folder must be inside the vault: {folder!r}")
        return path


def safe_stem(stem: str) -> str:
    """Replaces characters that Obsidian does not allow, and removes leading dots, which hide a file."""
    name = " ".join(_NOT_IN_NAMES.sub(" ", stem).split()).lstrip(".").strip()
    name = name[:MAX_STEM_LENGTH].rstrip()
    if not name:
        raise ValueError(f"no usable characters in the note name {stem!r}")
    return name


def _write_new(path: Path, data: bytes) -> None:
    """Mode "x" fails if the file exists, so no check can race with another write."""
    with path.open("xb") as file:
        try:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        except BaseException:
            path.unlink()
            raise
