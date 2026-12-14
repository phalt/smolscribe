"""Stands in for `python -m smolscribe.asr.download` in tests. Run as `python download_child.py FOLDER MODE`."""

import json
import sys
import time
from pathlib import Path


def say(**message: object) -> None:
    print(json.dumps(message), flush=True)


folder, mode = Path(sys.argv[1]), sys.argv[2]
say(folder=str(folder))
say(total=100)
say(done=40)
if mode == "hold":
    (folder / "blobs" / "abc.1234.incomplete").write_bytes(b"part")
    say(done=50)
    time.sleep(30)
if mode == "fail":
    print("Traceback (most recent call last):\nhuggingface_hub.errors.DryRunError: no network", file=sys.stderr)
    sys.exit(1)
say(done=100)
say(path=str(folder / "snapshots" / "x"))
