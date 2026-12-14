from importlib.metadata import version

__version__ = version("smolscribe")

from smolscribe import config  # noqa: E402
from smolscribe.api import (  # noqa: E402
    Session,
    Summariser,
    Summary,
    SummaryError,
    Transcriber,
    Utterance,
    render,
    summarise,
    write,
)

__all__ = [
    "Session",
    "Summariser",
    "Summary",
    "SummaryError",
    "Transcriber",
    "Utterance",
    "__version__",
    "config",
    "render",
    "summarise",
    "write",
]
