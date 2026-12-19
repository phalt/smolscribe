import json
import platform as py_platform
import shutil
import urllib.request
from collections.abc import Callable
from pathlib import Path

from smolscribe import config, platform
from smolscribe.asr import cache
from smolscribe.capture.base import CHECKS
from smolscribe.model import Check

MIN_MACOS = (14, 2)
"""Core Audio process taps (D1)."""
MIN_FREE_BYTES = 1_000_000_000
"""About 1.4 hours of a meeting: two mono 16-bit tracks at 48 kHz use about 700 MB an hour."""
OLLAMA_TIMEOUT_S = 2.0

FetchJson = Callable[[str], object]


def run(settings: config.Config) -> list[Check]:
    profile = platform.profile()
    found = [check_platform(platform.machine(), profile)]
    if profile is None or found[0].status == "fail":
        return found
    found += SYSTEM_CHECKS.get(profile.system, list)()
    for name in profile.sources.values():
        found += CHECKS[name](settings.capture.mic_device)
    found.append(check_disk(settings.general.sessions_path, _free_bytes_near(settings.general.sessions_path)))
    found += cache.checks(settings.asr.model)
    found.append(check_ollama(settings.llm, _fetch_json))
    found.append(check_ask(settings.llm, settings.ask, _fetch_json))
    return found


def blocking(checks: list[Check]) -> bool:
    return any(check.status == "fail" for check in checks)


def check_platform(found: str, profile: platform.Profile | None) -> Check:
    if profile is None:
        return Check("Platform", "fail", f"{found} is not supported", "Use a Mac with Apple silicon or Linux x86_64")
    return Check("Platform", "ok", found)


def _macos_checks() -> list[Check]:
    return [check_macos(py_platform.mac_ver()[0])]


SYSTEM_CHECKS: dict[str, Callable[[], list[Check]]] = {"darwin": _macos_checks}


def check_macos(version: str) -> Check:
    try:
        parts = tuple(int(part) for part in version.split("."))
    except ValueError:
        parts = ()
    if not parts:
        return Check("macOS", "fail", "Unknown version", "Update to macOS 14.2 or later")
    if parts < MIN_MACOS:
        return Check("macOS", "fail", version, "Update to macOS 14.2 or later")
    return Check("macOS", "ok", version)


def check_disk(folder: Path, free: int) -> Check:
    gb = f"{free / 1e9:.0f} GB free" if free >= 10e9 else f"{free / 1e9:.1f} GB free"
    if free < MIN_FREE_BYTES:
        return Check("Disk", "warn", gb, f"Free space for {folder}")
    return Check("Disk", "ok", gb)


def check_ollama(llm: config.LlmConfig, fetch: FetchJson) -> Check:
    """The summary is optional, so Ollama only warns (handoff 13)."""
    if not llm.enabled:
        return Check("Ollama", "info", "Off")
    try:
        tags = fetch(f"{llm.base_url.rstrip('/')}/api/tags")
    except (OSError, ValueError):
        return Check("Ollama", "warn", f"Not running at {llm.base_url}", "ollama serve")
    names = {entry.get("name") for entry in tags.get("models", [])} if isinstance(tags, dict) else set()
    if llm.model in names or f"{llm.model}:latest" in names:
        return Check("Ollama", "ok", llm.model)
    return Check("Ollama", "warn", f"No model {llm.model}", f"ollama pull {llm.model}")


def check_ask(llm: config.LlmConfig, ask: config.AskConfig, fetch: FetchJson) -> Check:
    """Ask (D57) needs the summary model and an embedding model. It is optional, so it only warns."""
    if not llm.model:
        return Check("Ask", "info", "Off")
    try:
        tags = fetch(f"{llm.base_url.rstrip('/')}/api/tags")
    except (OSError, ValueError):
        return Check("Ask", "warn", f"Ollama not running at {llm.base_url}", "ollama serve")
    names = {entry.get("name") for entry in tags.get("models", [])} if isinstance(tags, dict) else set()
    model = ask.embed_model
    if model in names or f"{model}:latest" in names:
        return Check("Ask", "ok", model)
    return Check("Ask", "warn", f"No model {model}", f"ollama pull {model}")


def _free_bytes_near(folder: Path) -> int:
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    return shutil.disk_usage(folder).free


def _fetch_json(url: str) -> object:
    # Ollama is local, so a proxy in the shell must not get the request.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=OLLAMA_TIMEOUT_S) as response:
        return json.load(response)
