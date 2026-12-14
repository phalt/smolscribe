import sys
import types

import pytest

from smolscribe.asr import base


class Loaded:
    backend = "parakeet-mlx"

    def __init__(self, model: str = "default") -> None:
        self.model = model


@pytest.fixture
def adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    module = types.ModuleType("smolscribe.asr.parakeet")
    setattr(module, "ParakeetTranscriber", Loaded)  # noqa: B010
    monkeypatch.setitem(sys.modules, "smolscribe.asr.parakeet", module)


def test_the_parakeet_adapter_loads_with_the_hub_offline(adapter: None, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    assert base.open_transcriber("parakeet-mlx", "m").model == "m"
    assert base.os.environ["HF_HUB_OFFLINE"] == "1"


def test_an_offline_setting_in_the_shell_wins(adapter: None, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "0")
    base.open_transcriber("parakeet-mlx")
    assert base.os.environ["HF_HUB_OFFLINE"] == "0"
