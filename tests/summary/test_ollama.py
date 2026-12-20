import pytest

from smolscribe.summary.base import Prompt, SummaryError
from smolscribe.summary.ollama import OllamaSummariser, list_models
from tests.summary.fakes import FakeOllama, closed_port_url, fake_ollama, reply

PROMPT = Prompt(system="Summarise.", user="[00:01] Paul: we ship Nimbus on Friday")


def test_a_streamed_reply_gives_the_whole_text_and_the_token_counts():
    seen: list[str] = []
    with fake_ollama(FakeOllama(reply("**Decisions**\n", "- Ship Nimbus"))) as fake:
        summary = OllamaSummariser(fake.url + "/", "qwen2.5:14b", 16384).summarise(PROMPT, seen.append)
    assert summary.text == "**Decisions**\n- Ship Nimbus"
    assert (summary.prompt_tokens, summary.output_tokens) == (120, 30)
    assert seen == ["**Decisions**\n", "- Ship Nimbus"]


def test_the_request_sets_num_ctx_and_turns_off_silent_truncation():
    with fake_ollama(FakeOllama(reply("ok"))) as fake:
        OllamaSummariser(fake.url, "qwen2.5:14b", 16384).summarise(PROMPT)
    [request] = fake.requests
    assert request == {
        "path": "/api/chat",
        "model": "qwen2.5:14b",
        "messages": [
            {"role": "system", "content": "Summarise."},
            {"role": "user", "content": "[00:01] Paul: we ship Nimbus on Friday"},
        ],
        "stream": True,
        "truncate": False,
        "shift": False,
        "options": {"num_ctx": 16384},
    }


def test_ollama_down_is_a_summary_error():
    with pytest.raises(SummaryError, match="cannot reach Ollama at http://127.0.0.1:"):
        OllamaSummariser(closed_port_url(), "m", 4096).summarise(PROMPT)


def test_a_missing_model_gives_the_pull_command():
    with (
        fake_ollama(FakeOllama([{"error": "model 'nope' not found"}], status=404)) as fake,
        pytest.raises(SummaryError, match="ollama pull nope"),
    ):
        OllamaSummariser(fake.url, "nope", 4096).summarise(PROMPT)


def test_another_http_error_shows_the_ollama_message():
    with (
        fake_ollama(FakeOllama([{"error": "the input length exceeds the context length"}], status=500)) as fake,
        pytest.raises(SummaryError, match="HTTP 500: the input length exceeds the context length"),
    ):
        OllamaSummariser(fake.url, "m", 4096).summarise(PROMPT)


def test_a_prompt_over_the_context_asks_for_a_larger_num_ctx():
    message = "the prompt is longer than the context length currently available to the model; shorten the prompt"
    with (
        fake_ollama(FakeOllama([{"error": message}], status=400)) as fake,
        pytest.raises(SummaryError, match=r"HTTP 400: the prompt is longer .*\. Set a larger llm.num_ctx\.$"),
    ):
        OllamaSummariser(fake.url, "m", 512).summarise(PROMPT)


def test_an_error_line_in_the_stream_stops_the_summary():
    lines = [{"message": {"content": "half"}, "done": False}, {"error": "the model failed to generate a response"}]
    with (
        fake_ollama(FakeOllama(lines)) as fake,
        pytest.raises(SummaryError, match="the model failed to generate a response"),
    ):
        OllamaSummariser(fake.url, "m", 4096).summarise(PROMPT)


def test_a_stream_without_done_is_not_a_summary():
    with (
        fake_ollama(FakeOllama([{"message": {"content": "half"}, "done": False}])) as fake,
        pytest.raises(SummaryError, match="stopped before it was complete"),
    ):
        OllamaSummariser(fake.url, "m", 4096).summarise(PROMPT)


def test_a_full_context_is_not_a_summary():
    with (
        fake_ollama(FakeOllama(reply("cut off", done_reason="length"))) as fake,
        pytest.raises(SummaryError, match="filled the context of 4096 tokens"),
    ):
        OllamaSummariser(fake.url, "m", 4096).summarise(PROMPT)


def test_an_empty_reply_is_not_a_summary():
    with fake_ollama(FakeOllama(reply())) as fake, pytest.raises(SummaryError, match="empty summary"):
        OllamaSummariser(fake.url, "m", 4096).summarise(PROMPT)


def test_the_request_ignores_a_proxy_in_the_environment(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("http_proxy", closed_port_url())
    monkeypatch.setenv("HTTP_PROXY", closed_port_url())
    with fake_ollama(FakeOllama(reply("ok"))) as fake:
        assert OllamaSummariser(fake.url, "m", 4096).summarise(PROMPT).text == "ok"


def test_list_models_gives_the_sorted_names_from_api_tags():
    tags = {"models": [{"name": "qwen2.5:14b"}, {"name": "llama3.2:3b"}, {"model": "no-name"}]}
    with fake_ollama(FakeOllama(tags=tags)) as fake:
        assert list_models(fake.url + "/") == ["llama3.2:3b", "qwen2.5:14b"]
    assert fake.requests == [{"path": "/api/tags"}]


def test_list_models_with_ollama_down_is_a_summary_error():
    with pytest.raises(SummaryError, match="Ollama is not running at"):
        list_models(closed_port_url())
