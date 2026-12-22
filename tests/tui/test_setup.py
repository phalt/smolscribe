import io
from pathlib import Path

import pytest
from rich.console import Console
from textual.widgets import OptionList, Static

from smolscribe.asr.catalog import CATALOG, VOICES
from smolscribe.model import Check
from smolscribe.tui.backend import LiveStatus
from smolscribe.tui.screens.dialogs import ConfirmDelete
from smolscribe.tui.screens.doctor import DoctorScreen
from smolscribe.tui.screens.models import ModelsScreen
from smolscribe.tui.screens.start import StartScreen
from smolscribe.tui.widgets.bar import TopBar
from tests.tui.fakes import FakeBackend, FakeDownload
from tests.tui.test_app import run

MODELS = (*CATALOG["parakeet-mlx"], *CATALOG["onnx-nemotron"])
V3, V2 = MODELS[0].repo, MODELS[1].repo


@pytest.fixture
def backend(tmp_path: Path) -> FakeBackend:
    return FakeBackend(tmp_path)


def text(widget: Static) -> str:
    console = Console(width=120, record=True, file=io.StringIO())
    console.print(widget.content)
    return console.export_text()


async def finish(pilot, app) -> None:
    await pilot.pause()
    await app.workers.wait_for_complete()
    await pilot.pause()


def test_doctor_shows_each_check_and_the_app_fix_for_the_model(backend: FakeBackend):
    backend.checks = [
        Check("Platform", "ok", "darwin-arm64"),
        Check("ASR model", "fail", "No model installed (parakeet-tdt-0.6b-v3)", "uvx --from huggingface-hub hf"),
    ]

    async def steps(pilot, app) -> None:
        await pilot.press("d")
        await finish(pilot, app)
        assert isinstance(app.screen, DoctorScreen)
        shown = text(app.screen.query_one("#checks", Static))
        assert "✓  Platform   darwin-arm64" in shown
        assert "✗  ASR model  No model installed (parakeet-tdt-0.6b-v3)" in shown
        assert "m: Models" in shown
        assert "uvx" not in shown
        backend.checks = [Check("Platform", "ok", "darwin-arm64")]
        await pilot.press("r")
        await finish(pilot, app)
        assert "ASR model" not in text(app.screen.query_one("#checks", Static))
        await pilot.press("escape")
        assert isinstance(app.screen, StartScreen)

    run(backend, steps)


def test_enter_on_a_model_on_disk_uses_it(backend: FakeBackend):
    backend.models.installed = {V3, V2}

    async def steps(pilot, app) -> None:
        await pilot.press("s")
        assert isinstance(app.screen, ModelsScreen)
        await pilot.press("down", "enter")
        assert backend.models.current == V2
        assert backend.models.downloads == []

    run(backend, steps)


def test_enter_on_a_missing_model_downloads_it_then_uses_it(backend: FakeBackend):
    backend.live = LiveStatus("off", "No model installed")

    async def steps(pilot, app) -> None:
        await pilot.press("s", "down", "enter")
        await finish(pilot, app)
        assert backend.models.downloads == [V2]
        assert backend.models.current == V2
        assert app.screen.query_one("#download").has_class("ended")
        assert "✓ Downloaded parakeet-tdt-0.6b-v2" in text(app.screen.query_one("#label", Static))
        backend.live = LiveStatus("on", "parakeet-tdt-0.6b-v2")
        await pilot.press("escape")
        assert isinstance(app.screen, StartScreen)
        assert "parakeet-tdt-0.6b-v2" in text(app.screen.query_one("#live", Static))

    run(backend, steps)


def test_escape_cancels_a_download_and_keeps_the_old_model(backend: FakeBackend):
    download = FakeDownload(MODELS[1].size, [1_000_000_000], hold=True)
    backend.models.next_download = download

    async def steps(pilot, app) -> None:
        await pilot.press("s", "down", "enter")
        await pilot.pause()
        assert download.shown.wait(2)
        assert app.screen.query_one("#download").has_class("on")
        assert "1.0 / 2.5 GB" in text(app.screen.query_one("#bytes", Static))
        await pilot.press("enter")
        assert backend.models.downloads == [V2]
        await pilot.press("escape")
        await finish(pilot, app)
        assert download.cancelled.is_set()
        assert backend.models.current == V3
        assert app.screen.query_one("#download").has_class("ended")
        assert "Cancelled parakeet-tdt-0.6b-v2" in text(app.screen.query_one("#label", Static))
        assert isinstance(app.screen, ModelsScreen)

    run(backend, steps)


def test_a_failed_download_says_so_and_keeps_the_old_model(backend: FakeBackend):
    backend.models.next_download = FakeDownload(MODELS[1].size, [], error="no network")

    async def steps(pilot, app) -> None:
        await pilot.press("s", "down", "enter")
        await finish(pilot, app)
        assert backend.models.current == V3
        assert "Download failed" in text(app.screen.query_one("#label", Static))
        assert [n.message for n in app._notifications] == ["no network"]
        await pilot.press("down", "enter")
        assert backend.models.downloads == [V2, MODELS[2].repo]

    run(backend, steps)


