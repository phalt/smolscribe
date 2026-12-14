from importlib.metadata import version

__version__ = version("smolscribe")

from smolscribe import config  # noqa: E402
from smolscribe.api import Session, Transcriber, Utterance, render  # noqa: E402

__all__ = ["Session", "Transcriber", "Utterance", "__version__", "config", "render"]
