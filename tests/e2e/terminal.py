"""Runs the installed `smolscribe` command in a pseudo-terminal and keeps a copy of the screen.

The screen is what a person sees. It is not widget state. Textual draws with cursor moves (`ESC [ row ; col H`)
and text, so a small grid that follows those moves is enough.
"""

import fcntl
import os
import re
import select
import signal
import struct
import subprocess
import sys
import termios
import time
import unicodedata
from collections.abc import Mapping
from pathlib import Path

KEYS = {"enter": "\r", "escape": "\x1b", "up": "\x1b[A", "down": "\x1b[B", "right": "\x1b[C", "left": "\x1b[D"}
KEYS |= {"ctrl+q": "\x11", "ctrl+s": "\x13", "tab": "\t", "question_mark": "?"}
KEYS |= {"ctrl+a": "\x01", "ctrl+k": "\x0b", "space": " "}
BACKGROUND = re.compile(rb"48;2;(\d+);(\d+);(\d+)")
ESCAPE = re.compile(rb"\x1b(?:\[([0-9;?<>=$]*)[ -/]*([@-~])|\][^\x07\x1b]*(?:\x07|\x1b\\)|[()][0-9A-Za-z]|[=>78DEM])")


def command() -> Path:
    """The console script next to this Python: the one `uv run smolscribe` starts."""
    found = Path(sys.executable).parent / "smolscribe"
    if not found.is_file():
        raise RuntimeError(f"no smolscribe command at {found}. Run: uv sync")
    return found


class Terminal:
    def __init__(
        self, home: Path, size: tuple[int, int], args: tuple[str, ...] = (), env: Mapping[str, str] | None = None
    ) -> None:
        self.cols, self.rows = size
        self.grid = [[" "] * self.cols for _ in range(self.rows)]
        self.row = self.col = 0
        self.pending = b""
        self.backgrounds: set[tuple[int, ...]] = set()
        master, slave = os.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", self.rows, self.cols, 0, 0))
        environ = {
            "HOME": str(home),
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "TERM": "xterm-256color",
            "COLORTERM": "truecolor",
            "LANG": "en_US.UTF-8",
            **(env or {}),
        }
        self.master = master
        self.process = subprocess.Popen(
            [str(command()), *args], stdin=slave, stdout=slave, stderr=slave, env=environ, start_new_session=True
        )
        os.close(slave)

    def __enter__(self) -> "Terminal":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        if self.process.poll() is None:
            self.press("ctrl+q")
            try:
                self.process.wait(5)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, signal.SIGKILL)
                self.process.wait(5)
        os.close(self.master)

    def press(self, *keys: str) -> None:
        for key in keys:
            os.write(self.master, KEYS.get(key, key).encode())
            self.settle(0.15, 0.5)

    def settle(self, quiet: float = 0.3, limit: float = 1.0) -> None:
        """Reads output until the app draws nothing for `quiet` seconds, or for `limit` seconds while an animation
        (Smol) keeps drawing.
        """
        end = time.monotonic() + limit
        while time.monotonic() < end:
            ready, _, _ = select.select([self.master], [], [], quiet)
            if not ready:
                return
            try:
                data = os.read(self.master, 65536)
            except OSError:
                return
            if not data:
                return
            self.feed(data)

    def wait_for(self, text: str, limit: float = 15.0) -> None:
        end = time.monotonic() + limit
        while time.monotonic() < end:
            self.settle(0.1, 0.5)
            if text in self.text():
                return
            if self.process.poll() is not None:
                break
        raise AssertionError(f"{text!r} is not on the screen:\n{self.text()}")

    def text(self) -> str:
        return "\n".join(self.lines())

    def lines(self) -> list[str]:
        return ["".join(c for c in row if c).rstrip() for row in self.grid]

    def feed(self, data: bytes) -> None:
        data = self.pending + data
        self.pending = b""
        at = 0
        for match in ESCAPE.finditer(data):
            self._write(data[at : match.start()])
            if match.group(2) == b"H":
                parts = [int(p) if p.isdigit() else 1 for p in (match.group(1) or b"").split(b";")]
                self.row, self.col = (parts + [1, 1])[0] - 1, (parts + [1, 1])[1] - 1
            elif match.group(2) == b"m":
                for rgb in BACKGROUND.findall(match.group(1) or b""):
                    self.backgrounds.add(tuple(int(part) for part in rgb))
            at = match.end()
        tail = data[at:]
        cut = tail.find(b"\x1b")
        if cut != -1:
            self.pending = tail[cut:]
            tail = tail[:cut]
        self._write(tail)

    def _write(self, data: bytes) -> None:
        for char in data.decode("utf-8", "replace"):
            if char == "\r":
                self.col = 0
            elif char == "\n":
                self.row += 1
            elif char >= " " and unicodedata.combining(char) == 0:
                wide = unicodedata.east_asian_width(char) in "WF"
                if 0 <= self.row < self.rows and 0 <= self.col < self.cols:
                    self.grid[self.row][self.col] = char
                    if wide and self.col + 1 < self.cols:
                        self.grid[self.row][self.col + 1] = ""
                self.col += 2 if wide else 1
