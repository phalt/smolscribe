"""Linux capture through `parec` from pulseaudio-utils (D52). Works on PulseAudio, and on PipeWire through
pipewire-pulse. The mic records a PulseAudio source. The call records the monitor of the default sink.
"""

import os
import shutil
import subprocess
import threading
from collections.abc import Callable

from smolscribe.capture.base import DEFAULT_DEVICE, FrameSink, SourceInfo
from smolscribe.model import Check

DEFAULT_SOURCE = "@DEFAULT_SOURCE@"
MONITOR_SUFFIX = ".monitor"
READ_BYTES = 4096
START_TIMEOUT_S = 5.0
PACTL_TIMEOUT_S = 5.0
PACKAGE_FIX = "Install pulseaudio-utils"
SERVER_FIX = "Start PipeWire or PulseAudio"
MIC_FIX = "Connect a microphone, or pick one in Settings > Capture > Mic"

Pactl = Callable[..., str]


def pactl(*args: str) -> str:
    """`LC_ALL=C`, because `pactl list` translates its labels."""
    env = os.environ | {"LC_ALL": "C"}
    done = subprocess.run(
        ["pactl", *args], capture_output=True, text=True, env=env, timeout=PACTL_TIMEOUT_S, check=True
    )
    return done.stdout


class ParecSource:
    """Records one PulseAudio source with `parec`, at that source's own rate (D10)."""

    def __init__(self, resolve: Callable[[], tuple[str, str | None]]) -> None:
        self._resolve = resolve
        self._process: subprocess.Popen[bytes] | None = None
        self._thread: threading.Thread | None = None

    def start(self, sink: FrameSink) -> SourceInfo:
        source, warning = self._resolve()
        rates = source_rates()
        if source not in rates:
            raise RuntimeError(f"no PulseAudio source {source}")
        rate = rates[source]
        process = subprocess.Popen(
            parec_command(source, rate), stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL
        )
        assert process.stdout is not None
        self._process = process
        flowing = threading.Event()
        self._thread = threading.Thread(target=_pump, args=(process.stdout.fileno(), sink, flowing), daemon=True)
        self._thread.start()
        # A source that was idle can take half a second to send its first sample.
        if not flowing.wait(START_TIMEOUT_S) or process.poll() is not None:
            exited = process.poll() is not None
            assert process.stderr is not None
            error = process.stderr.read().decode(errors="replace").strip() if exited else ""
            self.stop()
            raise RuntimeError(f"parec did not start on {source}: {error or 'no audio'}")
        return SourceInfo(device=source, sample_rate=rate, warning=warning)

    def stop(self) -> None:
        if self._process is None:
            return
        self._process.terminate()
        try:
            self._process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()
        if self._thread is not None:
            self._thread.join()
        for pipe in (self._process.stdout, self._process.stderr):
            if pipe is not None:
                pipe.close()
        self._process = None
        self._thread = None


def parec_command(source: str, rate: int) -> list[str]:
    return [
        "parec", "--raw", "--format=s16le", "--channels=1", f"--rate={rate}", "--latency-msec=20", "-d", source,
    ]  # fmt: skip


def _pump(fd: int, sink: FrameSink, flowing: threading.Event) -> None:
    """Sends whole 16-bit samples only. A pipe read can end in the middle of one."""
    rest = b""
    while chunk := os.read(fd, READ_BYTES):
        data = rest + chunk
        whole = len(data) - len(data) % 2
        if whole:
            sink(data[:whole])
            flowing.set()
        rest = data[whole:]
    flowing.set()


def mic(device: str = DEFAULT_DEVICE) -> ParecSource:
    return ParecSource(lambda: named_or_default(device))


def call() -> ParecSource:
    return ParecSource(lambda: (default_sink() + MONITOR_SUFFIX, None))  # The name of @DEFAULT_MONITOR@.


def named_or_default(name: str, run: Pactl = pactl) -> tuple[str, str | None]:
    default = default_source(run)
    if name == DEFAULT_DEVICE:
        return default, None
    if name in input_devices(run):
        return name, None
    return default, f"No mic {name}. Recording {default}."


