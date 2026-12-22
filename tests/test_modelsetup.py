from dataclasses import replace
from pathlib import Path

import pytest

from smolscribe import api, config, platform
from smolscribe.asr.catalog import CATALOG, VOICES
from smolscribe.modelsetup import ModelSetup

MODELS = CATALOG["parakeet-mlx"]
V3, V2 = MODELS[0].repo, MODELS[1].repo
NEMOTRON = CATALOG["onnx-nemotron"][0].repo


def test_options_mark_the_models_on_disk():
    setup = ModelSetup(config.load(), on_disk=lambda repo: repo == V2)
    expected = (*MODELS, *CATALOG["onnx-nemotron"], VOICES)
    assert [(m.repo, m.installed) for m in setup.options()] == [(m.repo, m.repo == V2) for m in expected]
    assert setup.current == V3
    assert not setup.ready()


def test_a_model_from_the_config_that_the_catalog_lacks_is_listed_last():
    settings = config.load()
    settings = replace(settings, asr=replace(settings.asr, model="me/my-parakeet"))
    options = ModelSetup(settings, on_disk=lambda repo: True).options()
    assert options[-2].repo == "me/my-parakeet"
    assert options[-2].name == "my-parakeet"
    assert options[-2].size == 0
    assert options[-1] == replace(VOICES, installed=True)


def test_options_list_the_backend_in_use_first_then_the_other_backends_of_this_computer(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(platform, "machine", lambda: platform.LINUX.machine)
    settings = config.load()
    settings = replace(settings, asr=replace(settings.asr, backend="onnx-nemotron", model=NEMOTRON))
    onnx = CATALOG["onnx-parakeet"][0].repo
    assert [m.repo for m in ModelSetup(settings, on_disk=lambda repo: False).options()] == [NEMOTRON, onnx, VOICES.repo]


def test_use_saves_the_model_to_the_config(tmp_path: Path):
    changed = []
    setup = ModelSetup(config.load(tmp_path), on_change=changed.append, config_dir=tmp_path)
    setup.use(V2)
    assert config.load(tmp_path).asr.model == V2
    assert [c.asr.model for c in changed] == [V2]
    setup.use(V2)
    assert len(changed) == 1


def test_use_saves_the_backend_of_a_model_from_another_backend(tmp_path: Path):
    setup = ModelSetup(config.load(tmp_path), config_dir=tmp_path)
    setup.use(NEMOTRON)
    assert (config.load(tmp_path).asr.backend, config.load(tmp_path).asr.model) == ("onnx-nemotron", NEMOTRON)
    setup.use(V2)
    assert (config.load(tmp_path).asr.backend, config.load(tmp_path).asr.model) == ("parakeet-mlx", V2)


def test_the_recordings_backend_uses_the_new_model(home: Path):
    recordings = api.Recordings(config.load())
    recordings.models.use(V2)
    assert recordings.settings.asr.model == V2
    assert recordings.live_status().state == "off"
    assert config.load().asr.model == V2


def test_delete_removes_a_model_that_is_not_in_use():
    removed = []
    setup = ModelSetup(config.load(), remove=lambda repo: removed.append(repo) or 7)
    assert setup.delete(V2) == 7
    assert removed == [V2]


def test_delete_refuses_the_model_in_use():
    removed = []
    setup = ModelSetup(config.load(), remove=lambda repo: removed.append(repo) or 0)
    with pytest.raises(ValueError, match="in use"):
        setup.delete(V3)
    assert removed == []


def test_use_leaves_the_config_alone_for_the_voices_model(tmp_path: Path):
    changed = []
    ModelSetup(config.load(tmp_path), on_change=changed.append, config_dir=tmp_path).use(VOICES.repo)
    assert changed == []
    assert config.load(tmp_path).asr.model == V3
