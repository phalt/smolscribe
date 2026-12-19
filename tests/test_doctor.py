import json
from dataclasses import replace

import pytest
from typer.testing import CliRunner

from smolscribe import cli, config, doctor, platform
from smolscribe.model import Check


@pytest.fixture
def llm() -> config.LlmConfig:
    """The shipped defaults. It runs after the `home` fixture, so it never reads the real config."""
    return config.load().llm


@pytest.mark.parametrize(
    ("version", "status"), [("27.2.1", "ok"), ("14.2", "ok"), ("14.1.2", "fail"), ("13", "fail"), ("", "fail")]
)
def test_macos_needs_14_2_for_the_tap(version: str, status: str):
    assert doctor.check_macos(version).status == status


def test_the_mac_and_linux_pass_and_other_machines_fail():
    assert doctor.check_platform("darwin-arm64", platform.MAC).status == "ok"
    assert doctor.check_platform("linux-x86_64", platform.LINUX) == Check("Platform", "ok", "linux-x86_64")
    assert doctor.check_platform("darwin-x86_64", None) == Check(
        "Platform", "fail", "darwin-x86_64 is not supported", "Use a Mac with Apple silicon or Linux x86_64"
    )


def test_low_disk_space_warns(tmp_path):
    assert doctor.check_disk(tmp_path, 212_000_000_000) == Check("Disk", "ok", "212 GB free")
    assert doctor.check_disk(tmp_path, 800_000_000).status == "warn"


def test_ollama_is_not_checked_when_the_summary_is_off(llm: config.LlmConfig):
    def fetch(url: str) -> object:
        raise AssertionError("no request when the summary is off")

    assert doctor.check_ollama(llm, fetch) == Check("Ollama", "info", "Off")


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({"models": [{"name": "qwen2.5:14b"}]}, Check("Ollama", "ok", "qwen2.5:14b")),
        (
            {"models": [{"name": "llama3:latest"}]},
            Check("Ollama", "warn", "No model qwen2.5:14b", "ollama pull qwen2.5:14b"),
        ),
        (
            OSError("connection refused"),
            Check("Ollama", "warn", "Not running at http://localhost:11434", "ollama serve"),
        ),
    ],
)
def test_ollama_needs_the_server_and_the_model(tags, expected, llm: config.LlmConfig):
    def fetch(url: str) -> object:
        assert url == "http://localhost:11434/api/tags"
        if isinstance(tags, Exception):
            raise tags
        return json.loads(json.dumps(tags))

    assert doctor.check_ollama(replace(llm, enabled=True, model="qwen2.5:14b"), fetch) == expected


def test_a_latest_tag_matches_a_bare_model_name(llm: config.LlmConfig):
    llm = replace(llm, enabled=True, model="llama3")
    assert doctor.check_ollama(llm, lambda url: {"models": [{"name": "llama3:latest"}]}).status == "ok"


def test_another_platform_stops_after_the_platform_check(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(doctor.platform, "machine", lambda: "linux-aarch64")
    checks = doctor.run(config.load())
    assert [c.name for c in checks] == ["Platform"]
    assert doctor.blocking(checks)


def test_linux_skips_the_macos_check(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(doctor.platform, "machine", lambda: "linux-x86_64")
    monkeypatch.setattr(
        doctor,
        "CHECKS",
        {
            "pulse": lambda device: [Check("Microphone", "ok", device)],
            "pulse-monitor": lambda device: [Check("Call audio", "ok", "Monitor")],
        },
    )
    monkeypatch.setattr(doctor.cache, "model_on_disk", lambda model: True)
    names = [c.name for c in doctor.run(config.load())]
    assert names[:3] == ["Platform", "Microphone", "Call audio"]
    assert "macOS" not in names


def test_the_mac_runs_each_adapter_check(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(doctor.platform, "machine", lambda: "darwin-arm64")
    monkeypatch.setattr(doctor.py_platform, "mac_ver", lambda: ("27.2.1", ("", "", ""), "arm64"))
    monkeypatch.setattr(
        doctor,
        "CHECKS",
        {
            "sounddevice": lambda device: [Check("Microphone", "warn", f"Silent {device}")],
            "coreaudio-tap": lambda device: [Check("System audio", "info", "Not checked")],
        },
    )
    monkeypatch.setattr(doctor.cache, "model_on_disk", lambda model: False)
    checks = doctor.run(config.load())
    assert [(c.name, c.status) for c in checks] == [
        ("Platform", "ok"),
        ("macOS", "ok"),
        ("Microphone", "warn"),
        ("System audio", "info"),
        ("Disk", "ok"),
        ("ASR model", "fail"),
        ("Ollama", "info"),
        ("Ask", "info"),
    ]
    assert checks[2].value == "Silent default"
    assert checks[5].fix.startswith("uvx --from huggingface-hub hf download mlx-community/parakeet-tdt-0.6b-v3")
    assert doctor.blocking(checks)


def test_the_command_prints_each_check_and_fails_on_a_blocking_one(monkeypatch: pytest.MonkeyPatch):
    found = [Check("Platform", "ok", "darwin-arm64"), Check("ASR model", "fail", "No model installed", "hf download x")]
    monkeypatch.setattr(doctor, "run", lambda settings: found)
    result = CliRunner().invoke(cli.app, ["doctor"])
    assert result.exit_code == 1
    assert result.output == ("✓ Platform   darwin-arm64\n✗ ASR model  No model installed\n             hf download x\n")


def test_warnings_do_not_fail_the_command(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(doctor, "run", lambda settings: [Check("Microphone", "warn", "Silent", "System Settings")])
    assert CliRunner().invoke(cli.app, ["doctor"]).exit_code == 0


def test_ask_needs_the_embedding_model(llm: config.LlmConfig):
    ask = config.AskConfig()
    assert doctor.check_ask(llm, ask, lambda url: {}) == Check("Ask", "info", "Off")
    llm = replace(llm, model="gemma4:e4b")
    tags = {"models": [{"name": "gemma4:e4b"}]}
    assert doctor.check_ask(llm, ask, lambda url: tags) == Check(
        "Ask", "warn", "No model embeddinggemma", "ollama pull embeddinggemma"
    )
    tags["models"].append({"name": "embeddinggemma:latest"})
    assert doctor.check_ask(llm, ask, lambda url: tags) == Check("Ask", "ok", "embeddinggemma")
