"""Simulated recording screen with the mascot in the corner. Spike only.

Nothing records. A timer plays sample transcript lines and moves through the
phases smolscribe will have: recording, paused, transcribing, summarising, done.
The pet's action follows the phase, like a Tamagotchi.
"""

from typing import ClassVar

from mascot import PALETTES, frame_at, render
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Footer, RichLog, Static

PET, COLOUR = "mochi", "violet"
PAL = PALETTES[COLOUR]
MUTED, DIM, FG = "#a3a9b3", "#6b717c", "#eceef1"

# Sample conversation. "You" is the mic channel, "Them" is system audio.
LINES = [
    ("Them", "Morning. Shall we start with the release?"),
    ("You", "Yes. The export fix is merged, it just needs a review."),
    ("Them", "I can take that after lunch."),
    ("You", "Great. And the Safari bug?"),
    ("Them", "Still on it. It's the blob URL thing again."),
    ("You", "OK. Let's ship the rest on Thursday and leave Safari for next week."),
    ("Them", "Works for me. I'll write it up in the channel."),
    ("You", "Thanks. Anything else before we wrap?"),
    ("Them", "Just a reminder that the retro moved to Friday."),
]
SPEAK_TICKS, GAP_TICKS = 22, 12  # 0.1 s ticks per line, and silence between lines


def clock(ticks: int) -> str:
    s = ticks // 10
    return f"{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02}"


class SessionScreen(Screen):
    CSS = """
    SessionScreen { background: #08090b; layout: vertical; }
    #top { height: 1; padding: 0 2; background: #121418; }
    #title { width: 1fr; color: #eceef1; }
    #status { width: auto; }
    #body { height: 1fr; padding: 1 2 0 2; }
    #log, #log:focus { width: 1fr; background: #08090b; border: none; scrollbar-size: 0 0; }
    #side { width: auto; height: 1fr; }
    #gap { height: 1fr; }
    #pet { width: auto; height: auto; }
    #bar { height: 1; padding: 0 2; background: #0e1013; }
    Footer { background: #0e1013; }
    """
    BINDINGS: ClassVar = [
        Binding("space", "note", "Note"),
        Binding("p", "pause", "Pause"),
        Binding("s", "stop", "Stop"),
        Binding("r", "restart", "Restart"),
        Binding("g", "app.pop_screen", "Gallery"),
    ]

    def compose(self) -> ComposeResult:
        with Horizontal(id="top"):
            yield Static("smolscribe · Weekly sync", id="title")
            yield Static(id="status")
        with Horizontal(id="body"):
            log = RichLog(id="log", wrap=True, auto_scroll=True)
            log.can_focus = False
            yield log
            with Vertical(id="side"):
                yield Static(id="gap")
                yield Static(id="pet")
        yield Static(id="bar")
        yield Footer()

    def on_mount(self) -> None:
        self.action_restart()
        self.set_interval(0.1, self._tick)

    # --- Actions bound to keys -------------------------------------------------

    def action_restart(self) -> None:
        self.phase, self.tick, self.rec, self.line, self.pct = "recording", 0, 0, 0, 0
        self.log_widget.clear()
        self._draw()

    def action_note(self) -> None:
        if self.phase == "recording":
            self.log_widget.write(Text.assemble((f"{clock(self.rec)}  ", DIM), ("▸ note", PAL["B"])))

    def action_pause(self) -> None:
        if self.phase in ("recording", "paused"):
            self.phase = "paused" if self.phase == "recording" else "recording"
            word = "Paused, off the record" if self.phase == "paused" else "Resumed"
            self.log_widget.write(Text(f"{clock(self.rec)}  ‖ {word}", DIM))

    def action_stop(self) -> None:
        if self.phase in ("recording", "paused"):
            self.phase, self.pct = "transcribing", 0
            self.log_widget.write(Text(f"{clock(self.rec)}  ■ Stopped. Transcribing locally.", DIM))

    # --- Simulation ------------------------------------------------------------

    @property
    def log_widget(self) -> RichLog:
        return self.query_one("#log", RichLog)

    def _tick(self) -> None:
        self.tick += 1
        if self.phase == "recording":
            self._record_step()
        elif self.phase == "transcribing":
            self.pct += 1
            if self.pct >= 100:
                self.phase, self.pct = "summarising", 0
        elif self.phase == "summarising":
            self.pct += 2
            if self.pct >= 100:
                self.phase = "done"
                self.log_widget.write(Text("Saved Meetings/2026-12-13 Weekly sync.md", PAL["B"]))
        self._draw()

    def _record_step(self) -> None:
        self.rec += 1
        cycle = SPEAK_TICKS + GAP_TICKS
        if self.line < len(LINES) and self.rec % cycle == SPEAK_TICKS:
            who, words = LINES[self.line]
            colour = PAL["B"] if who == "You" else MUTED
            stamp = (f"{clock(self.rec)}  ", DIM)
            self.log_widget.write(Text.assemble(stamp, (f"{who}: ", f"bold {colour}"), (words, FG)))
            self.line += 1

    def _speaking(self) -> bool:
        cycle = SPEAK_TICKS + GAP_TICKS
        return self.line < len(LINES) and self.rec % cycle < SPEAK_TICKS

    def _pet_action(self) -> str:
        match self.phase:
            case "recording":
                return "listening" if self._speaking() else "idle"
            case "paused":
                return "sleeping"
            case "transcribing":
                return "writing"
            case "summarising":
                return "thinking"
            case _:
                return "done"

    def _status(self) -> Text:
        match self.phase:
            case "recording":
                return Text.assemble(("● ", "#fb7185"), (f"REC {clock(self.rec)}", FG))
            case "paused":
                return Text(f"‖ PAUSED {clock(self.rec)}", MUTED)
            case "transcribing":
                return Text(f"transcribing {self.pct}%", PAL["B"])
            case "summarising":
                return Text(f"summarising {self.pct}%", PAL["B"])
            case _:
                return Text("✓ saved", PAL["B"])

    def _draw(self) -> None:
        frame = frame_at(self._pet_action(), self.tick)
        self.query_one("#pet", Static).update(render(PET, frame, COLOUR, "half-block"))
        self.query_one("#status", Static).update(self._status())
        meter = "▁▃▅▇▅▃▂" if self._speaking() and self.phase == "recording" else "▁▁▁▁▁▁▁"
        bar = Text.assemble(
            render(PET, frame, COLOUR, "text face"),
            ("   mic ", DIM),
            (meter, PAL["B"]),
            ("   sys ", DIM),
            (meter[::-1], MUTED),
        )
        self.query_one("#bar", Static).update(bar)