def server_info(run: Pactl = pactl) -> dict[str, str]:
    found: dict[str, str] = {}
    for line in run("info").splitlines():
        key, sep, value = line.partition(":")
        if sep:
            found[key.strip()] = value.strip()
    return found


def default_source(run: Pactl = pactl) -> str:
    return server_info(run).get("Default Source", DEFAULT_SOURCE)


def default_sink(run: Pactl = pactl) -> str:
    return server_info(run).get("Default Sink", "")


def source_rates(run: Pactl = pactl) -> dict[str, int]:
    """From `pactl list sources short`: index, name, driver, "s16le 2ch 48000Hz", state."""
    rates: dict[str, int] = {}
    for line in run("list", "sources", "short").splitlines():
        fields = line.split("\t")
        if len(fields) < 4:
            continue
        rate = fields[3].split()[-1].removesuffix("Hz") if fields[3].split() else ""
        if rate.isdigit():
            rates[fields[1]] = int(rate)
    return rates


def input_devices(run: Pactl = pactl) -> list[str]:
    try:
        names = source_rates(run)
    except (OSError, subprocess.SubprocessError):
        return []
    return [name for name in names if not name.endswith(MONITOR_SUFFIX)]


def speakers_on(run: Pactl = pactl) -> bool:
    """The active port of the default sink, for example `analog-output-speaker` or `analog-output-headphones`."""
    try:
        sink = default_sink(run)
        listing = run("list", "sinks")
    except (OSError, subprocess.SubprocessError):
        return False
    current = ""
    for line in listing.splitlines():
        key, _, value = line.strip().partition(":")
        if key == "Name":
            current = value.strip()
        elif key == "Active Port" and current == sink:
            return "speaker" in value.casefold()
    return False


def has_sound(source: str, seconds: float = 1.0) -> bool:
    """Records `seconds` of `source`. A muted mic gives zeros."""
    heard = threading.Event()
    recorder = ParecSource(lambda: (source, None))
    recorder.start(lambda pcm: heard.set() if any(pcm) else None)
    heard.wait(seconds)
    recorder.stop()
    return heard.is_set()


def mic_checks(name: str = DEFAULT_DEVICE, run: Pactl = pactl, sound: Callable[[str], bool] = has_sound) -> list[Check]:
    if shutil.which("parec") is None or shutil.which("pactl") is None:
        return [Check("Audio tools", "fail", "parec or pactl missing", PACKAGE_FIX)]
    try:
        info = server_info(run)
        source, warning = named_or_default(name, run)
        rates = source_rates(run)
    except (OSError, subprocess.SubprocessError):
        return [Check("Audio server", "fail", "Not running", SERVER_FIX)]
    found = [Check("Audio server", "ok", info.get("Server Name", "Running"))]
    if source.endswith(MONITOR_SUFFIX) or source not in rates:
        return [*found, Check("Microphone", "warn", "No microphone", MIC_FIX)]
    try:
        silent = not sound(source)
    except RuntimeError as error:
        return [*found, Check("Microphone", "warn", f"Does not start: {error}", MIC_FIX)]
    if silent:
        return [*found, Check("Microphone", "warn", "Silent", "Unmute the microphone")]
    if warning is not None:
        return [*found, Check("Microphone", "warn", warning, "Settings > Capture > Mic")]
    found.append(Check("Microphone", "ok", source))
    if speakers_on(run):
        found.append(Check("Output", "warn", "Speakers", "Use headphones"))
    return found


def monitor_checks(run: Pactl = pactl) -> list[Check]:
    try:
        sink = default_sink(run)
        rates = source_rates(run)
    except (OSError, subprocess.SubprocessError):
        return [Check("Call audio", "warn", "Not checked", SERVER_FIX)]
    if sink + MONITOR_SUFFIX in rates:
        return [Check("Call audio", "ok", sink + MONITOR_SUFFIX)]
    return [Check("Call audio", "warn", "No output monitor", "Pick an output device in the sound settings")]
