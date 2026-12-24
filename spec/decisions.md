# Decisions and grounding

This file amends [handoff.md](handoff.md). Where the two differ, this file wins. Each entry names the handoff section it changes.

Status key: **Decided** (made here, reversible, Paul can overrule), **Open** (needs Paul), **Spike** (settled by running code on Paul's Mac).

## Grounding results (checked 2026-12-13)

| Claim in the handoff | Result | How it was checked |
|---|---|---|
| `smolscribe` may be taken on PyPI | Free. `pypi.org/pypi/smolscribe/json` and `pypi.org/simple/smolscribe/` both return 404. | `curl` |
| Repo `phalt/smolscribe` | Exists, private, one commit (`README.md`). | `gh api repos/phalt/smolscribe` |
| `smolscribe.dev` DNS | Nameservers are Cloudflare (`merlin`, `veronica`). No A record. DNS is delegated but points at no host. | `dns.google/resolve` |
| `httpx2` | Real. Published by the pydantic org as the successor to `httpx` (2.18.1, 2026-12-07). The official `ollama` client depends on `httpx`, not `httpx2`. | PyPI JSON |
| `webrtcvad` is the light VAD | `webrtcvad` has had no release since 2017. Use `webrtcvad-wheels` (2.0.14.post1, 2026-10-02) if we pick WebRTC VAD. | PyPI JSON |
| `silero-vad` needs torch, so pick `webrtcvad` | `mlx-whisper` 0.4.3 already requires `torch`, `numba` and `scipy` with no extras flag. With `mlx-whisper`, Silero costs no extra install weight. | PyPI `requires_dist` |
| `mlx-whisper` is the ASR | Last release 0.4.3 on 2025-08-29, about 16 months ago. `parakeet-mlx` 0.8.1 (2026-12-11, Apache-2.0) has no torch, gives sentence and word timestamps, chunks long audio, and has a word booster for biasing. | PyPI JSON, project page |
| System audio needs ScreenCaptureKit and the Screen Recording permission | macOS 14.2 added Core Audio process taps. They capture the system output mix and need the System Audio Recording permission, not Screen Recording. `catap` 0.6.3 (MIT, 2026-12-10) wraps them in pure Python with PyObjC. `audiotee` (MIT) is a Swift CLI that streams tap audio as PCM to stdout. | `catap` source (sdist), `audiotee` README |
| Screen Recording permission is stable | macOS 15 asks the user to re-approve Screen Recording apps every month (since 15.1). A ScreenCaptureKit helper inherits that prompt. | TidBITS, MacRumors |
| Report links `[jump](#t-00-52)` | Obsidian does not resolve HTML-style anchors. It links to blocks with `^block-id` and `[[#^block-id]]`. | Obsidian syntax (from knowledge, check in build step 4) |
| Ollama uses a large context by default (checked 2026-12-13, for P11) | No. Since 2026-02 the default `num_ctx` depends on detected GPU memory: 4096 tokens below 24 GiB, 32768 from 24 GiB, 262144 from 48 GiB. A prompt longer than the context is cut, and the reply does not say so. `/api/chat` takes `options.num_ctx` per request, streams NDJSON by default, and ends with `done: true` and token counts. | Ollama docs (`/api/chat`, context length), a write-up of the Ollama source (Particula) |
| Textual is current at 8.x (for P8) | textual 8.2.8, 2026-06-30. In `App`, `ctrl+q` quits and `ctrl+c` only shows a quit hint. `run_worker(thread=True)` and `Worker.is_cancelled` exist. | PyPI JSON, `textual/app.py`, `textual/worker.py` in the 8.2.8 wheel |
| A model download can show progress and be cancelled (for P9) | huggingface-hub is now 2.7.0. `snapshot_download` takes `tqdm_class` and `dry_run`. A dry run returns `file_size`, `is_cached` and `will_download` per file. There is no cancel argument, so a cancel must come from the progress class. parakeet-mlx 0.8.1 needs `huggingface-hub>=0.30.2`, so 2.x is allowed. | `_snapshot_download.py`, `file_download.py` in the 2.7.0 wheel, PyPI `requires_dist` |
| The mic permission can be read without a new dependency (for P9) | No. The public check is `AVCaptureDevice.authorizationStatusForMediaType_`, which needs `pyobjc-framework-AVFoundation`. catap brings only `pyobjc-core`, `Cocoa` and `CoreAudio`. No public API reads the System Audio Recording permission. | catap `requires_dist`, `uv.lock` |
| GitHub Pages works on a private repo (for P15) | Only with a paid plan. GitHub Free has Pages for public repos only. GitHub Pro has Pages for private repos, and the site itself is public. A private site needs an organisation on Enterprise Cloud. | GitHub docs, "About GitHub's plans" |

Sources: [Ollama chat API](https://docs.ollama.com/api/chat), [Ollama context length](https://docs.ollama.com/context-length), [Ollama truncation write-up](https://particula.tech/blog/ollama-num-ctx-silent-prompt-truncation), [GitHub plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans), [catap](https://pypi.org/project/catap/), [audiotee](https://github.com/makeusabrew/audiotee), [Core Audio taps](https://www.recall.ai/blog/core-audio-taps), [parakeet-mlx](https://pypi.org/project/parakeet-mlx/), [mlx-whisper turbo model](https://huggingface.co/mlx-community/whisper-large-v3-turbo), [Sequoia monthly prompt](https://tidbits.com/2024/08/19/apple-reduces-excessive-sequoia-permission-requests-shifts-to-monthly).

## D1. System audio uses Core Audio taps, not a Swift helper (Proven by P1, 2026-12-13)

Amends §3, §4.1, §5, §6.2, §16, §18.3.

The default system source is `coreaudio-tap`, through `catap`, in the Python process. If the spike fails, the fallback is `audiotee` as a subprocess, then ScreenCaptureKit, then BlackHole.

This deletes the Swift package, the release binary, the SHA-256 download step, the Gatekeeper risk, and the `~/.local/share/smolscribe/bin/` folder. It also removes the monthly Screen Recording prompt. The cost is a macOS 14.2 floor.

The spike is [`spikes/capture.py`](../spikes/capture.py). Paul runs it. It is done when `report.json` shows sound on both channels (`silent_fraction` well under 1.0 while audio plays) and gives both first-sample offsets.

## D2. The ASR backend is parakeet-mlx (Proven by P2, 2026-12-13)

Amends §3, §9.

Step 2 runs `mlx-whisper` (`whisper-large-v3-turbo`) and `parakeet-mlx` (`parakeet-tdt-0.6b-v3`) on the same step 1 recording. Compare word accuracy on a scripted passage that says "Kraken", wall time, and timestamp quality. Both stay behind `Transcriber`. Only the winner ships in v1.

VAD follows the winner. With `mlx-whisper`, use Silero because torch is already installed. With `parakeet-mlx`, try no VAD first and add `webrtcvad-wheels` only if silence produces text.

Result: `parakeet-mlx` with `mlx-community/parakeet-tdt-0.6b-v3` wins. `mlx-whisper` is dropped, and so is torch. v1 ships no VAD. Evidence, from two 30-second runs on Paul's Mac (AirPods mic at 24 kHz, resampled to 16 kHz):

| | Whisper plain | Whisper biased | Parakeet plain | Parakeet biased |
|---|---|---|---|---|
| Mic RTF, run 1 | 0.110 | 0.064 | 0.067 | 0.054 |
| Mic RTF, run 2 | 0.103 | 0.065 | 0.022 | 0.048 |
| System RTF, run 2 | 0.097 | 0.143 | 0.009 | 0.025 |
| Kraken hits, run 2 | 3 | 3 | 3 | 3 |
| Invented text on silence | no | "Thank you." at 30.0 s | no | no |
| Punctuation and case | none | yes | yes | yes |

- All four runs got every word right on run 1.
- All four found "Kraken" 3 times in run 2. The bias changed nothing for this word. The replacement map stays the reliable fix, as §16 says.
- Parakeet is 2 to 10 times faster and needs no torch. Parakeet beam search with the booster costs about twice as much as greedy. Use greedy, and add the booster only if a real term gets missed.
- Whisper's empty-audio hallucination is the failure mode the handoff wanted VAD for. Parakeet did not show it, so VAD is not needed yet.
- The model is a 2.5 GB download (D18 covers the setup screen).
- Open: these runs were 30 s. The first real meeting checks long-audio chunking (parakeet uses 120 s chunks with 15 s overlap) and accuracy on the system channel with real call audio.

## D3. `Transcriber` takes dictionary terms, not a prompt string (Decided)

Amends §9.1.

Whisper biases with `initial_prompt`. Parakeet biases with a word booster. A `prompt: str` argument fits only Whisper. The protocol takes the terms, and each backend builds its own bias:

```python
class Transcriber(Protocol):
    def transcribe(self, wav: Path, channel: Channel, terms: Sequence[str]) -> Iterator[Utterance]: ...
```

`Channel` is `Literal["mic", "system"]`, not a free `str`.

## D4. Ship a headless CLI before the TUI (Decided)

Amends §15.

`smolscribe record` (Ctrl-C stops) and `smolscribe process <session>` come before any screen. Each pipeline stage is then provable from the command line and in CI, and the TUI becomes a front end on working stages. See [plan.md](plan.md).

## D5. Never overwrite a file in the vault (Decided)

Amends §12, §13.

The writer refuses to replace an existing file. A re-render to a path that exists writes `<name> 2.md`. Paul may have edited the first note in Obsidian.

## D6. An unfinished session is one with no `ended_at` (Decided)

Amends §7.3, §13.

`meta.toml` is written when consent is given, before audio starts. Stop adds `[session].ended_at`. On start, a session folder without `ended_at` is unfinished. Its WAV files are still valid up to the last flush, and `duration_s` is read from them.

## D7. Timestamps use the local offset (Decided)

Amends §7.3. `created`, `confirmed_at`, and `processed_at` carry the local UTC offset (`+00:00` in winter UK, `+01:00` in summer), not a fixed `+00:00`.

## D8. Key point links use Obsidian block IDs (Decided)

Amends §7.5. Each annotation callout ends with `^t-00-52`. The "Key points" list links with `[[#^t-00-52|00:52]]`.

## D9. MIT licence (Decided by Paul)

Amends §17. Copyright "Paul Hallett", as Paul asked on PR 1.

## D10. Capture keeps the source rate (Spike)

Amends §6.1, §8. Write each WAV at the rate the source gives and resample to 16 kHz at process time. A forced 16 kHz capture would lose audio if a device rejects that rate. The spike reports both native rates. A 60-minute mono 48 kHz 16-bit file is about 330 MB, and retention deletes it after 7 days.

## D11. v1 keeps the full handoff scope (Decided by Paul, 2026-12-13)

The installer, release workflow, library API, docs site, mascot, and the Settings, Dictionary and Prompts screens all stay in v1. They land after the core pipeline, as P12 to P15 in [plan.md](plan.md). If D1 holds, `install.sh` has no helper binary to fetch, and §18.3 drops out. D45 later removed the library API.

## D12. `p` pauses the recording (Decided by Paul, 2026-12-13)

Amends §7.1, §11.2. `p` is an "off the record" pause. Both sources stop writing audio, and `events.jsonl` gets `pause` start and end events. Session time keeps running, so `t` values after a pause still match wall time. The merge and render steps show the gap as a "Paused" marker.

## D13. Lint, types and import contracts gate every change (Decided by Paul, 2026-12-13)

Amends §3, §17. Dev dependencies: `ruff` (lint and format), `ty` (type checks), `import-linter` (architecture contracts in `pyproject.toml`). A `Makefile` follows the pattern in Paul's other repos. `make check` runs all of them and the tests, and CI runs `make check`. The rule "platform libraries only inside adapter modules" becomes an import-linter contract, not prose.

## D14. Docs use Zensical, like rundot and zoetty (Decided by Paul, 2026-12-13)

Update (Paul, 2026-12-13): the docs go on GitHub Pages from the private repo, with GitHub Pro. The site itself is public. Deploy does not wait for P15. Only the custom domain does.


Amends §18.5. `mkdocs.yml` uses the material theme with dark mode as the default. Pages live in `docs/`. `make docs` runs `zensical build --clean --strict`, and `make check` includes it, so a broken link fails CI. `make deploy-docs` pushes `site/` to the `gh-pages` branch with `ghp-import`. Dev dependencies: `zensical` and `ghp-import`. The custom domain (`smolscribe.dev`, a `docs/CNAME` file, and a DNS record in Cloudflare) waits for P15. GitHub Pages on a private repo needs a paid GitHub plan, or the repo must be public first.

## D15. A session folder is named by its start time only (Decided, 2026-12-13)

Amends §5, §6.4, §7.3. The handoff names the folder `<YYYY-MM-DD_HHMM>_<slug>`, but the title comes from the wizard after the recording stops, and D6 creates the folder at consent. So the folder is `YYYY-MM-DD_HHMMSS` and is never renamed. Seconds stop two sessions from colliding in the same minute. The title and slug live in `meta.toml` and name the vault note.

## D16. Develop on Python 3.12 (Decided, 2026-12-13)

`.python-version` pins 3.12, the floor in `requires-python`, so CI and the Mac test the same version. The ASR stacks pull in `numba` and `torch`, which add support for new Python versions late. Raise the pin once the P2 winner installs on a newer version.

## D17. TUI look and mascot follow the mascot spike (Decided by Paul, 2026-12-13)

Amends §11, §20. `spikes/mascot.py` (`uv run spikes/mascot.py`) is the reference for the first TUI screens (P7 onward) and for the mascot (P15).

- **Recording screen layout:** a one-line header with the session title and a status on the right (`● REC 00:04:12`, `‖ PAUSED`, `transcribing 62%`, `summarising`, `✓ saved`). A live transcript below it, with session-clock stamps and the speaker per channel. A status bar with the mic and system level meters. A footer with the active keys.
- **Colours:** themes (Paul, 2026-12-14). `ui.theme` picks one of 7 built-in palettes in `tui/theme.py`: Catppuccin Mocha (default), Macchiato, Frappé, Latte, Rosé Pine, Tokyo Night, and "classic" (the first look: Tailwind 400 tones on `#08090b`, violet `#a78bfa`). Each theme uses a soft purple from its own palette as the accent. Screens read colours from the active palette when they draw, and the Settings screen applies a theme at once. Textual's own Catppuccin themes are not used, because their main colours are Pink and Peach. D61 adds user theme files.
- **Mascot:** "Smol", a round kawaii pixel blob with feet, in violet. It is drawn in the terminal with Unicode half-blocks (`▀ ▄`) and Rich colours, not an image. It sits in the bottom-right corner and acts out the phase, like a Tamagotchi: listening while someone speaks, asleep when paused, writing while transcribing, thinking while summarising, cheering when the note is saved. A one-line text face (`(˘ᵕ˘)✎`) goes in the status bar.
- **No new dependency.** Sprites are grids of palette letters. Animation is a list of frames and Textual's `set_interval`.
- The mascot code stays in `spikes/` until P15 (now in `tui/widgets/smol.py`, see D40). The handoff's §20 teal and cream brief is replaced by violet Smol. Proposed, not yet decided: the docs logo, favicon and README art come from the same sprite.

## D18. The TUI downloads models on screen, never silently (Decided by Paul, 2026-12-13)

Amends §9.4, §11.1, §13. The spike showed the ASR models are large. Whisper large-v3-turbo is 1.6 GB, and Parakeet adds more. They download from Hugging Face on first use, with no warning, in the middle of a run. smolscribe must not do that.

- The Doctor screen and first-run setup list each model the config needs, with its size and whether it is cached in `~/.cache/huggingface/hub`.
- A model setup screen lets the user pick the model, for example by size or RAM, and starts the download with a progress bar. The download runs as a Textual worker, so it can be cancelled.
- The chosen model is saved to `config.toml`.
- Processing never starts a download. If the model is missing, processing stops and opens the model setup screen.
- `smolscribe doctor` on the command line reports missing models and the command that fetches them.

## D19. A pause writes silence, not a gap (Decided, 2026-12-13, Paul can overrule)

Amends D12. During a pause, each track writes zeros in place of the audio it gets. The real audio is never written to disk, so the pause is still off the record. The WAV files stay aligned with the session clock, so the process stage needs no map from WAV time to session time, and every stage still runs again from the files alone. The cost is disk space for the paused time. Parakeet gave no text on silence in P2, so the zeros add no utterances.

## D20. smolscribe writes its own WAV files (Decided, 2026-12-13)

Amends §6.1, §6.2. catap writes its WAV to a temporary file and renames it at stop, and a normal WAV writer sets the sizes in the header only at close. After a `kill -9`, both leave a file that does not play. So catap runs in streaming mode (`on_buffer`), and `capture/wav.py` writes mono 16-bit PCM and puts the sizes into the header about once a second. A crash loses at most the last second. The tap gives float32. `capture/pcm.py` changes it to 16-bit with the standard library, so v1 needs no `numpy` to record. The headless `record` command takes `/p` on stdin to pause, so D12 and D19 can be checked before the TUI.

## D21. Voice notes record the mic only, with no consent questions (Decided by Paul, 2026-12-13)

Amends §1, §6.2, §11.4. smolscribe also records solo voice notes. `smolscribe record --mic-only` starts no system tap, writes no `system.wav`, gives no silence warning, and asks no consent questions, because nobody else is on the recording. `meta.toml` has no `[consent]` table, and `[capture]` has no `system_source` with `system_missing = false`. That is how later stages tell a voice note from a meeting where the tap failed. The note has no `consent` line in its front matter. A profile cannot choose this, because the wizard picks the profile after stop. The TUI (P7) offers a voice note mode on its start screen.

## D22. Config and the library API come before the TUI (Decided, 2026-12-13, Paul can overrule)

Amends D11, §11, §15, plan.md P7 to P15.

The handoff says the TUI talks only to `api.py` (§11), but the old plan built `api.py` after the TUI (old P13). Every TUI screen also needs config: the vault, the profiles, the model. So P7 is config, profiles, the user template folder and `api.py`, with no UI. The TUI steps follow. The old P7 is split: P8 is the recording path, which Paul uses most, and P9 is doctor and model setup. Scope is the same as D11.

## D23. Config schema v1 (Decided, 2026-12-13, Paul can overrule)

Amends §8. The handoff example is out of date: `screencapturekit`, `blackhole_device`, `sample_rate = 16000`, `mlx-whisper`, `vad` and the case flag no longer apply (D1, D2, D10, P4). The v1 file:

```toml
config_version = 1

[general]
user_name = "Paul"
vault = "~/Vault"
default_folder = "Meetings/Inbox"
sessions_dir = "~/.local/share/smolscribe/sessions"
audio_retention_days = 7
ask_keep_audio = true
require_consent = true

[capture]
mic_device = "default"
warn_speakers = true

[asr]
backend = "parakeet-mlx"
model = "mlx-community/parakeet-tdt-0.6b-v3"

[dictionary]
terms = ["Kraken"]
replace = { "crack end" = "Kraken" }

[llm]
enabled = false
base_url = "http://localhost:11434"
model = ""                 # picked from Ollama's /api/tags in settings
num_ctx = 32768
prompt_file = "prompts/summary.md"
send_dictionary = true

[profiles.meeting]
label = "Meeting"
template = "default.md.j2"
folder = "Meetings/Inbox"
summary = true

[profiles.voice_note]
label = "Voice note"
template = "default.md.j2"
folder = "Voice notes"
summary = false
```

- The parser follows the store parsers (`store/fields.py`): strict, with the file, the key and the reason in each error. pydantic is listed in the handoff but is not added. The strict parser already exists, and one way to validate is simpler than two. Add pydantic only if the settings screen needs errors that this parser cannot give.
- The handoff's 1:1, standup and planning profiles are not shipped, because their templates do not exist. Paul's example note becomes the first custom template.
- `llm.enabled` starts false, because no model name is safe to assume. P14 sets it from the models Ollama has.

## D24. The recording screen shows a live transcript (Decided by Paul, 2026-12-13)

Amends §1 (non-goals), §11.1, D17. Paul chose live text on the recording screen. This is new v1 scope.

- **The live text is a preview.** The batch `process` stage still makes `transcript.jsonl`, with the dictionary and the chunk merge from P6. Live text can differ. The note always comes from the batch transcript.
- **Live text is kept.** Each final live line is appended to `live.jsonl` in the session folder, flushed like `events.jsonl`. After a crash, the text up to the crash survives. No stage reads it, so every stage still re-runs from the audio.
- **The engine is a sliding window with LocalAgreement-2 (P8a, 2026-12-14).** Every `chunk_s` seconds, one worker thread runs the batch `model.generate` on the last `window_s` seconds of each channel, in turn. A token is final when two passes in a row agree on it. This is the policy of ufal/whisper_streaming (Macháček et al. 2023). The model keeps full attention and is never switched, so one model serves both channels and the shared-model risk is gone. No new dependency.
- **Defaults: `chunk_s = 2`, `window_s = 12`.** Paul's 3-minute live run on the built-in mic: delay from speech to final text p50 3.3 s, p90 4.8 s; WER against the batch transcript 0.055; RTF 0.09; MLX peak 2.2 GB; GPU p50 69% (idle 0%). Paul judged the text 95% right, with the errors from his accent.
- **Config.** Paul wants the live latency tunable. P7's schema gets a `[live]` table with `chunk_s` and `window_s`, and the settings screen (P14) shows them.
- **Streaming was rejected.** parakeet-mlx 0.8.1 `transcribe_stream` with local attention dropped whole sentences (gaps of 15 to 25 s in 3 minutes). Its best setting (4 s chunks, right context 32) gave WER 0.40 and p50 4.9 s. Smaller chunks were worse, and so was per-window mel normalization. Other facts found: its token times restart at each `add_audio` call, its local attention runs only as a Metal kernel, and with the default context `(256, 256)` a word is final only after about 20 s.
- **GPU load.** The window engine keeps the GPU busy (p50 69% with one silent channel). Proposed for P8: skip a pass when the new chunk of a channel is silent. Fast replays at full speed made Paul's Mac hot. In the live run, the mic had no input overflows. The run had no call, so call stutter is not checked yet.
- **MLX threads.** MLX streams are thread-local, so the worker loads the model on its own thread and does all MLX work there.
- **No model, no live text.** If the model is not cached, the recording screen shows the notes only, with a hint to open model setup. Recording never waits for a model.
- Notes, bookmarks and speaker marks show inline in the live text at their session times.

## D25. TUI keys and stop (Decided, 2026-12-13, Paul can overrule)

Amends §11.2. Recording keys: `n` note, `b` bookmark, `s` speaker mark, `p` pause (D12), `space` stop, `?` help. Stop always asks "Stop recording?" first, because `space` is easy to hit. Textual quits on `ctrl+q` and shows a hint on `ctrl+c`. During a recording both open the same stop question, so the app never quits without writing `ended_at`. While the note input is open, all keys go to the input. Review keys stay as §11.3.

## D26. The summary uses the standard library and an explicit context size (Decided, 2026-12-13, Paul can overrule)

Amends §3, §10. The summariser calls Ollama's `/api/chat` with `urllib.request` and reads the NDJSON stream line by line. That drops `httpx2` and the `ollama` client, so P11 adds no dependency. Each request sets `options.num_ctx` from config, because Ollama's own default is 4096 tokens on smaller Macs and cuts a long prompt without an error (see Grounding). Before the call, smolscribe estimates the prompt size (characters / 4). If it is over about 80% of `num_ctx`, it stops and says so, and writes no summary. Summary by time chunks stays in v1.1 (§10). The model has no default name. The settings screen lists `/api/tags`.

## D27. Where review edits live (Decided, 2026-12-13, Paul can overrule)

Amends §7, §11.3.

- Speaker labels and text edits go into `transcript.jsonl`, which already has `speaker`, `edited` and `raw`.
- `events.jsonl` stays the live record and is never rewritten. When review moves or adds a note, it writes the full note list to `annotations.jsonl`. Merge reads `annotations.jsonl` when it exists, else `events.jsonl`.
- A re-run of ASR (`r`) gives new utterances, so labels and edits cannot carry over. Review warns first, then renames the old file to `transcript.prev.jsonl` before it writes the new one.

## D28. Retention deletes only processed audio (Decided, 2026-12-13, Paul can overrule)

Amends §12. Retention runs when the TUI starts. It deletes `mic.wav` and `system.wav` only for a session that has `transcript.jsonl` and a `delete_after` date in the past. It never deletes audio of an unprocessed or unfinished session, and never deletes a text file. Each delete goes to the log. The sessions screen shows sizes and deletes audio only after a confirm.

## D29. Permission checks without a new dependency (Decided, 2026-12-13, Paul can overrule)

Amends §3, §11.1, §13. No public API reads the System Audio Recording permission, and the mic check needs `pyobjc-framework-AVFoundation` (see Grounding). Doctor opens the mic for one second. Exact zeros mean the permission is probably missing, and doctor shows the System Settings link. For system audio, doctor says it cannot check, and the recording screen keeps the P5 silence warning. Doctor warns, but does not block. If the mic check gives false results on the Mac, ask Paul to add `pyobjc-framework-AVFoundation`.
## D30. `Transcriber` takes 16 kHz samples and returns segments (Decided, 2026-12-13, Paul can overrule)

Amends D3, §9.1. The P6 signature is:

```python
class Transcriber(Protocol):
    backend: str
    model: str

    def transcribe(self, audio: Audio) -> list[Segment]: ...
```

`Audio` is mono float32 at 16 kHz. `Segment` has `start`, `end` and `text`, in seconds from the first sample.

- The pipeline reads each WAV and resamples it (D10) in `asr/audio.py`, with numpy. So resampling has tests that run without MLX, and a later backend gets 16 kHz audio for free.
- The pipeline, not the backend, adds the capture offset, gives the ids, applies the dictionary, and sorts the two channels into one list. That logic is in one place and the fake backend tests it.
- `terms` is out, because D2 uses greedy decoding with no booster. Add it back if a term gets missed. `channel` is out, because no backend uses it.
- parakeet-mlx's own `transcribe(path)` reads audio with ffmpeg, and `from_pretrained` downloads a missing model. The adapter needs neither. It finds the model with `huggingface_hub.try_to_load_from_cache` (D18), and it copies the 120 s / 15 s chunk loop from parakeet-mlx 0.8.1 so that it can take samples.
- A re-run moves a transcript that has labels or edits to `transcript.prev.jsonl` first, as the re-plan's D27 says for review.
- Dependencies (Paul, 2026-12-13): `parakeet-mlx` and `huggingface-hub` with a darwin marker, `numpy` on all platforms. Both come with parakeet-mlx already.

## D31. Hugging Face offline mode during sessions (Decided by Paul, 2026-12-14)

Amends D18. smolscribe sets `HF_HUB_OFFLINE=1` before it imports the ASR adapter, unless the shell already sets it. So recording and processing never contact the Hub, and the "unauthenticated requests" warning cannot show there. huggingface-hub 2.7.0 reads the variable once, at import (`constants.HF_HUB_OFFLINE`). A model download is an explicit step: today the `hf download` command, and in P9 the model setup screen, which downloads in a child process with offline mode off.

## D32. A profile can append each session to one note (Decided by Paul, 2026-12-13)

Amends D5, D23. Paul wants one note per person for repeated 1:1s, as well as one note per session.

- A profile has `write = "new"` (the default) or `write = "append"`. A config without the key means `new`.
- `smolscribe.write(session, profile, name=...)` writes to the vault. An `append` profile needs a note name. The P10 wizard lists the notes in the profile folder and lets the user pick one or type a new name. A path template such as `{{ participant }}.md` was not chosen, because speaker names are often unknown or "Them" at write time.
- The template gets `running_note` (its `name`, and `appending`, which is false when this session creates the note). The default template writes the frontmatter only when it creates the note. Each session is a `## date time title` entry with `###` sections. The frontmatter keeps the values of the first session, because smolscribe never edits it.
- In a running note, each block ID starts with the session id, for example `^2026-12-13-140005-t-00-15`, so IDs stay unique in one note. New notes keep the D8 IDs.
- D5 still holds. The writer opens the note in append mode and adds bytes only at the end. It reads only the last byte, to start the entry on a new line. A write of the same session twice adds it twice.

## D33. The summary asks Ollama to fail, not to cut (Decided, 2026-12-14, Paul can overrule)

Amends D26. Grounded on 2026-12-14 against docs.ollama.com (`/api/chat`, errors, context length) and the Ollama source on `main` (`api/types.go`, `server/routes.go`, `server/prompt.go`).

- `ChatRequest` has `truncate` and `shift`. Both default to true. With `truncate` true, `chatPrompt` drops the oldest messages until the prompt fits `num_ctx`, and it always keeps the last message, even when that message alone is too long. With `shift` true, a full context during the reply shifts out old tokens. Neither case gives an error. smolscribe sends `truncate: false` and `shift: false`, so a full context fails instead. Go's JSON decoder ignores unknown fields, so an older Ollama ignores both.
- The D26 check (characters / 4 over 80% of `num_ctx`) still runs first, so a long transcript stops before the call. With `truncate: false`, an over-long prompt gets HTTP 400 and `"the prompt is longer than the context length currently available to the model; ..."` (P11 live check). smolscribe adds the hint to set a larger `llm.num_ctx`.
- An error comes as `{"error": "..."}`. Before the stream starts, it has an HTTP status (404 means the model is missing). After the stream starts, it is a line in the stream, and the status stays 200. A stream without `done: true` is incomplete. smolscribe treats each of these, and `done_reason: "length"`, as no summary.
- The request goes through an opener with no proxy, so the transcript never leaves the Mac through `HTTP_PROXY`.
- The prompt is the prompt file as the system message, then one user message: the session type, the title, the terms to spell (dictionary terms and replacement targets, when `send_dictionary` is true), and the merged timeline as `[mm:ss] Speaker: text` lines with notes, bookmarks and pauses.
- `summary.md` is written only after a full reply. A failed summary keeps the old file (§13 never deletes it). `smolscribe summarise <session>` runs only the summary stage from `transcript.jsonl` and re-renders `note.md`. `process` makes a summary when `llm.enabled` and the profile's `summary` are true, and `--summary` or `--no-summary` changes that for one run. A failed summary in `process` is a warning, and the note is still written.

### P11 live check (Paul's Mac, 2026-12-14)

- Model `qwen2.5:14b` on Ollama's llamacpp runner, 100% GPU.
- Short test session (5 utterances, `num_ctx` 8192): 427 prompt tokens, 11 s.
- A fake 30-minute transcript (450 utterances, `num_ctx` 32768): 8183 prompt tokens, 62 s wall time. `ollama ps` showed 15 GB with a context of 32768.
- The summary kept the four parts and the owner rule. One run put an "Owner not known" line under Decisions. A repeated fake transcript tests size and speed, not quality.

## D34. Live text details for P8 (Decided, 2026-12-14; the silent skip by Paul)

Amends D24.

- **Silent skip (Paul, 2026-12-14).** A channel gets no pass when its new chunk is below -50 dBFS RMS and it has no pending words. A silent chunk after speech still gets one pass, so the pending words become final. Then the open line ends. The tap gives exact zeros when nothing plays, and a pause writes zeros (D19), so neither uses the GPU.
- **Draft line.** The recording screen shows the words that are not final yet as a dim line at the end. They appear one pass (2 s) before the final line. Paul asked for less delay in P8a.
- **`[live]` is optional in the config file.** A file from before P8 has no `[live]` table, and the strict parser would reject it. A missing table gives `chunk_s = 2.0` and `window_s = 12.0`. A table that is present is strict. `window_s` must be at least 3 times `chunk_s`, so two passes hear each word.
- **One worker.** One thread loads the model (MLX streams are thread-local) and serves both channels in turn. `live.jsonl` is opened only when the model loads, so a session with no model has no `live.jsonl`.
- **Audio while the model loads (amended 2026-12-16).** Before, the feeds kept no audio until the model loaded (about 3.7 s on 4 vCPU), so the live text lost the first words of a meeting, and the live times were late by the load time. Now the engine turns on the feeds before the recording starts. The worker catches up one chunk at a time when the model is ready. When there is no model or it fails, the feeds drop their audio. The L6 gate test now plays the call at once and checks that the first live line starts within 0.5 s of the transcript.
- **Resampling.** Each chunk goes through `asr/audio.py` `to_16k`, as in batch.
- **Model check.** `asr/cache.py` finds the model in the Hugging Face cache without MLX, for the start screen. `huggingface_hub` moves to this adapter in the import contract.

## D35. Doctor and model setup details for P9 (Decided, 2026-12-14, Paul can overrule)

Amends D18, D29, D31.

- **Static sizes.** The model list and its sizes are part of smolscribe (`asr/catalog.py`), from a dry run on 2026-12-14. The Models screen does not ask the Hub when it opens, so it sends nothing until the user starts a download. The list has four parakeet models: `tdt-0.6b-v3` (default, 25 languages, 2.5 GB), `tdt-0.6b-v2` (English, 2.5 GB), `tdt-1.1b` (English, 4.3 GB) and `tdt_ctc-110m` (English, 0.5 GB). Only v3 is tested on the Mac. A model in the config that is not in the list shows at the end.
- **Child process.** `python -m smolscribe.asr.download REPO` runs `snapshot_download` with `allow_patterns` set to `config.json` and `model.safetensors`, first with `dry_run=True` for the total of the files to download, then with a `tqdm_class`. The child writes JSON lines to stdout. Checked in huggingface-hub 2.7.0 and with real downloads in the container: `snapshot_download` makes three bars from `tqdm_class`, and the "Reconstructing" bar counts the bytes written to disk. It turns the bar off when stderr is not a terminal, so the child forces `disable=False`.
- **Progress is the larger of two counts (Paul's Mac check, 2026-12-14).** The "Reconstructing" bar alone stayed at 0 on Paul's Mac. Xet writes to disk in large blocks: in a check in the container, the first update came at 230 MB, 1 s after the network bytes started. The child reports the larger of the received bytes ("Downloading bytes" bar) and the written bytes. After a download, the screen shows "✓ Downloaded" or "Cancelled" with the model name.
- **Cancel stops the child.** A progress class that raises does not stop the other download threads. The app stops the child process instead. huggingface-hub 2.7.0 writes each file to `blobs/<etag>.<random>.incomplete` and never resumes it, so the app deletes the `.incomplete` files that the child made. A cancelled download starts again from zero. The `huggingface-hub` floor moves to 2.7.0.
- **Model choice.** Enter on a model that is on disk saves it to `asr.model`. Enter on a missing model downloads it, then saves it. The screen returns True when the model in the config is on disk (P10 uses this).
- **Checks.** Each capture adapter has `checks()` (§19.2): the mic records one second (D29), and the tap reads the permission (D41). `asr/cache.py` checks the model. Ollama is checked only when `llm.enabled` is true, and it only warns. Disk warns under 1 GB free. Only a "fail" makes `smolscribe doctor` exit with 1: wrong platform, macOS before 14.2, or no model.
- **Keys.** `d` opens Doctor and `s` opens Models on the start screen. `m` opens Models from Doctor. In the app, the model fix is "m: Models". `smolscribe doctor` prints the `hf download` command.

## D36. The wrap-up screen after stop (Decided, 2026-12-14, Paul can overrule)

Amends §11.1, §12, D22.

- **One form, not steps.** The wizard is one screen with a row for each choice, so a meeting with good defaults needs only a title and `ctrl+s`. `Esc` means "later": the choices stay in `meta.toml`, and the session stays unprocessed.
- **Audio.** "Delete in N days" sets `keep_audio = false` and `delete_after` to today plus `audio_retention_days`. "Keep" sets `keep_audio = true` and no date (D28). The row shows only when `ask_keep_audio` is true. Otherwise the audio is deleted after N days.
- **Summary.** The row shows only when `llm.enabled` is true and `llm.model` is set. The summary runs after the transcription through `api.summarise` (P11). A `SummaryError` gives a note with no summary and the reason on the result screen (§13).
- **Folder.** The folder from the wizard replaces the profile folder for this write only. The config does not change. The list skips hidden folders such as `.obsidian` and `.trash`, and stops at 2000 folders.
- **Progress and cancel.** `Transcriber.transcribe` takes an optional `progress` callback (D30). parakeet calls it before the first 120 s chunk and after each chunk. Cancel raises from the callback, so it takes effect at the next chunk or channel. `transcript.jsonl` and the vault do not change on cancel.
- **Missing model.** The app does not start processing without the model. It opens the Models screen (D35). When you leave that screen with a model on disk, processing starts with the new config.
- **Layers.** `smolscribe.wrapup` sits between `cli` and `api`. It holds the wizard types and the TUI backend (`api.Recordings` plus `wrap_up`). The TUI imports `api`, `model` and `wrapup` only.

## D37. Review between transcription and write (Decided, 2026-12-14, Paul can overrule)

Amends §11.1, §11.3, D27, D36.

- **Flow.** `ctrl+s` in the wizard transcribes, then opens the review screen. `w` writes the note (and runs the summary, when the wizard turns it on). `Esc` in review is "later", the same as the wizard. Review always opens, so a session with no changes costs one key press. `WrapUp.process` is now `transcribe`, `review` and `write`.
- **Labels.** `l` labels one utterance. `L` labels the run: the utterances on the same channel next to the cursor with the same speaker as it. Utterances on the other channel do not end a run. Names for Tab come from this session (labels, then marks, then the user name), then from past sessions. `recent_speakers` now also reads review labels from `transcript.jsonl`.
- **Notes.** `a` adds a note with the start time of the utterance. `m` moves a note or bookmark to after another utterance, and the note gets that utterance's start time (0.0 before the first utterance). Both write the full list of notes and bookmarks to `annotations.jsonl` (D27). `Session.read_timeline_events` gives speaker marks and pauses from `events.jsonl` and notes from `annotations.jsonl` when it exists. The render and the summary prompt read it. No note delete or note text edit in v1.
- **Re-run copies.** `keep_reviewed_transcript` copies the reviewed transcript to `transcript.prev.jsonl` instead of moving it. So a cancelled re-run keeps `transcript.jsonl`, and review can open again. This also applies to `smolscribe process`.
- **Layers.** `smolscribe.review` sits beside `smolscribe.api`. The TUI imports `api`, `model`, `review` and `wrapup`.

## D38. Sessions list and retention details for P13 (Decided, 2026-12-14, Paul can overrule)

Amends §12, §13, D28.

- **When.** Retention deletes on the `delete_after` day and after it. It deletes only `mic.wav` and `system.wav`, by name, in the session folder. A session with an unreadable `meta.toml` keeps its audio.
- **Log.** Each delete writes `audio_deleted_at` to the `[retention]` table of `meta.toml`. The app shows one message with the number of sessions and the bytes. There is no separate log file.
- **By hand.** `x` on the sessions screen deletes audio only for a session with `transcript.jsonl`, after a `y`. Audio is the only copy of an unprocessed session, so nothing deletes it.
- **Unfinished sessions.** The start screen shows the number of sessions without a transcript ("2 not processed"), and `l` opens the list. It does not ask a question at each start. `Enter` on such a session opens the wizard. `WrapUp.duration` reads the WAV length when `duration_s` is missing (D6).
- **Reopen review.** `Enter` on a transcribed session opens review. `w` opens the wizard first, because `meta.toml` keeps no folder or running note, then writes. A second write makes a new note (D5).
- **Layers.** `smolscribe.sessions` sits beside `api` and `review`. It gives the TUI rows (`SessionRow`) and the delete calls.

## P1 spike log

Note, 2026-12-13: a run with audio only in its last few seconds gave `silent_fraction` 0.96 and a false permission warning. The spike now warns only when `captured_only_silence` is true.


Run 1, 2026-12-13, headphones (AirPods Pro), macOS 27.2.1, arm64:

- Mic works. The AirPods mic gives 24 kHz mono, so D10 (keep the native rate) holds.
- The system tap opened at 48 kHz mono float32, but every buffer was zero (`captured_only_silence = true`). This matches a missing System Audio Recording permission. Paul is granting it to the terminal app and re-running.
- First buffers arrived 329 ms (mic) and 376 ms (system) after session start. Callback arrival is not capture time, so the speakers run measures real alignment.

Run 2, headphones, after granting System Audio Recording to the terminal:

- System audio: -17.8 dBFS RMS, 21% silent (gaps in the video). Mic: -28.2 dBFS, 2% silent. Both channels hold sound, so D1 holds. The Swift helper, ScreenCaptureKit, and BlackHole fallbacks are not needed.
- The alignment numbers from this run are noise. With headphones, the mic does not hear the system audio. The spike now skips alignment on a headphones run.

Run 3, speakers, built-in MacBook Pro mic at 48 kHz:

- The mic trails the system channel by 76.8 ms at the start and 76.6 ms at the end, so drift is -0.2 ms over 20 s. That is about 1.6 samples at the 8 kHz analysis rate, which is measurement noise.
- The 77 ms is output latency plus input latency plus the speaker-to-mic air path. The tap reads audio before the speakers play it.

Conclusions:

- Store per-source offsets in `meta.toml` as the handoff says. No drift correction in v1. Notes are placed at second-level precision, so a 77 ms offset does not change where any note lands.
- Re-check drift on the first real 60-minute recording. Add a correction only if drift goes over 100 ms per hour.
- The first time a terminal records, it needs the System Audio Recording permission. Without it, the tap gives silence, not an error, so `doctor` must check for this (§13).

## Open questions for Paul

1. An example note for the first custom template (Paul said he will send one).

## D39. Settings, dictionary and prompt screens for P14 (Decided, 2026-12-14, Paul can overrule)

Amends §11.1, D23, D24.

- **Open.** `c` on the start screen. The screen reads `config.toml` again, so a change by hand shows too. A file with an error shows the error and the screen does not open.
- **Edit, then save.** Changes stay in a copy until `^s`. The top bar shows "Unsaved". Save uses `config.save` (P7): it parses the new text with the strict parser, keeps the comments with tomlkit, and makes a backup. A rejected save shows the parser error and keeps the changes. `Esc` with changes asks "Discard changes?".
- **No restart.** The backend replaces its config after each save, also the copy in the model setup, so the next recording and wrap-up use it.
- **Fields.** `asr.backend` does not show, because v1 has one backend. The model row opens the Models screen (P9). `[live]` shows as Chunk and Window under Transcription (D24).
- **Ollama model.** A picker over `/api/tags` (`summary/ollama.list_models`, the urllib adapter). You can type a name, also when Ollama is down. Picking a model sets `llm.enabled = true` (D23).
- **Profiles.** `a` adds a profile from a label, with the name as a snake_case slug, `default.md.j2`, the default folder, no summary and `write = "new"`. `x` deletes one after a question. One profile must stay.
- **Dictionary.** A replacement is typed as `heard = correct`, the same form as `process --replace`. The test line uses `Dictionary.spans`, so a replaced part shows in the accent colour. A one-word source gets "⚠ one word" (§9.3). `Esc` keeps the changes in the settings copy. `^s` saves at once.
- **Prompt.** Edits the `llm.prompt_file` file, or the shipped prompt when the file does not exist. Save makes a backup of the old file. The preview is the user message that `build_prompt` makes for the newest session with a transcript.
- **Help line (Paul, 2026-12-14).** Under the values, a grey line says what the selected value does. Paul asked for it, so it is an exception to the rule of no explanations on a screen.

## D40. Smol in the app (Decided by Paul, 2026-12-14)

Amends D17. The mascot is called Smol (Paul, 2026-12-14). Its first name was Mochi. P15 split (Paul, 2026-12-14): this part puts Smol in the TUI. The installer, release and docs logo are separate work.

- **Code.** `tui/widgets/smol.py` holds the Smol body, the frames and the actions from `spikes/mascot_sprites.py`, with only the half-block renderer. The other spike bodies (Inky, Pip, mini) and palettes are not ported.
- **Colour (Paul, 2026-12-14).** Smol is always Catppuccin Mocha Mauve `#cba6f7`, in every theme. The other sprite colours also come from the Mocha palette: highlight and shade = Mauve mixed with white or near-black, blush = Red, pencil and sparkle = Yellow, pencil tip = Green, marks = Lavender.
- **Where.** Bottom-right corner of the start, processing and written screens (not recording, see below). The start screen shows `idle` (Paul, 2026-12-14). Not on the "Not written" screen, and not on the wizard, review or settings screens.
- **Actions.** Recording: `listening` while a channel level is above 0.35 (about -39 dBFS), held for 4 ticks (1 s) so short gaps do not flicker, else `idle`. Paused: `sleeping`. Processing: `writing`, and `thinking` while the summary step runs. Written: `done`.
- **Face.** The recording status bar starts with a one-line face for the action, for example `(˘ᵕ˘)♪`.
- **Calm recording screen (Paul, 2026-12-15).** After two real meetings, Paul said the big Smol on the recording screen takes attention. The recording screen now has no big Smol, only the face in the status bar. The face moves with the recording tick (0.25 s): idle blinks about every 4 s, listening swaps `♪` and `♫`, sleeping grows `z`, `zZ`, `zZz`. Every face has the same width, so the meters do not move. The live text keeps two empty lines under the last line. The processing screen shows a spinner beside the step that runs (10 frames a second), because Ollama gives no progress for the summary.
- **Mascot settings (Paul, 2026-12-15).** Paul asked for a Mascot section in Settings. Optional `[mascot]` table: `body` (`blob`, `cat`, `octopus`; the cat and the octopus are the spike's Pip and Inky), `colour` (9 Catppuccin Mocha colour names, default `mauve`; this replaces "always Mauve"), `size` (`normal` or `mini`; mini bodies are 8x6 pixels, from the spike's mini), `animate` (default true; false shows the first frame of each action), `recording` (default false; true puts the full Smol on the recording screen). The section shows a live preview. Paul chose to keep the full Smol on the start, processing and written screens.
- **Frames.** 10 frames a second with `set_interval`. Screenshots set `smol.FRAME_S` very high, so each shot shows the first frame of the action and the docs check stays stable.

## D41. Doctor reads the System Audio Recording permission (Decided, 2026-12-14, Paul can overrule)

Amends D29, D35. Paul saw "Not checked" for system audio when the permission was on. No public API reads this permission, and a test recording cannot tell a missing permission from no sound (the tap gives zeros in both cases). The private `TCCAccessPreflight("kTCCServiceAudioCapture", NULL)` in `/System/Library/PrivateFrameworks/TCC.framework` reads it. insidegui/AudioCap uses it (`AudioRecordingPermission.swift`): 0 is allowed, 1 is denied, and other values mean not asked yet. `capture/system_tap.py` calls it with `ctypes`, so it adds no dependency. "Allowed" is ok. "Not allowed" warns. If the framework or the symbol is missing, the check says "Not checked", as before. TCC checks the responsible process, which is the terminal app. Not yet checked on Paul's Mac.

## D42. Templates folder, seed and preview (Decided, 2026-12-14, Paul)

Amends D22, D23 and §7.5. Paul asked to keep his templates in his Obsidian vault and to see a template with fake data.

- **Folder.** `general.templates_dir`, default `"templates"`. A relative path starts in the config folder, the same rule as `llm.prompt_file`. A config without the key gets the default.
- **`.md` templates (Paul chose, 2026-12-14).** A user template can end in `.md.j2` or `.md`. Obsidian edits only `.md` files without a plugin. A `.md` template in the vault shows in Obsidian search, and that is accepted.
- **Seed.** `smolscribe templates seed FOLDER` and `s` on the Templates screen. It copies each shipped template without `.j2`, and the templates of the old folder with their names. It opens each file with mode "x", so a file that exists stays (D5). It sets `templates_dir` and moves each profile that uses a shipped template to the copy, then saves the config with a backup. A user template with a shipped name moves with its name and the profile keeps it.
- **Preview.** A fixed sample session (three speakers, two notes, a bookmark, a pause, a summary, a note before the first words). `smolscribe templates preview [TEMPLATE] --out DIR [--append]` writes `<name> preview.md`, then `<name> preview 2.md` (FileWriter, D5). The Templates screen renders the preview live, shows a Jinja error with its line, `a` shows the append form, and `w` writes the preview to a vault folder.
- **Modules.** `templates.py` (layer with `summary`) and `templates_cli.py` (layer with `wrapup`). The TUI reaches them through `Settings`.
- **Seed row and path completion (Paul, 2026-12-14).** Paul could not find seed on the Templates screen. Settings, Templates has Folder, Seed (Enter seeds Folder after a question) and Templates. Path inputs (Vault, Sessions, Prompt file, Folder) complete folder names with Tab (`tui/paths.PathSuggester`). A Settings row cuts the start of a long value with `…`, because a wrapped value went to a hidden second line.

## D43. The curl installer (Decided, 2026-12-14, Paul can overrule)

Amends §18.2, D1.

- **Python 3.12.** The installer runs `uv tool install --upgrade --python 3.12`. CI tests 3.12 (D16), so a user gets the same Python. `--upgrade` makes a second run upgrade in place.
- **Source.** The default is `smolscribe` from PyPI. The first argument pins a version (`0.1.0` or `v0.1.0`). `SMOLSCRIBE_SOURCE` takes any source that `uv tool install` accepts. It is the only way to install before the first PyPI release, and the CI `installer` job uses it with the checkout. A version and `SMOLSCRIBE_SOURCE` together is an error.
- **uv.** If uv is missing, the installer runs the official uv installer with `UV_NO_MODIFY_PATH=1`, so it does not change a shell profile. It then finds uv in `UV_INSTALL_DIR`, `XDG_BIN_HOME` or `~/.local/bin`.
- **Homebrew** is only checked for the Ollama hint (`brew install ollama`, else the download page). The installer installs nothing with it.
- **Permissions.** The next steps name Microphone and System Audio Recording, not Screen Recording (D1).
- **Root.** The installer stops when it runs as root.
- **Hosting** (Paul, 2026-12-14). `install.sh` lives only in this repo. The smolscribe.dev deploy workflow (phalt/smolscribe.dev) copies it from the latest release tag into the site root. While this repo is private, it reads the file through the GitHub API with a fine-grained token (Contents: read on this repo only). After the repo is public, it reads `raw.githubusercontent.com/phalt/smolscribe/<tag>/install.sh` with no token. The release workflow starts a site deploy with `repository_dispatch`, so the site serves the new script after each release. Contract: `repository_dispatch` to phalt/smolscribe.dev with `event_type: smolscribe-release` and `client_payload: {"tag": "<tag>"}`. The site reads it with the secret `SMOLSCRIBE_READ_TOKEN`, and fails the deploy unless the first line is `#!/bin/sh` and the last line is `main "$@"`.
- **Upgrade** (Paul, 2026-12-14). `smolscribe upgrade` runs `uv tool upgrade smolscribe`. It works only when `uv-receipt.toml` is in `sys.prefix`, which `uv tool install` writes. smolscribe makes no automatic version check, because that is a network call on each launch (privacy page). A pinned install stays pinned, and uv says so.

## D44. Capture settings (Decided, 2026-12-14, Paul can overrule)

Amends §11.4 and the config in §16. Paul asked for the `[capture]` settings before release.

- **Mic.** `capture.mic_device` is a device name from PortAudio (`sounddevice.query_devices`), or `default` for the macOS input device. Settings, Capture, Mic lists the connected input devices. A name that is not connected does not stop a meeting: smolscribe records the macOS input device, warns, and `meta.toml` keeps the device that it recorded. PortAudio reads the device list once, so a new device shows after a restart.
- **Speaker warning.** When a meeting starts (not a voice note) and `capture.warn_speakers` is true, smolscribe warns if the macOS output device name contains "speaker" ("MacBook Pro Speakers"). Wired headphones are "External Headphones", and AirPods have their own name, so they do not warn. A monitor or USB speaker without "speaker" in its name does not warn: a false warning on each meeting is worse than a missed one. `doctor` adds an Output warning with the same rule. No echo suppression in v1.

## D45. No public library API in v1 (Decided by Paul, 2026-12-15)

Amends D11, D22, §2, §11, §18.1, §18.4, §18.5, §18.6.

smolscribe is a TUI tool. The TUI is the main interface. The CLI commands stay. A public Python library API is not in v1.

- `smolscribe/__init__.py` exports only `__version__`. `smolscribe.Session`, `render`, `write`, `summarise`, `Transcriber`, `Utterance`, `Summary`, `Summariser`, `SummaryError` and `config` are no longer re-exported.
- `api.py` stays as an internal layer. The CLI, `wrapup.py` and the TUI backend call it, and the import-linter contract still stops `smolscribe.tui` from importing `capture`, `asr`, `store`, `summary` or `writers` directly. `api.py` is not a stable surface and can change in each version.
- The docs have no "Use smolscribe from Python" section and P15 has no `api.md` page.
- §18.6 drops "A Python script can `import smolscribe` and render a session to Markdown without starting the TUI". `smolscribe.api` still loads without Textual, and a test keeps that.

## D46. Mute the microphone during a recording (Decided, 2026-12-15, Paul asked, details can be overruled)

Paul asked for a mute key: a person next to him spoke in a different meeting, and his mic recorded them.

- **Key.** `m` on the recording screen mutes and unmutes the microphone. It is a toggle, like `p`. The help screen lists it.
- **Audio.** While muted, the mic track writes zeros, the same as in a pause (D19), so `mic.wav` stays aligned with the session clock. `system.wav` continues. The live text gets the zeros too, so no mic lines show.
- **Events.** `events.jsonl` gets `{"type": "mute", "action": "start" | "end"}`. Files stay the truth of what was recorded.
- **Pause and mute are separate.** Resume does not unmute. The mic is silent while `paused or muted`.
- **Note.** The note and the review do not show a mute. The mute hides a voice that is not part of the meeting, so a "muted" line in the note gives no value. `merge` ignores the event.
- **Screen.** The top bar shows `MIC MUTED` in the record colour next to `REC`. The timeline shows `✕ mic  Mic muted` and `● mic  Mic on`.
- **CLI.** `smolscribe record` has no mute command in v1. Paul uses the TUI.

## D47. Cap the MLX cache (Decided, 2026-12-15, Paul can overrule)

Paul saw smolscribe use about 11 GB in real meetings. `spikes/memory.py` measured 10 minutes of a real session on Paul's Mac. The MLX arrays were 1.3 GB (the bfloat16 weights), with a peak of 3.3 GB while processing. The MLX cache of freed buffers grew to 7.0 GB, and the footprint to 7.2 GB. MLX caches freed buffers up to about 1.5 times the GPU working set. The parakeet-mlx loader also reads the 2.5 GB float32 weights and casts them to bfloat16, and the float32 buffers go to the cache.

- The parakeet adapter sets `mx.set_cache_limit` to 256 MB, evaluates the weights, and calls `mx.clear_cache` once the model loads.
- With the cap and cache clears, the same run stayed at a footprint of 1.2 to 1.8 GB.

## D48. Delete lines in review (Decided by Paul, 2026-12-15)

Amends D27, D37.

- `d` on the review screen deletes the line under the cursor at once, with no question. Paul asked for "any line", and a question on each line was too slow.
- `u` undoes the last delete and puts the line back at its old place in its file. The screen keeps a stack of deletes, so `u` again undoes the one before. The stack ends when the review screen closes.
- A transcript line goes out of `transcript.jsonl`. A note or bookmark goes out of `annotations.jsonl` (D27), so D37's "No note delete in v1" no longer holds. `events.jsonl` still never changes.
- A pause cannot be deleted. Pauses come from `events.jsonl` only, and the note must show the off-the-record gap.
- After the review screen closes, only a re-run (`r`) gives the deleted utterances back, with new ids.

## D49. A ready screen after the consent questions (Decided, 2026-12-15, Paul asked, details can be overruled)

Paul asked for a "Ready?" screen after the two consent questions. Before, the meeting started to record as soon as he answered the second question.

- **When.** The ready screen shows after a "yes" to both consent questions. A voice note, and a meeting with `general.require_consent = false`, start to record at once, as before: they ask no questions, so the start key is the go.
- **Keys.** `Enter` starts the recording. `Esc` goes back to the start screen, and nothing records.
- **Consent time.** `meta.toml` keeps the time of the answers, not the time of `Enter`.

## D51. Slow checks run before a push, not in CI (Decided by Paul, 2026-12-15)

Amends D13.

CI ran `make check` on a macOS runner for each PR and for each push to `main`. GitHub bills macOS minutes at 10 times the Linux rate. One run took about 10 minutes, or about 97 billed minutes. From 13 to 15 December, CI used about 6,700 billed minutes. The free plan has 2,000 a month. Of the 10 minutes, the lint, type, import and docs checks took 4 s. The docs media check took about 3 minutes, the tests in `tests/tui/` about 2.5 minutes, and the real-app tests about 3 minutes. The other tests took about 25 s. All of them also pass on Linux.

- `make check-fast` runs the lint, type, import and docs checks and the tests that do not start the app. CI runs it on `ubuntu-latest`, only for pull requests. A new push to a PR cancels the old run.
- `make check-slow` runs the docs media check, `tests/tui/` and `tests/e2e/`. `make check` runs both.
- The git pre-push hook in `scripts/hooks/` runs `make check`. It skips tag and `gh-pages` pushes, and a commit that `make check` already passed on with a clean tree (2026-12-17, so a release does not run the checks four times). `make install` and `make hooks` turn it on. A SessionStart hook in `.claude/settings.json` turns it on in cloud sessions. CLAUDE.md tells agents never to skip it and to put its output in the PR body.
- The installer job runs on `macos-15` only when `install.sh`, `upgrade.py` or its workflow changes. `install.sh` supports only Apple Silicon.
- 2026-12-24: the hook stops when the pushed commit is not the checked-out commit, or when new files are not committed. `make check` records a commit only when nothing changed during the run. `make check` and `make check-fast` turn the hook on, because a cloud session that starts outside the repository does not run the SessionStart hook.
- 2026-12-24: the repository is public, so GitHub's standard runners are free. Paul still keeps the slow checks in the hook, not in CI.
- Risk: `git push --no-verify` skips the hook, and CI does not catch it. A PR can merge with an out-of-date screenshot or a failing real-app test. Paul chose this risk over the cost.

## D52. Linux support in v0.1 (Decided by Paul, 2026-12-15)

Amends §1 (non-goals), §4.1, §18.2, §18.6 and §19. Lifts the "no Linux in v1" rule. The build plan is section L in [plan.md](plan.md).

Spike in a cloud container (Ubuntu 24.04, x86_64, 4 vCPU, no GPU, 2026-12-15). The clip is a 10.4 s LibriSpeech sample.

| Test | Result |
|---|---|
| `onnx-asr` 0.13.0, Parakeet TDT 0.6B v3 int8 (640 MB), 10.4 s | 0.78 s (RTF 0.075), 1.3 GB peak RSS, text correct |
| Same, 125 s | RTF 0.10, 2.2 GB peak RSS |
| Same, 626 s in one pass | Fails at about 5 minutes with an attention broadcast error |
| parakeet-mlx 0.8.1 on `mlx[cpu]` 0.32.5, 10.4 s | RTF 8.7. Not usable |
| `parec -d @DEFAULT_MONITOR@ --raw --format=s16le --channels=1 --rate=48000`, PulseAudio null sink | Records the played clip as mono 16-bit PCM |
| Transcribe that recording | Empty text when the audio starts mid-word. Correct with 1 s of silence in front |
| `sounddevice` on Ubuntu (system PortAudio 19.6) | ALSA host API only. The device list is `pulse` and `default` |

- **Scope (Paul).** Linux ships in v0.1 alpha. No new version label.
- **Target.** `linux-x86_64` on Ubuntu with PipeWire first. Paul tests on his Lenovo with Ubuntu. `linux-aarch64` only after a real test.
- **ASR.** The same Parakeet TDT 0.6B v3 model through `onnx-asr` with ONNX Runtime, CPU only (Paul). Backend name `onnx-parakeet`, model `istupakov/parakeet-tdt-0.6b-v3-onnx`, int8. This replaces the handoff's `faster-whisper` row: D2 dropped Whisper, and MLX on a Linux CPU is too slow. The adapter keeps the 120 s chunk loop with 15 s overlap, and the token merge moves to a shared `asr/merge.py`. Each pass gets a short silence in front.
- **Dependency (Paul).** `onnx-asr[cpu,hub]` on Linux only. `huggingface-hub` on all platforms.
- **Capture.** One `pulse` adapter for both channels. It runs `parec` from `pulseaudio-utils` as a subprocess and reads raw PCM from stdout. The call channel records `@DEFAULT_MONITOR@`. The mic channel records the PulseAudio source in `capture.mic_device`, and `default` means `@DEFAULT_SOURCE@`. The mic list comes from `pactl list sources short`, without `.monitor` sources. This works on PipeWire through `pipewire-pulse` and on PulseAudio. No new Python dependency.
- **Speakers.** The active port of the default sink contains `speaker`.
- **Platform.** `platform.py` returns a profile per machine: sources, ASR backend, default model and platform checks. Config validation uses the current platform's registries.
- **Doctor.** `check_macos` runs only on darwin. Linux checks the audio server (`pactl info`), `parec` on PATH, the mic and the monitor. Linux has no permission prompts.
- **Installer.** Accepts `Linux x86_64`. Checks for `parec` and `pactl`, and prints the package command for the distro if one is missing. No `sudo`. The curl line is the same on both systems.
- **Gate.** Doctor reports Linux as "not supported yet" until Paul runs a real call end to end on Linux (§19.3).

### D52 addendum: live text on a CPU (L4, 2026-12-15)

Spike `spikes/live_cpu.py`, cloud container (x86_64, 4 vCPU). It runs the real live engine at real-time pace on two channels with LibriSpeech clips. "Call" is one channel speaking at a time. "Nonstop" is both channels speaking all the time.

- **The int8 model dropped whole sentences.** Its encoder output differs from the full-precision encoder (cosine 0.79 per frame). The full-precision ONNX encoder matches parakeet-mlx (cosine 1.0) and gives the same text on the same features. So `onnx-parakeet` now uses the full-precision files (2.5 GB, the same size as the Mac model). This amends the "int8" item above.
- **No silence in front of a pass.** On 54 windows of 12 s, a 1 s pad gave 13 empty passes and no pad gave 8. The spike that asked for the pad started mid-word on an int8 encoder. This amends "Each pass gets a short silence in front".
- **The model itself sometimes gives no text** for a 12 s window of clear speech, and sometimes stops early. parakeet-mlx does this too (2 of the 54 windows with its own features). One 120 s pass over audio with long digital silences: WER 0.21 and 0.16 with parakeet-mlx, 0.36 and 0.04 with ONNX. The batch 120 s chunks stay.
- **Live engine (amends D24 and D34).** Before L4, a channel with nonstop speech stalled: once the final text was more than one window behind, each pass started mid-word and no two passes agreed. Now a full window leaves out the tokens in its first 0.5 s (`EDGE_S`), a pass starts at a word when the final text is behind that edge, pending words before the pass's first token are dropped, and an empty pass on speech keeps the pending words for up to 2 passes. Offline WER (3 min, chunk 2 s): nonstop 0.75 and 0.47 before, 0.08 and 0.11 after. Call 0.04 before and after. The Mac uses the same engine.
- **CPU (full precision, real time, 3 min, chunk 2 s, window 12 s).** One pass takes 0.69 s on 4 threads, 0.84 s on 3 and 1.09 s on 2. One worker serves both channels in turn, so the busy share is passes times pass time over wall time. Nonstop: 4 threads 0.67 busy, 3 threads 0.82, 2 threads 1.04 (falls 17 s behind). Call: 0.46 busy on 4 threads. Delay from speech to final text: call p50 3.3 s, p90 6.2 s; nonstop p50 4.7 s, p90 12.7 s. WER: call 0.04, nonstop 0.13. Peak RSS 3.0 GB (int8 was 1.7 GB).
- **Threads.** `asr/onnx.py` sets `intra_op_num_threads` to the core count minus one, so one core stays free for `parec`, the WAV writer and the app. `inter_op_num_threads` is 1.
- **Defaults stay** `chunk_s = 2`, `window_s = 12` on both backends: 3 threads on 4 cores keep up. Fewer than 4 cores is not measured: 2 threads fall behind on nonstop speech, so such a machine may need `chunk_s = 3`. Paul cannot test on Linux (2026-12-16), so these container numbers are the basis.

### D52 addendum: the Linux gate (L6, 2026-12-16)

Paul cannot test on Linux (2026-12-16: "we will have to go based on our educated assumptions"). So a test replaces the "Gate" item above: L8 turns Linux on when `make test-linux` passes.

- **The test.** `tests/linux/test_call.py` starts a private PulseAudio server with two null sinks. The call sink plays one side of a 27 s call and the room sink, through a remapped source, plays the other side into the mic. The test records with the real `pulse` sources and live text on the real ONNX model, runs `smolscribe process`, and writes the note into a vault. Each turn must keep 80% of its words on the correct channel, in the live text, the transcript and the note. Doctor must pass with no failures on the same server. A voice note records only the mic. The clips are LibriSpeech (CC BY 4.0). The run takes about 80 s on 4 vCPU.
- **Where it runs (D51).** `make check-slow` runs `make test-linux`, so the pre-push hook runs it. It skips on a Mac. In a Claude Code cloud session, or with `SMOLSCRIBE_LINUX_AUDIO=1`, a missing tool or model fails the run, and `make test-linux` first runs `scripts/linux-test-setup.sh` (apt `pulseaudio pulseaudio-utils`, and the 2.5 GB model). The SessionStart hook runs the same script at session start, with the model in the background. CI does not run it.
- **Found by the test: cut at digital silence (amends D2).** The batch transcript lost the turn "A man said to the universe, Sir, I exist." on the call channel in 3 of 6 runs. The model stopped early on a 32 s file that was 67% exact zeros, and gave the full text with 1 s of zeros added at the end, so the cause is the model, not the capture. `process/pipeline.py` now transcribes each part between runs of 1 s or more of exact zeros on its own, with 0.25 s of the silence on each side (`asr/audio.sound_spans`). Exact zeros come from the call channel when nobody talks (the Mac tap and a PulseAudio monitor) and from a pause (D19). A real mic always has some hiss, so the mic channel is not cut. Both backends use the cut, because parakeet-mlx stops early too (L4). After the change: 6 of 6 runs pass, and 0 of 28 offline variants lose a turn (2 of 28 before).
- **What it does not prove.** PipeWire (`pipewire-pulse`) instead of PulseAudio, a real sound card, a Bluetooth headset, the TUI screens on Linux, and CPUs with fewer than 4 cores.
- **Installer job.** L5 (PR 58) adds the Ubuntu installer job to `installer.yml`.

### D52 addendum: the real app in the gate (2026-12-24)

`tests/linux/test_real_app.py` drives the real `smolscribe` command in a terminal through a simulated call, from the start screen to the note in the vault. Before this, no automatic test showed the recording, stop or processing screens of the real app. The gate also needs the speaker voices model and runs the real voice split (D54).

## D53. Delete a model on the Models screen (Decided, 2026-12-18, Paul asked, details can be overruled)

Amends D18. Paul downloaded all four MLX models and uses one. The Models screen could download a model but not delete it.

- `d` on the Models screen deletes the highlighted model after a `y`/`n` confirm. A delete cannot be undone (the model must download again), so this screen asks first, unlike review (D48).
- `d` works only on a model that is on disk and is not the model in the config. This keeps `ready()` true. To delete the model in use, use a different model first.
- The delete uses `huggingface_hub.scan_cache_dir().delete_revisions(...)` on every cached revision of the repo, in `asr/cache.py`. This API also handles blobs that other repos share. The models folder can hold models from other apps. The docs say so.
- The top bar shows "On disk" with the sum of the catalog sizes of the models on disk.
- Later models, for example a speaker model, use the same rows: a catalog entry with a repo and files. Download and delete go by repo, so they need no change. Only "use" is specific to the ASR model.

## D54. Speaker suggestions after a recording (Decided, 2026-12-18)

Amends the handoff non-goal "Speaker diarisation beyond the two channels". Paul asked for a step after the recording that suggests who spoke. He picked "voice clusters, then LLM names" (2026-12-18). The mic channel stays the user. Only the system channel is split.

Other tools use the same two steps. MacWhisper splits voices on the Mac. AssemblyAI maps "Speaker A" to a name from cues in the text. Google's DiarizationLM uses an LLM to correct the voice split, not to replace it. Granola reads names from the meeting app window, which smolscribe cannot do. Text alone cannot tell two voices apart, so an LLM-only step was not chosen.

Spike `spikes/diarise.py`, cloud container (x86_64, 4 vCPU):

- **Library.** `sherpa-onnx` 2.0.4 (Apache 2.0, 2.9 MB macOS arm64 wheel, Linux wheels too). Offline diarisation: pyannote segmentation 3.0 (5.7 MB) and a speaker embedding model (titanet small 40 MB, or wespeaker ResNet34 26 MB). CPU only. It is a new dependency, and the models are a new download for the models screen.
- **Real meetings.** AMI IS1009a (14 min, 4 people in one room, a hard case with much overlap). With the count of speakers given: DER 21% to 25%, and 86% of turns of 3 s or more get the right voice. With the count found from a threshold: titanet 0.8 gives 9 voices, 0.9 gives 6, DER 26% and 29%. Too many voices is the safer error: the user gives two voices the same name. Too few voices puts two people under one name. Time: about 0.1 of the audio length on 4 threads (6 min for a 1 hour call).
- **Test call.** 69 s, three TTS voices on the system channel and the user on the mic, with name cues in the text. Wespeaker at threshold 0.7 found 3 voices and put 14 of 16 lines in the right voice. Titanet joined two of the voices at 0.6 and higher. Same-model TTS voices are closer than real voices, so this test is harder on the voice split and easier on the names than a real call.
- **Names from text rules.** "Priya, can you..." votes for the next other voice. "Thanks Sam" and "Morning Sam" vote for the voice before. On the test call: 2 of 3 voices named, both correct, and the third left empty.
- **Names from Ollama.** A free-form name was wrong with `llama3.2:3b` (copied whole lines as names) and `qwen3:4b`. With the names said in the call as a fixed list (JSON schema enum): `qwen3:8b` named all 3 voices correctly in 35 s on the CPU. `llama3.2:3b` and `qwen3:4b` named 1 of 3. So the LLM step needs an 8B model or larger, and it must pick from a list.
- **Not measured.** A real call on Paul's Mac, call codecs, and speed on Apple Silicon.

Proposed app change, for Paul to approve:

1. `process` runs the voice split on `system.wav` after the transcript, when a diarisation model is installed. It writes `voices.jsonl` (segments). Each system utterance in `transcript.jsonl` gets a `voice` key ("A", "B"). It re-runs from files, as every stage does.
2. Review shows the voice letter on unlabelled system lines. A new key names a voice: every line of that voice gets the name, and `u` undoes it.
3. The name step uses the text rules first. When the summary model is set, Ollama picks from the names said in the call. Review shows the names as suggestions, not as labels, until the user accepts them.
4. The models screen lists the diarisation models, and can download and delete them. PR 74 (D53) adds delete to that screen.

### D54 addendum: Paul's recordings (2026-12-18)

Paul ran `spikes/diarise_report.py` on 5 real calls (7 to 30 min, 3 to 5 people in his speaker marks, no review labels), with wespeaker at threshold 0.7 and `gemma4:e4b`.

- **Too many voices.** Threshold 0.7 gave 4 to 18 voices for 1 to 5 people. With the count of people given, it gave the right count. The test call (TTS) needed 0.7, so real call audio needs a higher threshold. Round 2 runs 0.8 and 0.9.
- **Names from text failed.** The name list held filler words ("Um", "Oh", "Like"), because the rules took any capitalised word at the start of a sentence. The LLM picked from that list or made up names. Real calls rarely address people by name. Round 2 takes a name only when the call has it capitalised inside a sentence, or when it is in the speaker marks, and adds "I'm Henry".
- **Speaker marks are a coarse truth.** A mark stays on every line until the next mark, and Paul uses "All" for several people. Round 2 scores against the first 2 call lines after each mark, and checks each mark against the voices named by the other marks.
- **Marks name voices.** New in round 2: the voice that speaks first after a mark gets that name. This uses what the user already does live, and a voice then carries the name to all of its lines, not only the lines up to the next mark.
- **LLM order effect.** On the test call, `qwen3:8b` named 3 of 3 voices right when the names came in the order they were said, and 0 of 3 when the same names came in alphabetical order. The LLM step is not reliable enough to build first.

### D54 addendum: round 2 on Paul's recordings (2026-12-18)

Same 5 calls, wespeaker, `gemma4:e4b`. Truth is the first 2 call lines after each speaker mark (80 lines). "Mark check" names the voice at each mark from the other marks only.

- **Voice count.** Threshold 0.9 gave 1 to 7 voices for 1 to 5 people, and 0.8 gave 2 to 10. The count from the marks gave the right count. Near-mark lines in a voice whose main person is theirs: 63 of 80 at 0.9, 62 of 80 with the count.
- **Names from marks.** Mark check at 0.9: 31 right, 14 wrong, 21 no vote. With the count: 33 right, 14 wrong, 18 no vote. So a name from the marks is right about 70% of the time. Per call it went from 14 of 18 and 10 of 10 down to 0 of 3 (a call with 3 marks).
- **Names from text.** Now almost never wrong, and almost never there: only "I'm Henry" fired.
- **LLM.** `gemma4:e4b` was wrong on most lines, and timed out after 900 s on a call with one voice. Not worth building.
- **Result.** A voice split helps the user label: one label per voice, not per line. It is not exact enough to label lines without the user. Names from marks are a useful first guess, not an answer.

### D54 decision: voice labels in review (Paul, 2026-12-18)

Paul chose voice labels in review, with no LLM step. This replaces the proposed change above.

1. **Process.** When the "Speaker voices" model is on disk, `process` (CLI and TUI) splits `system.wav` after the transcript. The count of people is the count of different names in the speaker marks ("All", "Everyone", "Them", "Others", "Room" are not names). Without marks, the threshold is 0.9. It writes `voices.jsonl` (`start`, `end`, `voice`) and gives each call utterance the `voice` with the most overlap. Voices are lettered by first speech. A re-run reads `voices.jsonl` and does not split again. Mic lines never get a voice.
2. **Suggestions.** Not stored. Review works them out each time: a speaker mark votes for the voice of the first call line from 1 s before to 15 s after it, and "I'm X", "I am X", "my name is X", "this is X" vote for the voice that says it. The most votes wins.
3. **Review.** An unlabelled call line shows `A · Priya?` (or `A` with no suggestion), muted. `v` labels every line of the voice under the cursor, with the suggestion prefilled. `u` undoes any label. The note and summary use only labels, never suggestions.
4. **Models screen.** The last row "Speaker voices" (pyannote segmentation 3.0 and wespeaker ResNet34 LM, 32.5 MB in two Hugging Face repos) downloads and deletes like the ASR models. It is not an `asr.model` choice.
5. **Dependency.** `sherpa-onnx>=2.0.4`, imported only in `smolscribe.asr.voices`.
6. **Later additions (Paul, 2026-12-18).** Each name and each unlabelled voice has its own colour from a per-theme palette (`Palette.people`), on the review and recording screens. `asr.voices` (Settings > Transcription > Voices, default true) turns the split off. `v` labels only the lines with the same label as the cursor line, so hand labels stay. D56 (delete transcript) also deletes `voices.jsonl`.
7. **Skip per session (Paul, 2026-12-18).** The wrap-up form has a Voices row (`Choices.voices`, not saved in `meta.toml`). It starts at off, and `update_voices` skips the split, when the speaker marks name exactly one person (not counting group names).
8. **Processing line (Paul, 2026-12-18).** The processing screen shows a short, light line under the bars for the step that runs, from a small set per step, changing every 4 s. Paul asked for it, so it is an exception to the terse UI text rule.

## D55. Offer dictionary words after an edit in review (Decided, 2026-12-18, Paul asked, details can be overruled)

Amends D39, D48. Paul found the Dictionary screen in Settings hard to reach, and an edit in review is where he sees a misheard word.

- **When.** After `Enter` saves an edit on the review screen, a list "Add to dictionary?" opens if the edit implies a replacement. No list opens otherwise.
- **How.** A word diff (`difflib.SequenceMatcher`) of the old text and the new text, in `asr/dictionary.suggest`. No model: the diff is fast, gives the same result each time, and works without Ollama. Each `replace` run of up to 4 words on each side gives `heard = correct`. Added or removed words, new words that are all lower case and 3 letters or fewer, a capital on the first word, and a source that the dictionary already has (case-insensitive) give no pair.
- **List.** Each pair starts selected. `Space` toggles, `e` edits a pair as `heard = correct` (Paul, 2026-12-18: adjacent changed words make one broad pair, so he trims it), `Enter` adds, `Esc` skips. A one-word source gets "⚠ one word", as on the Dictionary screen.
- **Save.** The pairs go into `dictionary.replace` with `config.save` (backup, comments kept). Then the new pairs apply to the `text` of each line in the session with `edited = false`, so the same mistake in other lines is fixed at once. `raw` does not change, and a re-run gives the same text.
- **Config after review.** The wrap-up starts again from the saved config after the review screen closes, so a re-run and the summary prompt use the new words.

## D56. Delete the transcript files of a session (Decided, 2026-12-18, Paul asked, details can be overruled)

Amends D28 and D38. Paul could delete audio, but the JSON and other files from transcription stayed for ever. He wants to delete them by hand or automatically. The note in the vault is the output and stays.

- **Files.** `transcript.jsonl`, `transcript.prev.jsonl`, `live.jsonl`, `events.jsonl`, `annotations.jsonl`, `summary.md` and `note.md`. `meta.toml` stays, so the session keeps its row (date, title, length). The audio keeps its own retention.
- **By hand.** `t` on the sessions list, "Delete transcript", after a `y`/`n` confirm, like `x` for audio. Only on a transcribed session.
- **Automatic.** `general.transcript_retention_days`, default `0` (off). A config without the key gets `0`. At app start, smolscribe deletes the files of each session with a transcript whose `retention.note_written_at` is that many days or more before today. `WrapUp.write` sets `note_written_at` when the vault write succeeds. A session with no note in the vault has no `note_written_at`, so it is never deleted automatically: the transcript is then the only copy of the text.
- **After.** `meta.toml` gets `retention.transcript_deleted_at`. The row state is "Scrubbed". It cannot be reviewed or processed again, and its words leave the start screen count. Its audio can still be deleted, by `x` or by audio retention.
- **Wrap-up save** now keeps the other `[retention]` values (`audio_deleted_at`, `note_written_at`). Before, each save replaced the table.

## D57. Ask your notes (Decided, 2026-12-18, Paul asked, details can be overruled)

Paul wants to ask a question about past meetings and have Smol answer it. Local models only. Paul approved the mockups on 2026-12-18 and picked "profile folders only".

- **Source.** The vault notes in the folders of the profiles and `general.default_folder`, with subfolders. A folder pattern stops at the first placeholder (`Meetings/{{ date }}` gives `Meetings`). Not the session files: D56 can delete them, and the note has Paul's edits. Not the whole vault (Paul, 2026-12-18).
- **Index.** `notes-index.jsonl` in the sessions folder: a head line with the embedding model, then one line per note with path, mtime, SHA-256 and chunks with their vectors. Plain text, as the rules ask. Each open of the Ask screen embeds new and changed notes and drops deleted ones. It saves every 25 notes and when it stops. A different model starts the index again.
- **Chunks.** Split at headings, then packed paragraphs up to 900 characters. Each chunk keeps its title, date (front matter, or a dated heading in a running note), heading path, first block ID (else the heading, for the Obsidian link) and first clock.
- **Models.** Ollama `/api/embed` with `ask.embed_model` (default `embeddinggemma`, with its document and query prompts), and `llm.model` for the answer, streamed with the summary client. No new Python dependency: numpy does the cosine search.
- **Answer.** The 6 nearest chunks with a score of at least 0.15. With none, Smol says it cannot find it and calls no model. The prompt asks for `[n]` citations and one to four sentences. The sources are the cited chunks; with no citation, the best ones within 0.1 of the top score, up to 3. Each source shows the chunk line that shares the most words with the question and the answer.
- **Screen.** `a` on the start screen. Smol, a speech bubble, sources, a question field. `Enter` asks, or opens the selected source with an empty field. `↑↓` select. `Esc` stops an answer, then goes back. Smol: writing while it reads notes, thinking while it answers, done after, sleeping on a problem.
- **Open.** `obsidian://open?vault=<vault folder name>&file=<path>#<block or heading>`, with `open` on the Mac and `xdg-open` on Linux (`platform.Profile.opener`).
- **Doctor.** An "Ask" check: info when `llm.model` is empty, warn when Ollama or the embedding model is missing.

## D58. People on the start screen (Decided, 2026-12-18, Paul picked layout A, details can be overruled)

Paul asked for talk-time stats: the people he is in sessions with most, and how much each speaks. Paul picked mockup A from two: a **People** panel beside the 7-day bars.

- **Data.** No new stored data. For each transcribed session, smolscribe merges `transcript.jsonl` and `events.jsonl` as the note does: a review label first, else the last speaker mark on that channel. Talk time is the sum of `end - start` of the lines of each name. A line with no label and no mark has no name and does not count. Unconfirmed voice suggestions (D54) do not count.
- **Who.** The names from the last 30 days. Not `general.user_name`, and not "All", "Them" or "Everyone" (case is ignored). Most sessions first, then most talk time.
- **Panel.** Name, a bar of talk time (scaled to the top person on screen), the session count and the talk time. Below about 20 columns it shows only the name and the count, and the title is "People". The `-tiny` layout (under 80 columns) hides it. Colours are the person colours of the theme (D54).
- A session whose transcript was deleted (D56) does not count.

## D59. A title and tags from the summary (Decided, 2026-12-18, Paul asked, details can be overruled)

Amends D15, D33. Paul liked "auto title and tags" so the vault stays tidy, and asked that action items come out of the summary prompt.

- **One more Ollama call, after the summary.** The input is the summary, not the transcript, so the call is short (a few hundred tokens). The request uses Ollama structured outputs: `format` is a JSON schema with `title` and `tags` (verified against `docs/api.md` and `api/types.go` on Ollama `main`, 2026-12-18). The summary stays free Markdown, so a custom prompt file keeps working. No call when there is no summary.
- **Known tags.** The prompt lists the tags of the other sessions in `sessions_dir` (from their `labels.toml`, most used first, up to 200), and asks for a known tag when one fits. This keeps one tag for one subject. The vault is not read.
- **Clean up.** Tags become Obsidian tags: lowercase, `#` removed, other characters to `-`, digits-only tags dropped, at most 5. The title loses quotes and a final full stop, at most 80 characters.
- **Storage.** `labels.toml` in the session folder (`title`, `tags`). `meta.toml` does not change, so the wizard field stays empty and a re-run of `summarise` replaces the suggestion. The transcript scrub (D56) keeps `labels.toml`: it is the title of the row.
- **Title.** A title from the wizard always wins. The wizard Title placeholder is `Auto` when the summary is on and the feature is on. Without a title, the suggested title names the note, the `{{ title }}`/`{{ slug }}` folder placeholders and the sessions list.
- **Prefilled title (Paul, 2026-12-19).** Paul asked to see the suggested title prefilled, not `Auto`. The wizard runs before the summary, so the app now runs the summary as its own stage after review (`WrapUp.summarise`), then opens a Title input with the suggestion over the processing screen. `Enter` writes the note with that title and saves it to `meta.toml`. `Esc` goes back to review. The CLI asks nothing.
- **Tags in the note.** The template gets `tags` (a list). The default template writes `tags: [...]` in the frontmatter of a new note, and a `#tag #tag` line under each running-note entry, since a running note's frontmatter never changes.
- **Config.** `llm.title_and_tags`, default `true`. A config without the key gets `true`. Settings > Summary > Title and tags.
- **Failure.** A failed or bad reply is a warning (CLI) or a "No title or tags" line (Saved screen). The note is still written with the summary.
- **Action items.** The shipped prompt already asked for action items with owners. They are now Obsidian tasks (`- [ ] Sam: ...`), so Paul can tick them in the vault. A prompt file in the config folder does not change.

## D60. Nemotron streaming as a second speech model (Decided, 2026-12-22, Paul asked, details can be overruled)

Amends D2, D24, D52. Paul asked for open, offline speech models besides Parakeet, with a focus on live text. Research (2026-12-20): smolscribe needs a time for each token and no text on silence. RNN-T and CTC models give both. Encoder-decoder models (Whisper, Canary, Moonshine, Qwen3-ASR, Voxtral) give no token times or loop on noise. In a test, Moonshine v2 through sherpa-onnx wrote "The first is the first is..." for 10 s of hiss.

- **Model.** NVIDIA Nemotron 3.5 ASR Streaming 0.6B (OpenMDW 1.1 licence, 32 languages that work without fine-tuning), as the INT4 ONNX export `onnx-community/nemotron-3.5-asr-streaming-0.6b-onnx-int4`. The download is 0.79 GB: the encoder, decoder and joint graphs and `vocab.txt`. The VAD and tokenizer files of the export are not used. Short name on screen: `nemotron-3.5-streaming`.
- **Backend `onnx-nemotron`** (`asr/nemotron.py`), on the Mac and on Linux. It uses only `onnxruntime` and numpy. Paul approved `onnxruntime` as a Mac dependency (2026-12-22). The feed sizes, the cache shapes, the language ids and the decoder loop come from `nemotron_speech.cpp` and `examples/python/model-asr.py` in microsoft/onnxruntime-genai, which the export targets. onnxruntime-genai itself is not a dependency.
- **Features.** NeMo log mel frames (128 Slaney mels, centred 512-point STFT, Hann 400, pre-emphasis 0.97, no normalisation), made in pieces as audio arrives. The filters and frames match the onnx-asr NeMo features (a test checks this on Linux).
- **Encoder.** Each call gets 56 new mel frames (560 ms, the size of the export) and the last 9 frames of the call before. The first chunk gets 9 silent frames and the last chunk is padded with silent frames. `lang_id` is 101, so the model finds the language.
- **Decoder.** Greedy RNN-T, at most 10 tokens per 80 ms frame. A token gets the time of its frame. Language tags such as `<en-US>` and the lone word mark before them are dropped. The decoder often gives a full stop only when the next speech starts, so a punctuation token takes the time of the word before it. Batch transcripts also end a sentence at a pause of 1.5 s, because the model can leave out a full stop.
- **Live text (amends D24).** A backend with `stream()` is a streaming backend. `LiveChannel` feeds each chunk to the stream once and the tokens are final at once: no window, no agreement, no re-reading. Silent chunks go to the stream too, so its times stay session times. `live.window_s` does nothing for this backend.
- **Processing.** `transcribe` streams the whole file through the same model, 10 s per feed. There is no 120 s cut.
- **Models screen.** It lists the models of every backend that runs on the computer, the backend in use first. `Enter` on a model saves its backend too. A name longer than the column ends in `…`.
- **Evidence (container, 4 vCPU, LibriSpeech call clips).** 0.23 to 0.28 s of CPU per second of audio per channel, 120 to 160 ms per chunk, about 1.0 GB RSS (Parakeet fp32 ONNX live used 3.0 GB, L4). All four turns right, with "wraps" for "raps" once. Hiss and exact zeros gave no text. `make test-linux` records the simulated call with both backends.
- **Not measured.** Speed on Paul's Mac. INT4 accuracy against the full model: the export's own card shows German FLEURS WER 12.3 against about 8.3 for NVIDIA's full model, and gives no English figure.

## D61. Theme files (Decided, 2026-12-22, Paul asked, details can be overruled)

Amends D17, which had no user theme files.

- **File.** One TOML file per theme in `themes/` next to `config.toml`. The file name is the value of `ui.theme`: letters, digits, `-` and `_`. A file cannot replace a built-in theme.
- **Keys.** The palette keys except `accent_light`, which no screen shows (it takes the value of `accent`), plus `label`, `dark` and `base`. All are optional. `base` names a built-in theme, not another file, and gives the missing values. Colours are `#rrggbb` only, because Rich and Textual do not share a list of colour names. Unknown keys fail, as in the config.
- **Errors.** `ui.theme` can be any text in the config parser, so a bad theme never stops the app or a CLI command. The app starts with the default theme and shows the error. The theme list shows the error of each bad file.
- **Reload.** The app reads the files at start and each time the theme list opens. No file watcher.
- **Code.** The built-in palettes and the loader are in `config/themes.py`. `tui/theme.py` keeps the active palette.
- Smol keeps its own colours (D40 rule: the same in every theme).

## D62. Hidden Smol surprises and items (Decided by Paul, 2026-12-22)

Amends D40. Paul asked for something pseudorandom, based on a hash of the time or the speech. He saw the mockups and picked both parts: surprise animations and items.

- **Surprises.** On the start screen only. SHA-256 of the 10-minute clock slot: 1 slot in 6 has one of 6 animations (butterfly, shooting star, hide, bubble, rain, tiny Smol). It starts after 3 s and plays once in its slot. Nothing is stored. SHA-256 of the date makes 1 day in 50 a gold day, also only on the start screen. `mascot.animate = false` turns both off.
- **Items.** 10 items with weights, from Sprout (20) to Wizard hat (1). SHA-256 of the session ID and the `raw` transcript text: 1 session in 4 gives an item. `raw` does not change in review, so an edit does not roll again. The roll picks only from items that Smol does not have, so all 10 take about 40 sessions. The TUI wrap-up rolls after the note is in the vault. The CLI does not.
- **Storage.** `smol-finds.jsonl` in the sessions folder: item, session ID, date. Not the words and not the hash, because a hash can confirm a guess of a short text. An error in this file never stops the note.
- **Screens.** The written screen shows `✧ Smol found a wizard hat`, and Smol wears it there. `mascot.item` (default `none`) is what Smol wears on all screens. The list shows `???` for an item that Smol did not find. The config accepts any item name, so an edit by hand works.
- **Sizes.** Smol gets 2 more rows on the start screen and when it wears an item. A mini Smol wears nothing (8 pixels are too few). The recording screen shows only the face, as before. With `mascot.recording = true`, the full Smol there wears the item.
- **Code.** `finds.py` (roll and file), `tui/widgets/items.py`, `tui/widgets/surprises.py`. The bodies and frames moved from `smol.py` to `sprites.py`.

## D63. A vault for one run (Decided, 2026-12-22, Paul asked, details can be overruled)

Paul asked for the Obsidian plugin to open smolscribe on the vault that Obsidian has open. Before this, the vault came only from `general.vault`.

- **Interface.** The option `--vault FOLDER` is on the top command, so it works for the app and every subcommand. Typer reads the same value from `SMOLSCRIBE_VAULT`. The plugin sets the environment variable, not the option, because an older smolscribe ignores an unknown variable but stops on an unknown option.
- **One source.** The CLI checks that the folder exists, then writes the absolute path to `SMOLSCRIBE_VAULT`. `config.load()` reads the variable and replaces `general.vault`. So every caller of `config.load()` sees the same vault. This includes the Settings screen and the note writer.
- **Saving.** `config.save()` writes the file's own `vault` when the value in memory is still the override. A vault that the user changes in Settings during the run is saved, unless the new value is the override path itself. The override still applies until the run ends.
- **Not done.** There are no per-vault config files and no vault list in the app.
