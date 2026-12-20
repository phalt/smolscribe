import json
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from typing import Any

from smolscribe.summary.base import Prompt, Summary, SummaryError

TIMEOUT_S = 600.0
"""Seconds with no new bytes before smolscribe stops waiting. A long prompt can take minutes before the first word."""

# The transcript never goes through a proxy, also when the shell sets HTTP_PROXY.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class OllamaSummariser:
    def __init__(self, base_url: str, model: str, num_ctx: int, timeout_s: float = TIMEOUT_S) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.num_ctx = num_ctx
        self.timeout_s = timeout_s

    def summarise(self, prompt: Prompt, on_text: Callable[[str], object] | None = None) -> Summary:
        return self._chat(self.request_body(prompt), on_text)

    def complete_json(self, prompt: Prompt, schema: dict[str, Any]) -> str:
        """Ollama's `format` takes a JSON schema and makes the reply match it (structured outputs)."""
        return self._chat({**self.request_body(prompt), "format": schema}).text

    def _chat(self, body: dict[str, Any], on_text: Callable[[str], object] | None = None) -> Summary:
        request = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with _OPENER.open(request, timeout=self.timeout_s) as response:
                return self._read(response, on_text)
        except urllib.error.HTTPError as error:
            raise SummaryError(self._http_error(error)) from error
        except (urllib.error.URLError, OSError) as error:
            reason = error.reason if isinstance(error, urllib.error.URLError) else error
            raise SummaryError(
                f"smolscribe cannot reach Ollama at {self.base_url} ({reason}). Start Ollama, or set llm.base_url."
            ) from error

    def request_body(self, prompt: Prompt) -> dict[str, Any]:
        """`truncate` and `shift` false make Ollama fail when the context is full. With the defaults, it drops
        text from the prompt or the reply and does not say so.
        """
        return {
            "model": self.model,
            "messages": [{"role": "system", "content": prompt.system}, {"role": "user", "content": prompt.user}],
            "stream": True,
            "truncate": False,
            "shift": False,
            "options": {"num_ctx": self.num_ctx},
        }

    def _read(self, lines: Iterable[bytes], on_text: Callable[[str], object] | None) -> Summary:
        """Each line is one JSON object. The last one has `done: true`. An error after the first line comes as a
        line with `error`, because the HTTP status is already sent.
        """
        parts: list[str] = []
        for line in lines:
            if not line.strip():
                continue
            try:
                chunk = json.loads(line)
            except ValueError as error:
                raise SummaryError(f"Ollama sent a line that is not JSON: {line[:200]!r}") from error
            if "error" in chunk:
                raise SummaryError(f"Ollama stopped with an error: {chunk['error']}")
            text = chunk.get("message", {}).get("content", "")
            if text:
                parts.append(text)
                if on_text is not None:
                    on_text(text)
            if chunk.get("done"):
                return self._finish(chunk, "".join(parts))
        raise SummaryError("The Ollama reply stopped before it was complete. smolscribe wrote no summary.")

    def _finish(self, final: dict[str, Any], text: str) -> Summary:
        if final.get("done_reason") == "length":
            raise SummaryError(
                f"The summary filled the context of {self.num_ctx} tokens before it was complete. "
                "Set a larger llm.num_ctx."
            )
        if not text.strip():
            raise SummaryError(f"The model {self.model} sent an empty summary.")
        return Summary(text, final.get("prompt_eval_count"), final.get("eval_count"))

    def _http_error(self, error: urllib.error.HTTPError) -> str:
        try:
            body = json.loads(error.read())
        except (ValueError, OSError):
            body = None
        message = body.get("error", "") if isinstance(body, dict) else ""
        if error.code == 404:
            return f"Ollama does not have the model {self.model}. Download it with: ollama pull {self.model}"
        text = f"Ollama answered HTTP {error.code}: {message or error.reason}"
        if "context length" in message:
            text += ". Set a larger llm.num_ctx."
        return text


TAGS_TIMEOUT_S = 3.0


def list_models(base_url: str, timeout_s: float = TAGS_TIMEOUT_S) -> list[str]:
    """Raises SummaryError when Ollama does not answer."""
    url = f"{base_url.rstrip('/')}/api/tags"
    try:
        with _OPENER.open(url, timeout=timeout_s) as response:
            tags = json.load(response)
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise SummaryError(f"Ollama is not running at {base_url}") from error
    models = tags.get("models", []) if isinstance(tags, dict) else []
    return sorted({entry["name"] for entry in models if isinstance(entry, dict) and isinstance(entry.get("name"), str)})


EMBED_TIMEOUT_S = 120.0


def embed(base_url: str, model: str, texts: list[str], timeout_s: float = EMBED_TIMEOUT_S) -> list[list[float]]:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/embed",
        data=json.dumps({"model": model, "input": texts}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with _OPENER.open(request, timeout=timeout_s) as response:
            body = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise SummaryError(
                f"Ollama does not have the model {model}. Download it with: ollama pull {model}"
            ) from error
        raise SummaryError(f"Ollama answered HTTP {error.code}: {error.reason}") from error
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise SummaryError(f"Ollama is not running at {base_url}") from error
    vectors = body.get("embeddings") if isinstance(body, dict) else None
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise SummaryError(f"Ollama sent no embeddings for the model {model}")
    return vectors