def test_the_models_screen_returns_whether_the_model_is_on_disk(backend: FakeBackend):
    backend.models.installed = set()
    results: list[bool] = []

    async def steps(pilot, app) -> None:
        app.push_screen(ModelsScreen(backend.models), results.append)
        await pilot.pause()
        assert app.screen.query_one(OptionList).option_count == len(MODELS) + 1
        await pilot.press("escape")
        assert results == [False]

    run(backend, steps)


def test_models_opens_from_the_doctor_and_the_checks_run_again(backend: FakeBackend):
    calls = []

    def doctor() -> list[Check]:
        calls.append(1)
        return [Check("Platform", "ok", "darwin-arm64")]

    backend.doctor = doctor  # type: ignore[method-assign]

    async def steps(pilot, app) -> None:
        await pilot.press("d")
        await finish(pilot, app)
        await pilot.press("m")
        assert isinstance(app.screen, ModelsScreen)
        await pilot.press("escape")
        await finish(pilot, app)
        assert isinstance(app.screen, DoctorScreen)
        assert len(calls) == 2

    run(backend, steps)


def footer_keys(app) -> set[str]:
    return {b.binding.action for b in app.screen.active_bindings.values() if b.binding.show and b.enabled}


def test_d_offers_delete_only_on_a_model_on_disk_that_is_not_in_use(backend: FakeBackend):
    backend.models.installed = {V3, V2}

    async def steps(pilot, app) -> None:
        await pilot.press("s")
        await pilot.pause()
        assert "delete" not in footer_keys(app)
        await pilot.press("d")
        assert isinstance(app.screen, ModelsScreen)
        await pilot.press("down")
        assert "delete" in footer_keys(app)
        await pilot.press("down")
        assert "delete" not in footer_keys(app)

    run(backend, steps)
    assert backend.models.deleted == []


def test_d_asks_first_and_n_keeps_the_model(backend: FakeBackend):
    backend.models.installed = {V3, V2}

    async def steps(pilot, app) -> None:
        await pilot.press("s", "down", "d")
        assert isinstance(app.screen, ConfirmDelete)
        await pilot.press("n")
        assert isinstance(app.screen, ModelsScreen)

    run(backend, steps)
    assert backend.models.deleted == []


def test_y_deletes_the_model_and_the_row_and_disk_total_change(backend: FakeBackend):
    backend.models.installed = {V3, V2}

    async def steps(pilot, app) -> None:
        await pilot.press("s")
        await pilot.pause()
        assert "On disk 5.0 GB" in text(app.screen.query_one(TopBar).query_one("#status", Static))
        await pilot.press("down", "d", "y")
        await pilot.pause()
        assert isinstance(app.screen, ModelsScreen)
        assert not app.screen.rows[1].installed
        assert "delete" not in footer_keys(app)
        assert "On disk 2.5 GB" in text(app.screen.query_one(TopBar).query_one("#status", Static))
        assert [n.message for n in app._notifications] == ["Deleted parakeet-tdt-0.6b-v2: 2.5 GB"]
        await pilot.press("escape")
        assert isinstance(app.screen, StartScreen)

    run(backend, steps)
    assert backend.models.deleted == [V2]
    assert backend.models.current == V3


def test_delete_is_off_while_a_download_runs(backend: FakeBackend):
    backend.models.installed = {V3, MODELS[3].repo}
    download = FakeDownload(MODELS[1].size, [1_000_000_000], hold=True)
    backend.models.next_download = download

    async def steps(pilot, app) -> None:
        await pilot.press("s", "down", "enter")
        assert download.shown.wait(2)
        await pilot.press("down", "down")
        assert "delete" not in footer_keys(app)
        await pilot.press("d")
        assert isinstance(app.screen, ModelsScreen)
        await pilot.press("escape")
        await finish(pilot, app)

    run(backend, steps)
    assert backend.models.deleted == []


def test_the_speaker_voices_model_downloads_without_changing_the_asr_model(backend: FakeBackend):
    async def steps(pilot, app) -> None:
        await pilot.press("s", *["down"] * len(MODELS), "enter")
        await finish(pilot, app)
        assert backend.models.downloads == [VOICES.repo]
        assert backend.models.current == V3
        assert "✓ Downloaded Speaker voices" in text(app.screen.query_one("#label", Static))
        assert "use" not in footer_keys(app)
        await pilot.press("enter")
        assert backend.models.downloads == [VOICES.repo]

    run(backend, steps)


def test_d_deletes_the_speaker_voices_model(backend: FakeBackend):
    backend.models.installed = {V3, VOICES.repo}

    async def steps(pilot, app) -> None:
        await pilot.press("s", *["down"] * len(MODELS), "d")
        assert isinstance(app.screen, ConfirmDelete)
        await pilot.press("y")

    run(backend, steps)
    assert backend.models.deleted == [VOICES.repo]
    assert backend.models.current == V3
