"""Drives the real app in a terminal and prints the screen after each step.

    uv run python -m tests.e2e.drive --home lived-in --size 100x30 c down down right enter

Each argument after the options is one key (`enter`, `escape`, `up`, `down`, `left`, `right`, `tab`, `ctrl+s`)
or text to type. The screens go to stdout and to `--out` (default /tmp/smolscribe-verify), one file per step.
`--home` is a folder in tests/e2e/homes, or a path to a config folder to copy (your own is never changed).
"""

import argparse
import shutil
import tempfile
from pathlib import Path

from tests.e2e.conftest import HOMES
from tests.e2e.terminal import Terminal

START = "What do you want to record?"


def make_home(name: str) -> Path:
    path = Path(tempfile.mkdtemp(prefix="home-", dir="/tmp")) / "paul"
    if (HOMES / name).is_dir():
        shutil.copytree(HOMES / name, path, symlinks=True)
    else:
        shutil.copytree(Path(name).expanduser(), path / ".config/smolscribe", symlinks=True)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--home", default="lived-in")
    parser.add_argument("--size", default="100x30")
    parser.add_argument("--out", type=Path, default=Path("/tmp/smolscribe-verify"))
    parser.add_argument("keys", nargs="*")
    args = parser.parse_args()
    cols, rows = (int(n) for n in args.size.split("x"))
    home = make_home(args.home)
    args.out.mkdir(parents=True, exist_ok=True)
    try:
        with Terminal(home, (cols, rows)) as term:
            term.wait_for(START)
            steps = ["start", *args.keys]
            for index, key in enumerate(steps):
                if index:
                    term.press(key)
                term.settle(0.5)
                screen = term.text()
                (args.out / f"{index:02d}-{key.replace('+', '-')}.txt").write_text(screen + "\n", encoding="utf-8")
                print(f"── {index:02d} {key} " + "─" * 40 + f"\n{screen}\n")
    finally:
        shutil.rmtree(home.parent)
    print(f"Screens saved in {args.out}")


if __name__ == "__main__":
    main()
