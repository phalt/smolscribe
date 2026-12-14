"""Runs the screens with sample data and no audio: `uv run python -m tests.tui.demo`."""

from smolscribe.tui.app import SmolscribeApp
from tests.tui import scenes
from tests.tui.fakes import FakeBackend


class DemoBackend(FakeBackend):
    def start(self, mode, consent):
        recording, warnings = super().start(mode, consent)
        (scenes.voice_note if mode == "voice_note" else scenes.meeting)(recording)
        recording.events.clear()
        return recording, warnings


if __name__ == "__main__":
    SmolscribeApp(DemoBackend(scenes.ROOT)).run()
