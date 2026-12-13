# Handoff: `smolscribe`

> Original handoff from Paul, kept verbatim as the baseline. Where it differs from [decisions.md](decisions.md), decisions.md wins.

**Tagline:** Tiny TUI transcriber that writes template notes from speech.
**Repo:** github.com/phalt/smolscribe
**Docs site:** smolscribe.dev (owned by Paul. Point DNS at the docs host when it's ready)
**Owner:** Paul (GitHub: phalt). Personal tool, to be open-sourced under MIT (confirm before the first commit).
**PyPI:** `smolscribe` (not yet confirmed free. The PyPI check was blocked by a bot challenge. Re-check before publishing)
**Command:** `smolscribe`
**Target machine (v1):** Apple Silicon Mac. Terminal-first. Python 3.12+ managed with `uv`.
**Philosophy:** Hyper-personal software and mini tools (HYPS). Small, plain files as the source of truth, no plugin system, no speculative features. Stop when it stops being fun.
**Inspiration:** Taccuino (github.com/PitBosch/taccuino). Borrowed ideas: dual-channel capture (mic and system audio), local transcription, Markdown output into a vault. Taccuino hands note-writing to a coding agent at call end. `smolscribe` is deterministic: the user chooses the destination, the template, and the config. Do not copy Taccuino's code.

---

## 1. Goal

Capture both sides of a meeting (the user's mic and the system audio from the call) on a Mac. Let the user annotate live in a rich TUI, with each note stamped with its audio offset. After the meeting, transcribe locally, merge the notes into the transcript at the right points, let the user review and label speakers, optionally generate a local LLM summary, and write a Markdown note into an Obsidian vault using a template.

### Non-goals for v1
- Live (streaming) transcription during the meeting. Transcription runs after stop.
- Cloud APIs. Everything runs locally.
- Multi-user or shared use.
- Speaker diarisation beyond the two channels (`you` and `them`). Named people are assigned by hand.
- Obsidian CLI writer (phase 2+). Direct file writer only in v1.
- A plugin system. Adapters and backends are internal protocols with in-code registries, not plugins.
- Linux support. Planned for 2.0 (see section 19). v1 contains the adapter seams but no Linux implementation.
- Windows support. Not planned. The installer exits with a clear message on Windows.

---

## 2. User requirements (confirmed)

| Topic | Decision |
|---|---|
| Audio scope | Mic and system audio from v1. Mic-only is not useful, because the user needs both sides. |
| Transcription timing | Post-meeting batch. No live ASR. |
| Speaker identity | Per-meeting roster, labelled by hand in review. Global people list for autocomplete (nice to have). |
| Annotations | Taken live during recording. Inserted into the transcript at the right timestamp, as Markdown callouts or a "Key points" section with timestamp links. Notes should sit at the right point in the timeline. |
| Meeting types | Configurable profiles (1:1, standup, planning, and so on). Each has its own template, folder, and summary setting. |
| Dictionary | Global custom term list, used in two ways: as an ASR prompt bias, and as a post-transcription replacement map. The list is also passed to the LLM. Example: "Kraken" is often mis-heard as "crack end". |
| Config | Editable inside the TUI. Validated before save. Backup kept of the previous file. |
| Consent | Automated two-step modal before each recording. Timestamp stored in `meta.toml`. |
| Audio retention | Asked after each meeting. Default set in config (7 days). |
| Crash safety | Every event is appended to disk as it happens. Nothing is lost if the app dies. |
| LLM summary | In v1. Local Ollama. Prompt editable via config or the TUI. |
| Writer | Plain file writer only. Obsidian CLI deferred. |
| Distribution | Python package on PyPI, curl installer, and a Python library API. See section 18. |

---

## 3. Environment and tooling

- macOS on Apple Silicon. Confirm the macOS version before the capture spike. ScreenCaptureKit audio capture needs a recent macOS (believed macOS 13+; verify).
- Python 3.12+, project managed by `uv`.
- Terminal app needs **Microphone** and **Screen Recording** permissions (System Settings → Privacy & Security). Without them the audio is silent, not an error. The app must check permissions on first run and before each recording.
- Ollama installed locally, with a model pulled (example: `qwen2.5:14b`, sized to RAM).
- `ffmpeg` may be useful for debugging and format conversion. Optional.

### Recommended dependencies (v1, macOS)

| Concern      | Package                                                 | Notes                                                            |
| ------------ | ------------------------------------------------------- | ---------------------------------------------------------------- |
| CLI          | `typer`                                                 | Subcommands, launches the TUI                                    |
| TUI          | `textual`                                               | Screens, modals, key bindings, workers                           |
| Mic capture  | `sounddevice`                                           | PortAudio. Writes via `soundfile`.                               |
| System audio | Swift helper (ScreenCaptureKit)                         | Spike first. PyObjC is an alternative. Details in section 6.     |
| WAV I/O      | `soundfile` or stdlib `wave`                            | 16 kHz mono for ASR                                              |
| VAD          | `silero-vad` (needs torch) or `webrtcvad`               | Lighter option is `webrtcvad`. Decide during step 2.             |
| ASR          | `mlx-whisper`                                           | Behind a `Transcriber` interface. `whisper.cpp` is a later swap. |
| Templates    | `jinja2`                                                | Files in `render/templates/` and the user's config dir           |
| Config       | `tomllib` (read), `tomlkit` (write, preserves comments) | Pydantic for schema validation                                   |
| Validation   | `pydantic`                                              | Config models                                                    |
| LLM          | Ollama HTTP API via `httpx2`                            | Local only                                                       |
| Tests        | `pytest`                                                | Required always                                                  |
| Verification | Pstack skill style                                      | Full verification to allow llm-led autopilot build mode          |

Verify all package names and APIs against current docs before use. Treat the ScreenCaptureKit and `mlx-whisper` parameter details as unverified.

---

## 4. Architecture

A pipeline with a TUI on top. Each stage reads and writes files in the session directory, so stages can be re-run independently. Platform-specific code sits behind adapters and backends, so the pipeline and TUI never know which OS they run on.

```mermaid
flowchart TD
    A[Consent] --> B[Record: sources → mic.wav + system.wav + events.jsonl]
    B --> C[Stop + Wizard: profile, title, folder, audio retention]
    C --> D[Process: VAD → ASR backend per channel → dictionary replace → transcript.jsonl]
    D --> E[Merge: annotations placed into utterance timeline]
    E --> F[Review TUI: speaker labels, fixes, re-run]
    F --> G[Summary optional: Ollama]
    G --> H[Render: Jinja template → Markdown]
    H --> I[Write: writer → vault path]
    I --> J[Cleanup: audio retention policy]
```

```mermaid
flowchart LR
    subgraph UI["TUI (Textual)"]
        TUI[App and screens]
        API[api.py: public library surface]
    end

    subgraph CLI["Entry"]
        CMD[typer CLI: start, process, config, doctor]
    end

    subgraph Core["Core pipeline (platform-neutral)"]
        SESS[store/session.py: session folder, meta.toml]
        PROC[process/pipeline.py: VAD, ASR, dictionary, merge]
        MERGE[process/merge.py]
        REND[render/render.py: Jinja templates]
        RET[store/retention.py]
        CFG[config: pydantic schema, loader, tomlkit]
        DICT[asr/dictionary.py]
    end

    subgraph Protocols["Protocols and registries"]
        AS[[AudioSource]]
        TR[[Transcriber]]
        WR[[Writer]]
        SU[[Summariser]]
    end

    subgraph Adapters["v1 adapters (darwin-arm64)"]
        MIC[SoundDeviceMic]
        SCK[ScreenCaptureKitSystem]
        MLX[MlxWhisperTranscriber]
        FW[FileWriter]
        OLL[OllamaSummariser]
    end

    subgraph Platform["platform.py"]
        PD[Detects machine once, returns default adapter names]
    end

    subgraph External["Local processes and files"]
        HELP[Swift helper: SystemAudioCapture]
        OLLAMA[Ollama HTTP API localhost:11434]
        VAULT[(Obsidian vault folder)]
        SDIR[(Session folder: wavs, events.jsonl, transcript.jsonl, summary.md)]
        MODEL[(Whisper model cache)]
    end

    CMD --> TUI
    CMD --> API
    TUI --> API
    API --> SESS
    API --> PROC
    API --> REND
    API --> CFG
    API --> RET

    PROC --> DICT
    PROC --> MERGE
    PROC --> TR
    PROC --> SU

    TUI --> AS
    TUI --> WR
    REND --> WR

    AS --> MIC
    AS --> SCK
    TR --> MLX
    WR --> FW
    SU --> OLL

    PD -.-> Adapters
    PD -.-> Protocols
    CFG -.-> PD

    SCK --> HELP
    OLL --> OLLAMA
    FW --> VAULT
    SESS --> SDIR
    MIC --> SDIR
    HELP --> SDIR
    MLX --> MODEL
    MLX --> SDIR
```

### 4.1 Adapters and backends (v1 and 2.0)

Three seams carry all platform-specific code. Each has a protocol, a registry in code, and a single v1 implementation. Adding Linux in 2.0 means adding entries to the registries, not changing the callers.

| Seam | Protocol | v1 (macOS arm64) | 2.0 (Linux) |
|---|---|---|---|
| Audio source (mic) | `AudioSource` | `SoundDeviceMic` (`sounddevice`) | Same class. No change needed. |
| Audio source (system) | `AudioSource` | `ScreenCaptureKitSystem` (Swift helper) | `PulseMonitorSystem` (PipeWire or PulseAudio monitor source) |
| ASR backend | `Transcriber` | `MlxWhisperTranscriber` | `FasterWhisperTranscriber` (CUDA or CPU) |
| Writer | `Writer` | `FileWriter` | Same. |
| Summariser | `Summariser` | `OllamaSummariser` | Same. |

Rules for these seams:
- **Protocols live in one place per seam** (`capture/base.py`, `asr/base.py`, `writers/base.py`, `process/summarise.py`). Nothing outside those modules imports a platform library directly.
- **Registries are plain dicts in code**, keyed by the names in config (`capture.system_source`, `asr.backend`). They are not discovered at runtime and they are not plugins.
- **Platform detection happens once**, in `platform.py`. It returns the default adapter names for the current machine. v1 knows only `darwin-arm64`. Any other platform gets a clear error from `doctor` and the installer, not a half-working run.
- **The pipeline, merge, render, and TUI depend only on the protocols.** No `if platform == ...` checks outside `platform.py`.
- **v1 implements one adapter per seam.** Do not write the Linux implementations in v1. Do keep the protocol shapes general enough that they fit Linux without changing callers (see the checks in section 19).

### Key design rules
1. **Files are the source of truth.** Every session is a folder. Anything the app knows can be rebuilt from those files.
2. **Append, don't rewrite,** while recording or annotating (`events.jsonl`).
3. **Each stage is re-runnable** from its inputs. `smolscribe process <session>` should work on any old session.
4. **Protocols at boundaries:** `AudioSource`, `Transcriber`, `Writer`, `Summariser`. Swap implementations without touching the TUI.
5. **Workers, not blocking UI.** Audio capture and ASR run in background workers. The TUI never waits on them.

---

## 5. Project layout

```
smolscribe/
├── pyproject.toml
├── README.md
├── LICENSE                        # MIT (confirm)
├── install.sh                     # curl installer (POSIX sh)
├── .github/workflows/release.yml  # tag → build → PyPI publish + helper binary to GitHub Release
├── docs/                          # source for smolscribe.dev
├── src/smolscribe/
│   ├── __init__.py                # re-exports the public API from api.py
│   ├── api.py                     # public library surface
│   ├── __main__.py                # typer entry point
│   ├── cli.py                     # smolscribe start | process <session> | config | doctor | --version
│   ├── platform.py                # detects the machine once, returns default adapter names
│   ├── doctor.py                  # checks: permissions, devices, Ollama reachable, model present, helper
│   ├── config/
│   │   ├── schema.py              # pydantic models
│   │   ├── loader.py              # read, validate, backup, write (tomlkit)
│   │   └── defaults.toml          # shipped defaults
│   ├── capture/
│   │   ├── base.py                # AudioSource protocol and registry
│   │   ├── mic.py                 # SoundDeviceMic → mic.wav
│   │   ├── system_mac.py          # ScreenCaptureKitSystem: launches Swift helper, reads PCM → system.wav
│   │   ├── clock.py               # shared monotonic start time
│   │   └── session.py             # orchestrates both sources, events
│   ├── swift/
│   │   └── SystemAudioCapture/    # SwiftPM package: ScreenCaptureKit audio helper
│   ├── asr/
│   │   ├── base.py                # Transcriber protocol, Utterance dataclass, registry
│   │   ├── mlx_whisper.py         # MlxWhisperTranscriber
│   │   ├── vad.py
│   │   └── dictionary.py          # prompt bias + post-replace
│   ├── process/
│   │   ├── pipeline.py            # VAD → ASR → dictionary → transcript → merge
│   │   ├── merge.py               # annotations into the utterance timeline
│   │   └── summarise.py           # Summariser protocol, OllamaSummariser, prompt from file
│   ├── render/
│   │   ├── render.py
│   │   └── templates/             # default.md.j2, 1on1.md.j2, standup.md.j2, planning.md.j2
│   ├── writers/
│   │   ├── base.py                # Writer protocol
│   │   └── file.py                # FileWriter
│   ├── tui/
│   │   ├── app.py
│   │   ├── screens/
│   │   │   ├── consent.py
│   │   │   ├── recording.py
│   │   │   ├── wizard.py
│   │   │   ├── review.py
│   │   │   ├── settings.py
│   │   │   ├── dictionary.py
│   │   │   └── doctor.py
│   │   └── widgets/
│   └── store/
│       ├── session.py             # session dir creation, paths, meta.toml
│       └── retention.py           # delete audio per policy
└── tests/
```

User data locations (XDG-ish, macOS-friendly):
- Config: `~/.config/smolscribe/config.toml`
- User templates: `~/.config/smolscribe/templates/`
- User prompts: `~/.config/smolscribe/prompts/`
- Sessions: `~/.local/share/smolscribe/sessions/<YYYY-MM-DD_HHMM>_<slug>/`
- Helper binary: `~/.local/share/smolscribe/bin/`
- Logs: `~/.local/share/smolscribe/logs/`

---

## 6. Capture design

### 6.1 Mic
- `SoundDeviceMic` uses a `sounddevice` input stream, default device, 16 kHz mono (or the device's native rate, resampled later).
- Writes to `mic.wav` in chunks, so a crash keeps everything up to the last flush.
- Level meter reads the RMS of each block for the TUI.

### 6.2 System audio (the risky part, so spike it first)
- `ScreenCaptureKitSystem` uses ScreenCaptureKit's audio capture (`SCStream` with audio enabled). A small Swift helper does the capture.
- Helper behaviour:
  - Checks Screen Recording permission and exits with a clear code if it is missing.
  - Streams PCM (or float32) audio to stdout or a named pipe. The Python side reads it and writes `system.wav`.
  - Writes nothing to stdout except audio data. Logs go to stderr.
  - Responds to SIGINT or stdin close by stopping cleanly.
- Python side launches the helper as a subprocess, reads frames, and writes WAV.
- Fallback if ScreenCaptureKit is awkward: a BlackHole virtual device with a Multi-Output setup, which the user would manage manually. Document this as the fallback, not the default. It's a `system_source = "blackhole"` option that uses the same `AudioSource` protocol.
- Echo: if the user uses speakers rather than headphones, the mic picks up the call audio, and the same words appear on both channels. v1 assumes headphones. Show a warning in the doctor screen.

### 6.3 Clock alignment
- Both sources start from one `clock.py` monotonic reference at session start.
- Record each stream's first-sample offset in `meta.toml`. Expect small drift; correct at merge time if needed.
- Annotations are timestamped against this same clock: `t = monotonic_now - session_start`.

### 6.4 Session folder (example)

```
2026-12-13_1400_sprint-planning/
├── mic.wav
├── system.wav
├── events.jsonl        # live: notes, bookmarks, speaker marks, pauses
├── transcript.jsonl    # post-process: utterances with channel and times
├── meta.toml           # profile, title, folder, consent, offsets, retention, model used
└── summary.md          # optional LLM output, kept for re-render
```

---

## 7. Data formats

### 7.1 `events.jsonl` (append-only, written during recording)

One JSON object per line. Event types:

```json
{"t": 14.32, "type": "note", "text": "Check quarterly targets"}
{"t": 52.10, "type": "bookmark", "label": "Decision on pricing"}
{"t": 96.00, "type": "speaker_mark", "speaker": "Sam", "channel": "system"}
{"t": 310.55, "type": "pause", "action": "start"}
{"t": 330.90, "type": "pause", "action": "end"}
```

`t` is seconds from session start. Write each line with a flush.

### 7.2 `transcript.jsonl` (written after ASR)

```json
{"id": "u0001", "start": 14.2, "end": 17.8, "channel": "system", "speaker": null, "text": "So for Kraken we need to…", "raw": "So for crack end we need to…", "edited": false}
```

- `raw` keeps the ASR output before dictionary replacement, so replacements can be reverted and audited.
- `speaker` is null until labelled in review. Channel `mic` defaults to the user's name from config.

### 7.3 `meta.toml`

```toml
[session]
id = "2026-12-13_1400_sprint-planning"
title = "Sprint planning"
profile = "planning"
created = 2026-12-13T14:00:00+00:00
duration_s = 3612.4

[consent]
confirmed_at = 2026-12-13T13:59:20+00:00
participants_consent = true
self_confirmed = true

[capture]
mic_device = "MacBook Pro Microphone"
system_source = "screencapturekit"
mic_offset_s = 0.0
system_offset_s = 0.042

[asr]
backend = "mlx-whisper"
model = "mlx-community/whisper-large-v3-turbo"
processed_at = 2026-12-13T15:10:00+00:00

[retention]
keep_audio = false
delete_after = 2026-12-20
```

### 7.4 Merge rule (annotations into the timeline)
- Sort utterances by `start`. Sort events by `t`.
- An annotation at time `t` attaches after the last utterance whose `start <= t`. If `t` falls inside an utterance, attach after that utterance.
- If no utterance precedes `t`, insert at the top, under "Before the transcript starts".
- Bookmarks and notes render as callouts in the transcript. The "Key points" section, if enabled, links back using timestamps.
- Keep the merged view derived. Do not write merges back into `transcript.jsonl`.

### 7.5 Output note (example, rendered)

```markdown
---
title: Sprint planning
date: 2026-12-13
time: "14:00"
type: planning
duration: 01:00:12
participants: [Paul, Sam]
consent: confirmed 2026-12-13T13:59
source: smolscribe
---

## Summary
(LLM output, if enabled)

## Key points
- Bookmark 00:52 — Decision on pricing ([jump](#t-00-52))

## Transcript

> [!note] 00:14 — Note
> Check quarterly targets

**Paul** `00:14`: So for Kraken we need to…
**Sam** `00:21`: Agreed.
```

Templates are Jinja files. The default must render a full note, and profiles can override it.

---

## 8. Configuration

File: `~/.config/smolscribe/config.toml`. Shipped defaults in `config/defaults.toml`. Validated by pydantic on load. Saved with `tomlkit` and a timestamped backup (`config.toml.bak-YYYYMMDD-HHMMSS`), keeping the last N backups.

```toml
config_version = 1

[general]
user_name = "Paul"
vault = "~/Vault"
default_folder = "Meetings/Inbox"
audio_retention_days = 7
ask_keep_audio = true

[capture]
mic_source = "sounddevice"             # registry key
mic_device = "default"
system_source = "screencapturekit"     # registry key; or "blackhole"
blackhole_device = "BlackHole 2ch"
sample_rate = 16000
warn_speakers = true                   # echo warning

[asr]
backend = "mlx-whisper"                # registry key
model = "mlx-community/whisper-large-v3-turbo"
language = "en"
vad = true
vad_backend = "webrtcvad"              # or "silero"

[dictionary]
case_insensitive = true
terms = ["Kraken"]
replace = { "crack end" = "Kraken" }

[llm]
enabled = true
provider = "ollama"
base_url = "http://localhost:11434"
model = "qwen2.5:14b"
prompt_file = "prompts/summary.md"     # relative to config dir
send_dictionary = true

[profiles.one_on_one]
label = "1:1"
template = "1on1.md.j2"
folder = "Meetings/1on1"
summary = true

[profiles.standup]
label = "Standup"
template = "standup.md.j2"
folder = "Meetings/Standups"
summary = false

[profiles.planning]
label = "Planning"
template = "planning.md.j2"
folder = "Meetings/Planning"
summary = true
```

Rules:
- Adding a profile is a config edit, and the settings screen does the same.
- Registry keys in config are validated against the registry for the current platform. An unknown key fails validation with a clear message.
- Per-profile dictionary overrides are optional and deferred.
- Schema changes need the `config_version` field and a migration note.

---

## 9. Transcription and dictionary

### 9.1 Transcriber protocol

```python
from dataclasses import dataclass
from typing import Iterable, Protocol

@dataclass(frozen=True)
class Utterance:
    start: float
    end: float
    channel: str   # "mic" or "system"
    text: str

class Transcriber(Protocol):
    def transcribe(self, wav_path: str, channel: str,
                   prompt: str | None) -> Iterable[Utterance]: ...

TRANSCRIBERS: dict[str, type[Transcriber]] = {
    "mlx-whisper": MlxWhisperTranscriber,   # v1
    # "faster-whisper": FasterWhisperTranscriber,  # 2.0
}
```

### 9.2 `MlxWhisperTranscriber` implementation
- Run on each channel separately: `mic.wav` → channel `mic`, `system.wav` → channel `system`.
- Use word or segment timestamps. Segments are the minimum; words help with merge precision.
- Pass `initial_prompt` built from `dictionary.terms`, for example `"Kraken, Paul, Sam."`. Verify the exact kwargs for the installed `mlx-whisper` version.
- Run VAD first, to skip silence and reduce hallucinations on quiet segments. Whisper can hallucinate on silence, so filter out very short or low-energy segments.
- Show progress in the TUI or CLI.

### 9.3 Dictionary
- **Bias:** `initial_prompt` from `terms`. Encourages the right spelling. Does not guarantee a fix.
- **Replace:** Applied to every utterance after ASR. Case-insensitive by default. Whole-word matching using regex word boundaries. Store the original in `raw`.
- **LLM:** Terms are added to the summary prompt when `send_dictionary = true`, so the summary spells names correctly.
- Dictionary screen: add or remove terms, add or remove replacements, test a sentence live.
- Be careful with replacements that are too broad. Example: "crack" alone should not map to "Kraken". Warn on single-word sources.

### 9.4 Models
- Default: `mlx-community/whisper-large-v3-turbo`. Confirm available MLX-format models and pick by RAM.
- Model cache location and download progress: show in `smolscribe doctor`.
- Keep the backend pluggable. A later `whisper.cpp` backend should only need to implement `Transcriber`. A Linux backend (`faster-whisper`) is a 2.0 item.

---

## 10. Summary (LLM)

- `Summariser` protocol. v1 implementation: `OllamaSummariser`, which calls the Ollama HTTP API (`/api/chat`) via `httpx`, local only, no cloud.
- Input: transcript with speaker labels, merged annotations, the dictionary terms (if enabled), and the profile name.
- Prompt: `prompts/summary.md` in the config dir, editable in the TUI. Default prompt: decisions, action items with owners, open questions, and key quotes.
- Output saved to `summary.md` in the session, so re-render does not need a new LLM call.
- Context length: if the transcript is too long for the model context, chunk by time and summarise in passes. Defer to v1.1 unless needed.
- If Ollama is unreachable, skip the summary, write the note without it, and say so in the wizard.

---

## 11. TUI

Built with Textual. All flows happen inside the TUI, with `smolscribe` as the entry point. The TUI talks only to the `api` and the protocols, never to platform code.

### 11.1 Screen map

| Screen | Purpose |
|---|---|
| Doctor | Platform support, permissions, devices, Ollama, model present, helper present. Blocks recording if mic or screen permission is missing. |
| Consent | Two confirmations. Writes timestamp to `meta.toml`. |
| Recording | Elapsed time, two level meters (mic, system), notes list. Keys below. |
| Wizard | Profile, title, folder (fuzzy picker over vault dirs), keep audio yes/no, summary yes/no. |
| Processing | Progress for VAD, ASR per channel, merge, summary. Cancellable. |
| Review | Merged transcript and annotations. Label speakers, edit utterance text, reattach a note, re-run stages. |
| Settings | Edit config sections, validate, save with backup. |
| Dictionary | Terms and replacements, test a sentence. |
| Prompts | Edit the summary prompt, with a preview. |
| Sessions | List past sessions. Reopen Review, re-render, or delete audio. |

### 11.2 Recording keys (proposed)

| Key | Action |
|---|---|
| `n` | Open a note input. Enter saves with the current timestamp. |
| `b` | Bookmark with a short label. |
| `s` | Speaker mark: sets who is speaking from this point, for the system channel. |
| `p` | Pause or resume annotation (recording continues). |
| `space` | Stop. Opens the wizard. |
| `?` | Key help. |

Keep the keys consistent with Textual's conventions. Show a footer bar with the active keys.

### 11.3 Review keys (proposed)

| Key | Action |
|---|---|
| `↑` `↓` | Move between utterances |
| `enter` | Edit utterance text |
| `l` | Label speaker for this utterance (picker, free text, remembers recent names) |
| `L` | Label all consecutive utterances from this channel |
| `a` | Annotate (attach a note to this utterance) |
| `m` | Move a note to a different utterance |
| `r` | Re-run ASR for this session |
| `w` | Write note (goes to the writer) |

### 11.4 Consent screen
1. "Do all participants in this meeting consent to being recorded?" Yes / No.
2. "Confirm you have the right to record this session and will follow your workplace policy and applicable law." Yes / No.
- Either No returns to the main menu. Nothing is recorded.
- Store both answers and the timestamp in `meta.toml`.
- The user wants this automated. Keep it as an explicit gate, not a hidden default. Add a config option to require it (default on).

### 11.5 UX principles
- Never block the UI. Capture and processing run as workers.
- Everything the user types is saved immediately to `events.jsonl`.
- Errors are shown in the footer, with a log file at `~/.local/share/smolscribe/logs/`.
- Keyboard first. Mouse optional.

---

## 12. Retention and cleanup

- After the wizard, ask: keep audio? Default from `audio_retention_days`.
- If keep: set `delete_after` in `meta.toml`.
- `smolscribe` on start: check sessions past `delete_after`, delete their WAVs, keep transcripts and notes. Log what was deleted.
- Never delete `events.jsonl`, `transcript.jsonl`, or `summary.md`.

---

## 13. Error handling and safety

- Missing permission: block recording, explain which permission is missing, and link to the right System Settings pane.
- No audio on a channel (for example, the system helper exits): keep recording the other channel, show a warning, and mark the session `system_missing` in `meta.toml`.
- Disk space check before recording (warn below a threshold).
- Crash mid-recording: on next start, detect unfinished sessions and offer to process them.
- Ollama down: write the note without summary.
- Writer failure: keep the rendered note in the session folder and show the path.
- Unsupported platform: `doctor` and the installer exit with a clear message. The app never starts a half-working session.
- Never write to the vault until the user confirms in the wizard.

---

## 14. Testing approach

- Unit tests: merge rule, dictionary replacement (whole-word, case rules), config validation, template rendering, retention logic, registry lookups.
- Fixture tests: a small `transcript.jsonl` and `events.jsonl` to golden-test the rendered Markdown.
- Manual tests: real meetings, starting with a 2-minute test call. Check both channels, annotation placement, and dictionary hits.
- Spike tests: a standalone script to record 10 seconds of mic and system audio, to verify permissions and levels before building the TUI.
- Adapter contract tests: each `AudioSource` and `Transcriber` implementation must pass the same shared test suite. This is what keeps 2.0 Linux additions honest.

---

## 15. Build order (with acceptance criteria)

1. **Capture spike.** Swift helper (or PyObjC) records system audio. Python records mic. Both write WAV files for 30 seconds of a YouTube video plus speech. *Done when:* both files play back correctly, with no silence on either channel, and the start offsets are recorded.
2. **Transcribe.** `mlx-whisper` on `mic.wav` and `system.wav` with the dictionary prompt, printing utterances with times. *Done when:* a 5-minute test call transcribes with reasonable accuracy, and "Kraken" is picked up after replacement.
3. **Consent and recording TUI.** Doctor, consent, recording screen with notes and bookmarks writing to `events.jsonl`. *Done when:* killing the app mid-recording leaves a usable session.
4. **Merge, wizard, render, write.** Merge rule implemented, wizard creates the note, Jinja renders it, file writer places it in the vault. *Done when:* a session produces a correctly placed note in Obsidian.
5. **Review screen.** Speaker labels, utterance edits, reattach notes, re-run. *Done when:* labelled transcript re-renders with names.
6. **Summary, settings, dictionary, prompts screens.** *Done when:* a config change in the TUI takes effect on the next session without restarting.
7. **Retention and sessions screen.** Cleanup policy and reopen past sessions.
8. **Distribution.** Installer, release workflow, library API, docs site (section 18). *Done when:* the acceptance criteria in 18.6 pass on a clean Mac.
9. **Polish.** Key help, error messages, README, LICENSE, mascot in the docs and favicon.

---

## 16. Open questions and risks

| Item | Risk | Next step |
|---|---|---|
| ScreenCaptureKit audio via Swift helper | Highest. API details are unverified. | Build step 1 first. Fallback: BlackHole. |
| Echo when using speakers | Duplicate text across channels | Headphones in v1. Consider echo suppression later. |
| Whisper hallucination on silence | Invented text | VAD plus energy filter. |
| `initial_prompt` effect | May not fix "Kraken" reliably | Replacement map is the reliable fix. |
| mlx-whisper API and model names | Could change | Check installed version and model hub. |
| Clock drift between channels | Small misalignment | Measure in step 1; correct at merge if needed. |
| Legal and workplace consent | Not a technical issue | User to check employer policy and local law before recording work meetings. The consent screen is a record, not legal advice. |
| Summary context length | Long meetings exceed the model window | Chunked summarising in v1.1 if needed. |
| Helper signing and Gatekeeper | Unsigned helper may be blocked when launched from Python | Verify during the capture spike. |
| Name collisions | `smolscribe` has partial checks only. PyPI was blocked by a bot challenge. A Reddit handle "SmolScribe" exists in gaming communities. | Run `pip index versions smolscribe`, `brew search smolscribe`, `which smolscribe`, and `gh repo view phalt/smolscribe` before publishing. |
| Domain | `smolscribe.dev` is owned but DNS may not be set up yet | Point DNS at the docs host before publishing docs or URLs. |

---

## 17. Working agreements for the agent

- Ask before adding a dependency not listed here.
- Keep modules small. If a file grows past about 300 lines, look for a split.
- No plugin system. No speculative features.
- Plain text formats only for stored data (JSON Lines, TOML, Markdown).
- Every stage can be re-run from files on disk.
- Verify every external API (ScreenCaptureKit, mlx-whisper, Ollama, Textual) against current docs before coding against it. Do not assume details from memory.
- Start with step 1 of the build order. Report what works and what does not before moving on.
- Commit in small steps with clear messages. Pick a licence (MIT proposed) before the first commit.
- Do not write Linux implementations in v1. Do keep the adapter protocols and registries in place.

---

## 18. Distribution: Python library, curl installer, and docs site

Two ways to install, one codebase. The Python package is the source of truth. The curl script is a thin wrapper around it.

### 18.1 Python package

- Published to PyPI as `smolscribe`. Installs the `smolscribe` command via a `[project.scripts]` entry point.
- Usable as a library, as well as a CLI. Keep the public API small and deliberate:
  - `smolscribe.Session`: create, open, and list sessions.
  - `smolscribe.Transcriber` (protocol) and `smolscribe.Utterance`.
  - `smolscribe.render(session, profile)`: returns Markdown.
  - `smolscribe.config.load()` and `smolscribe.config.save()`.
- Everything else is internal and may change without notice. Mark internal modules with a leading underscore or document them as internal in the README.
- Install paths:
  - `uv tool install smolscribe` (recommended, isolated environment).
  - `pipx install smolscribe`.
  - `pip install smolscribe` inside a project, for library use.
- Before PyPI publication, the same commands work with `uv tool install git+https://github.com/phalt/smolscribe`.
- Release with tags and GitHub Actions, using PyPI trusted publishing (no long-lived API token). Keep the workflow to one file.
- Versioning: tag-based releases (`v0.1.0`) so the installer and PyPI stay in step.

### 18.2 Curl installer

Host `install.sh` at the repo root, so users can run:

```sh
curl -fsSL https://raw.githubusercontent.com/phalt/smolscribe/main/install.sh | sh
```

Also available as `https://smolscribe.dev/install.sh` once DNS and hosting are set up. Serve it as a copy of the repo file, not a separate script.

Requirements for the script:
- POSIX `sh`, not bash. Use `set -eu`.
- Wrap all logic in a `main` function and call it on the last line. This stops a truncated download from running half a script.
- Check the platform first: `uname -s` must be `Darwin` and `uname -m` must be `arm64`. On any other system, exit with a clear message. Linux is planned for 2.0, and Windows is not supported.
- Check for Homebrew and `uv`. If `uv` is missing, install it via its official installer, and tell the user what is being run. Don't silently install anything else.
- Run `uv tool install smolscribe` (or the pinned version, for example `smolscribe==X.Y.Z`, passed as an optional argument).
- Use `~/.local/bin` for the binary, and warn if it isn't on `PATH`.
- Never use `sudo`. Don't edit shell profiles without asking. Print the exact line to add instead.
- Idempotent: running it twice upgrades the tool, and doesn't duplicate config or PATH entries.
- End with next steps: run `smolscribe doctor`, grant Microphone and Screen Recording permissions to the terminal app, and install Ollama if the summary is wanted.
- Never delete config or sessions. Don't add `--yes` or `--force` flags for anything destructive.

The README should also show the safer pattern: download the script, read it, then run it. Some people won't pipe to `sh`, and that's fine.

### 18.3 Swift helper distribution

Users shouldn't need Xcode to install the tool.

- Build the ScreenCaptureKit helper as a universal or arm64 binary in the release workflow, and attach it to the GitHub Release.
- The installer or the Python package downloads the helper, then verifies a SHA-256 checksum published with the release. If the checksum fails, refuse to run it.
- Store the helper in `~/.local/share/smolscribe/bin/`.
- For development, `smolscribe doctor` should detect a locally built helper (`swift build`) as well, and prefer it when present.
- Codesigning and notarisation: unsigned binaries may trigger Gatekeeper prompts. Verify what macOS requires for a helper launched from a Python subprocess, during the capture spike.

### 18.4 Library API

`src/smolscribe/api.py` holds the public surface, re-exported from `__init__.py`. Everything else is internal. Example use:

```python
from smolscribe import Session, render, config

cfg = config.load()
session = Session.open("~/.local/share/smolscribe/sessions/2026-12-13_1400_sprint-planning")
print(render(session, profile="planning"))
```

The library must not start the TUI.

### 18.5 Docs site (smolscribe.dev)

- Source lives in `docs/` in the repo. Keep it plain Markdown, so it can use any static site generator later. Pick the generator during step 8.
- Pages: home (tagline, mascot, install command), install, quickstart (permissions, Ollama, first session), config reference, templates and profiles, dictionary, library API, FAQ (headphones, consent, data stays local).
- Use the mascot as the logo and favicon.
- Link to the GitHub repo and to the install script.

### 18.6 Acceptance criteria

- On a clean Apple Silicon Mac with `uv` absent, the curl command installs `smolscribe` and `smolscribe --version` works.
- On a Linux or Windows machine, the installer exits with a clear message and changes nothing.
- `smolscribe doctor` reports missing permissions, Ollama, and the helper, with the fix for each.
- A Python script can `import smolscribe` and render a session to Markdown without starting the TUI.
- Re-running the installer upgrades without changing config or sessions.
- The docs site loads at smolscribe.dev, with the mascot as the favicon.

### 18.7 Working agreements

- The curl script must not do anything the Python package can't do. Keep logic in Python, and let the script only bootstrap.
- Pin and test the installer script in CI on macOS arm64, using a fresh runner.

---

## 19. Post-v1: Linux support (2.0 goal)

Linux is out of scope for v1. It's planned for 2.0, once macOS works end to end. v1 includes the adapter seams from section 4.1, but no Linux implementations.

### 19.1 What 2.0 adds

| Area | macOS (v1) | Linux (2.0) |
|---|---|---|
| System audio | `ScreenCaptureKitSystem` (Swift helper) | `PulseMonitorSystem`: PipeWire or PulseAudio monitor source for the default output sink. It captures what you hear, with no Swift needed. |
| Mic | `SoundDeviceMic` | Same class. Works through PipeWire's PulseAudio compatibility layer. |
| ASR | `MlxWhisperTranscriber` | `FasterWhisperTranscriber` (CUDA or CPU). |
| Summary | `OllamaSummariser` | Same. |
| Installer | Darwin/arm64 only | Add a Linux branch. Check for PipeWire or PulseAudio. No Swift. |
| Helper distribution | Signed Swift binary | Not needed. |
| Platform detection | `darwin-arm64` | Add `linux-x86_64` (and `linux-aarch64` if tested) in `platform.py` and the registries. |

### 19.2 Checks that keep 2.0 cheap

These are v1 requirements, so Linux fits without changing callers:
- `AudioSource` returns frames plus a start offset, with no macOS-specific fields in the protocol. Permission checks live behind a `check()` method each source implements, so Linux can return its own results.
- `Transcriber.transcribe` takes a WAV path and a channel, and returns `Utterance` objects. No MLX types cross the boundary.
- Device selection is a config string resolved by the adapter, not by the pipeline. The Linux monitor source resolves the default sink's `.monitor` name inside its own module.
- `doctor` lists checks from each adapter (`adapter.checks()`), so Linux adds its own checks without touching `doctor.py`.
- The adapter contract test suite (section 14) runs against every registered implementation, so a Linux adapter is accepted only when it passes the same tests.

### 19.3 Known concerns for 2.0
- **Monitor device selection.** Pick the default sink's `.monitor` source, not a microphone. Picking the mic by mistake is the common bug.
- **Echo.** Same as macOS. Headphones are still needed.
- **Testing.** Needs a Linux machine to test on. Don't mark Linux as supported until it has been tested end to end.
- **Scope.** Linux adds a second ASR backend and a second capture path. The protocols and registries exist so the change stays contained.

---

## 20. Branding: mascot

A small, cute mascot: a little blog writing notes. It appears on the docs site, the favicon, the README header, and the installer's final message.

**Mascot brief** (for an illustrator or image tool):

> A small, round, friendly blob-shaped character sitting at a tiny desk, writing in an open notebook with a pencil. Chunky rounded shapes, flat colours, a soft teal and cream palette, and a big smile. Small motion marks near the pencil to suggest quick writing. Simple enough to work at 32px as a favicon.

Requirements:
- Works at 32px (favicon) and at full size (docs home).
- Flat, simple shapes. No fine detail that disappears when small.
- Export as SVG (scalable) and PNG (favicon fallback). Keep the source file in `docs/assets/`.
- Use the same mascot in the README header and the installer's final message, as plain text art only where a terminal can't show an image.
- Keep the mascot optional in the TUI. A small ASCII version can appear on the doctor or about screen.

Open items:
- The mascot isn't drawn yet. Commission or generate it, then review it at 32px before accepting it.
- Pick a licence for the artwork that matches the MIT code licence, or state that it's separate.

---

## 21. Next steps for the agent

1. Confirm the name checks in section 16 pass before the first commit.
2. Confirm DNS for `smolscribe.dev` points at the docs host.
3. Start build step 1: the capture spike. Report what works before moving on.
