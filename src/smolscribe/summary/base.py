import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

CHARS_PER_TOKEN = 4
MAX_PROMPT_SHARE = 0.8


@dataclass(frozen=True)
class Prompt:
    system: str
    user: str

    @property
    def estimated_tokens(self) -> int:
        return (len(self.system) + len(self.user)) // CHARS_PER_TOKEN


@dataclass(frozen=True)
class Summary:
    """`prompt_tokens` and `output_tokens` are the counts that the server gives, if it gives them."""

    text: str
    prompt_tokens: int | None = None
    output_tokens: int | None = None


class SummaryError(RuntimeError):
    """Raised when no summary is written. The old summary.md stays."""


class PromptTooLongError(SummaryError):
    pass


class Summariser(Protocol):
    model: str
    num_ctx: int

    def summarise(self, prompt: Prompt, on_text: Callable[[str], object] | None = None) -> Summary:
        """Calls `on_text` with each part of the reply as it arrives."""
        ...

    def complete_json(self, prompt: Prompt, schema: dict[str, Any]) -> str:
        """The reply as JSON text that matches the JSON schema `schema`."""
        ...


def check_fits(prompt: Prompt, num_ctx: int) -> None:
    limit = int(num_ctx * MAX_PROMPT_SHARE)
    estimate = prompt.estimated_tokens
    if estimate > limit:
        needed = math.ceil(estimate / MAX_PROMPT_SHARE)
        raise PromptTooLongError(
            f"The prompt is about {estimate} tokens, and llm.num_ctx {num_ctx} allows {limit}. "
            f"Set llm.num_ctx to {needed} or more, if your Mac has the memory for it."
        )
