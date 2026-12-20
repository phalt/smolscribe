# v1 build plan

This plan turns [handoff.md](handoff.md) and [decisions.md](decisions.md) into PRs. Each PR is one change with its own proof. A box is checked only with evidence: a test, a command and its output, or a recording.

"Live" means a run on Paul's Apple Silicon Mac. CI runs on a `macos-15` arm64 runner, which has no microphone or call audio, so CI proves the pure code and the live boxes prove capture and ASR.

## Landing order and dependencies

| PR | Change | Depends on | Can run in parallel with |
|---|---|---|---|
| P0 | Scaffold, licence, spec, capture spike script | none | none |
| P1 | Capture spike results (Paul runs `spikes/capture.py`) | P0 | P3 |
| P2 | ASR spike (`spikes/transcribe.py`), pick backend | P1 | P3, P4 |
| P3 | Domain types and session store | P0 | P1, P2 |
| P4 | Merge, dictionary, render, file writer | P3 | P1, P2 |
| P5 | `smolscribe record` with mic and tap adapters | P1, P3 | P4 |
| P6 | `smolscribe process` with the chosen transcriber | P2, P4, P5 | none |
| P7 | Config, profiles, user templates, `api.py` layer (D22, D23, D45) | P6 | P11 |
| P8a | Live transcript spike (`spikes/live.py`, D24) | P6 | P7 |
| P8 | TUI: start screen, consent, recording with live text (meeting and voice note) | P7, P8a | P11 |
| P9 | TUI: doctor and model setup (D18, D29) | P8 | P11 |
| P10 | TUI: wizard, processing, write | P9 | P11 |
| P11 | Summary through Ollama, CLI first (D26) | P7 | P8 to P10 |
| P12 | TUI: review (D27) | P10 | P13 |
| P13 | Retention, unfinished sessions, sessions screen (D28) | P10 | P12 |
| P14 | TUI: settings, dictionary and prompts screens | P10, P11 | P12, P13 |
| P15 | Installer, release workflow, docs site, domain, mascot | P14 | none |

The order changed on 2026-12-13 (D22). The old P13 (library API) moved into P7, because the handoff says the TUI talks only to the API (§11). The old P7 split into P8 and P9, so the recording screen lands first. On 2026-12-15 Paul removed the public library API from v1 (D45). `api.py` stays as the internal layer that the CLI and the TUI call.

All of handoff §18 and §20 is in v1 (decisions.md D11).

## P0. Scaffold

- [x] Files: `pyproject.toml`, `uv.lock`, `LICENSE`, `src/smolscribe/{__init__,__main__,cli}.py`, `tests/test_cli.py`, `Makefile`, `mkdocs.yml`, `docs/`, `CHANGELOG.md`, `.github/workflows/ci.yml`, `spec/`, `spikes/capture.py`, `CLAUDE.md`.
- [x] Result: `uv run smolscribe --version` prints `smolscribe 0.1.0`.
- [x] `make check` passes: ruff, ty, import-linter (1 contract kept, and it fails on a probe `import sounddevice`), Zensical strict build (fails on a probe broken link), pytest (1 test).
- [x] CI: green on `macos-15` (PR 1, `test` job).

## P1. Capture spike

- [x] Paul runs `uv run spikes/capture.py --seconds 30` with headphones on, then `--speakers` with headphones off, with a video playing and speech. Run 1 found silent system audio, see the P1 log in decisions.md.
- [x] Live: `report.json` shows `silent_fraction` under 0.5 on both channels, `system_captured_only_silence = false`, and both `first_sample_offset_s` values. Run 2: system 0.207, mic 0.02.
- [x] Live: a second run with the video on speakers gives `alignment.lag_start_ms` and `alignment.drift_ms`. Run 3: 76.8 ms lag, -0.2 ms drift over 20 s. Merge needs a correction if drift exceeds about 100 ms per hour. The cross-correlation was checked on synthetic audio: a 50 ms delay reads as 50.0 ms, and a 20 ms drift over 30 s reads as 13.3 ms between window centres 20 s apart, which is the expected value.
- [x] Record in decisions.md: macOS version, native rates, offset gap, the permission prompts seen.
- [x] Taps work, so no fallback is needed.

## P2. ASR spike

- [x] Files: `spikes/transcribe.py` (PEP 723 script, both backends, plain and biased). The non-ML flow was checked with a fake backend. Both backends ran on Paul's Mac after a dtype fix (PR 7).
- [x] Paul runs `uv run spikes/transcribe.py <recording folder> --times-read 2` and pastes `asr/report.json`.
- [x] Deferred to the first real meeting, because two 30-second runs settled D2. Input: a 5-minute recording from `uv run spikes/capture.py --seconds 300` with headphones on, during a real or test call. Paul reads this line into the mic at least twice: "For Kraken we need to ship the Kraken release before Friday." Copy `spikes/out/headphones/` aside, because the next run overwrites it. Paul, 2026-12-17: done on his Mac.
- [x] Live: a table per backend of wall time, word errors on the scripted line, and whether "Kraken" appears before and after replacement. Done on two 30-second runs, not 5 minutes. See D2.
- [x] Decision recorded in decisions.md D2: parakeet-mlx.

## P3. Domain types and session store

- [x] Files: `src/smolscribe/model.py`, `src/smolscribe/store/{fields,events,transcript,meta,session}.py`, `tests/store/`, `docs/session-files.md`. One module per file format keeps each under 170 lines.
- [x] Change: frozen dataclasses for `Event` (`Note`, `Bookmark`, `SpeakerMark`, `Pause`), `Utterance` and `Meta`. One parser per file format at the boundary (`events.jsonl`, `transcript.jsonl`, `meta.toml`). A wrong type, a missing key or an unknown key raises `FormatError` with the file and line. Append-and-flush event log (flush and fsync per event). `meta.toml` and `transcript.jsonl` are written atomically (temp file, then rename). Runtime dependency `tomlkit` (handoff §3) writes `meta.toml`.
- [x] Unit: round-trip each format (`tests/store/test_events.py`, `test_transcript.py`, `test_meta.py`). An `events.jsonl` cut at every byte offset loads every complete event before the cut, including a cut inside a multibyte character. A broken line before the last fails with its line number.
- [x] Unit: a session folder without `ended_at` is reported as unfinished (D6), and the folder is named `YYYY-MM-DD_HHMMSS` (D15) (`tests/store/test_session.py`).
- [x] `make check` passes: 2 import contracts kept (the new layers contract `cli > store > model` fails on a probe `import smolscribe.store.session` in `model.py`), 59 tests.

## P4. Merge, dictionary, render, write

- [x] Files: `process/merge.py`, `asr/dictionary.py`, `render/render.py`, `render/templates/default.md.j2`, `writers/{base,file}.py`, tests with a fixture session (`tests/fixtures/2026-12-13_140005/`), `docs/notes.md`. Runtime dependency `jinja2` (handoff §3). The layers contract is now `cli > render > process > (asr | store | writers) > model`.
- [x] Unit: merge rule cases from handoff §7.4, including "before the transcript starts", a note inside an utterance, a note at the exact start, overlapping channels, pause pairs (D12), and speaker marks (`tests/process/test_merge.py`).
- [x] Unit: dictionary replacement is whole-word and case-insensitive, keeps `raw`, keeps a hand edit, does not chain, prefers the longer phrase, and warns on a single-word source (`tests/asr/test_dictionary.py`).
- [x] Unit: golden test renders the fixture session from its files to an exact Markdown file, with block-ID links (D8) (`tests/render/`).
- [x] Unit: the writer never replaces an existing file (D5), and refuses a folder outside the vault (`tests/writers/`).
- [x] Live: open the golden note (`tests/render/golden/default.md`) in Obsidian. The key point links jump to the callouts. Paul approved the note in Obsidian on 2026-12-13, after PR 11 moved each block ID inside its callout. The first version showed the IDs as text.

## P5. `smolscribe record`

- [x] Files: `capture/{base,clock,track,wav,pcm,recorder,mic,system_tap}.py`, `platform.py`, `cli.py`, `tests/capture/`, `docs/recording.md`. The handoff's `capture/session.py` is `recorder.py`, because `store/session.py` already owns the folder. Runtime dependencies `sounddevice` (handoff §3) and `catap` (D1, macOS only).
- [x] Change: `smolscribe record` asks the two consent questions (§11.4), then writes a session folder until Ctrl-C. Notes are typed on stdin and appended to `events.jsonl`. `/b <label>` adds a bookmark and `/s <name>` a speaker mark on the system channel (§11.2 `b` and `s`). `/p` pauses and resumes (D12, D19). Each track writes its WAV on its own thread and syncs the header each second (D20). Without system audio, the mic records alone and `meta.toml` gets `system_missing` (§13). Ten seconds of digital silence on the system track prints the permission hint.
- [x] Unit: the `AudioSource` contract test runs against a fake source in CI (`tests/capture/test_contract.py`). With `SMOLSCRIBE_LIVE=1` it also runs against the real mic and tap.
- [x] Unit: a child process records with fake sources and gets `SIGKILL`. Both WAVs play up to the last sync, the note typed before the kill is in `events.jsonl`, the offsets are in `meta.toml`, and the session is unfinished (`tests/capture/test_crash.py`).
- [x] Live: `SMOLSCRIBE_LIVE=1 uv run pytest tests/capture/test_contract.py` passes on the Mac (4 passed, macOS 27.2.1).
- [x] `record --mic-only` records a voice note (D21).
- [x] Live: record, then `kill -9` the process. The folder has playable WAVs up to the kill, and the events typed before the kill. Paul ran it for 43 s: all 3 events (note, speaker mark, bookmark) survived, and `afinfo` reads `system.wav` as 48 kHz Int16, 43.1 s. The 24 KB after the last header sync is about 0.26 s.
- [x] Live: a Ctrl-C stop writes the folder and `ended_at` (Paul, 2026-12-13, mic only talking, so the system track was silent as expected).
- [x] Live: a `/p` pause is silence in both WAVs while a video plays. Paul closed this box on 2026-12-13 without a live run. `tests/capture/test_recorder.py::test_a_pause_writes_silence_and_logs_both_ends` covers it with the fake source.

## P6. `smolscribe process`

- [x] Files: `asr/{base,audio,parakeet}.py`, `process/pipeline.py`, `platform.py`, `cli.py`, `tests/asr/`, `tests/process/test_pipeline.py`, `tests/process/test_process_cli.py`, `docs/processing.md`. Runtime dependencies `parakeet-mlx` and `huggingface-hub` (macOS only) and `numpy` (D30).
- [x] Change: resample, transcribe each channel, add the capture offsets, apply the dictionary, write `transcript.jsonl` and `[asr]`, render `note.md` to the session folder. A missing model stops with the download command (D18).
- [x] Unit: the `Transcriber` contract test runs against a fake backend (`tests/asr/test_contract.py`). With `SMOLSCRIBE_LIVE=1` it also runs against parakeet-mlx.
- [x] Live: `SMOLSCRIBE_LIVE=1 uv run pytest tests/asr/test_contract.py` passes on the Mac (11 passed, Paul, 2026-12-14).
- [x] Live: process a session twice. The second run gives the same `transcript.jsonl`. Paul, 2026-12-14: a 1 min 50 s voice note gave 16 utterances in 1 s, `cmp` said the same, and the note was about 90% right.
- [x] Deferred to the first real meeting (Paul, 2026-12-14): a recording longer than 120 s has no lost or doubled words where the 120 s parts overlap. The CPU check in PR 15 passed at 30 s parts: clean seams, WER 5.9% chunked against 6.5% in one pass. Paul, 2026-12-17: done on his Mac.


## Before P7 starts

These items block the TUI steps. Each one names where it is settled.

- Paul chose a live transcript on the recording screen (D24). The P8a spike proves it on the Mac before P8 builds it.
- Paul chose GitHub Pages with GitHub Pro (D14). Paul turns on Pages for the `gh-pages` branch in the repo settings (the cloud session cannot read or change Pages settings). Then `make deploy-docs` works at any time.
- Paul: an example note, for the first custom template. P7 builds the template folder and the profiles. The template itself is a small PR after P7, when the example arrives.
- P6 must land first. P7 replaces any flags P6 adds for the vault or the model with config values.

## P7. Config, profiles, user templates, `api.py` layer

- [x] Files: `config/{schema,file}.py` and `config/defaults.toml` in the package (a `config.py` module and a `config/` folder cannot share a name), `api.py`, `__init__.py` re-exports, `tests/test_config.py`, `tests/test_api.py`, `docs/config.md`.
- [x] Change: load `~/.config/smolscribe/config.toml` with the D23 schema. A missing file means the shipped defaults. A wrong type, a missing key or an unknown key fails with the file, the key and the reason, like the store parsers. Save with `tomlkit`, keep comments, and keep the last 5 backups (`config.toml.bak-YYYYMMDD-HHMMSS`). `record` and `process` read the sessions folder, the user name, the model and the dictionary from config. Nothing writes to the vault yet, so the vault waits for P10.
- [x] Change: a template name in a profile is found in `~/.config/smolscribe/templates/` first, then in the package. A missing template fails at config load, not at render.
- [x] Change: `api.py` holds the handoff §18.1 surface: `Session` (create, open, list), `Transcriber`, `Utterance`, `render(session, profile)`, `config.load()`, `config.save()`. The TUI and the CLI call `api.py`. A new import-linter contract stops `smolscribe.tui` from importing `capture`, `asr`, `store` or `writers` directly.
- [x] Unit: config round trip keeps comments. A bad file gives a clear error. Backups rotate at 5. Profile lookup, template lookup order.
- [x] Unit: render the fixture session through `smolscribe.api` without Textual imported (§18.6, D45).
- [x] Change (Paul, 2026-12-14): the ASR adapter loads with `HF_HUB_OFFLINE=1` unless the shell sets it, so no session contacts the Hub. Checked in huggingface-hub 2.7.0: `constants.HF_HUB_OFFLINE` is read from the environment at import. Downloads stay a separate step (P9 runs them in a child process with offline mode off).
- [x] Follow-up PR (Paul, 2026-12-13): a profile can append each session to one note, for example one 1:1 note per person (D32).

## P8a. Live transcript spike

- [x] Files: `spikes/live.py` (PEP 723 script, parakeet-mlx only, capture and engines), `spikes/live_core.py` (chunks, session times, lines, stats), `spikes/check_live.py` (checks the core with a fake stream, runs anywhere).
- [x] Change: record mic and system audio and feed both into `transcribe_stream`, one second at a time. `--engine shared` is one worker thread with one model, switched to local attention once, that feeds both streams in turn. `--engine copies` is one worker thread and one model per channel. Print each final line with its session time, and append it to `live.jsonl`. `--replay <folder>` feeds a saved recording at real-time pace, to try other `--left`, `--right`, `--depth` and `--chunk` values without a call.
- Checked in the parakeet-mlx 0.8.1 source, not on a Mac yet:
  - Streaming token times count from the start of each `add_audio` call's buffer, not from the stream start. The spike maps them to session time itself.
  - `get_logmel` gives n / 160 + 1 frames for n samples, so each call adds one extra frame (1% at 1 s chunks, 10% at 0.1 s chunks). Audio that is not a multiple of 160 samples is dropped. Use chunks of whole hops, and not too short.
  - A token is final only after `right × depth` encoder frames (80 ms each) of later audio. The default `(256, 256)` gives about 20 s, so the spike defaults to `right = 16` (1.3 s).
  - `get_logmel` normalizes each mel band over its own input (`per_feature`). In streaming, that input is one `add_audio` chunk, so each 1 s chunk is normalized on its own. Batch normalizes over 120 s. This is a likely cause of live word errors. Longer chunks should help, at the cost of delay.
  - Replay sweep on Paul's first minute (48 words, 2026-12-14): WER against batch 0.46 to 0.81 at 1 s chunks, 0.15 at 4 s chunks with right 32. `--norm-window` keeps 1 s chunks but normalizes over the last few seconds, to get both a short delay and a low WER.
  - `--norm-window` 4, 8 and 16 s at 1 s chunks on the 3-minute run gave WER 0.52 to 0.59, against 0.40 for live 4 s chunks. Per-chunk normalization is not the main cause. The number of chunk edges is the next suspect.
  - Live and batch text from the 3-minute run, side by side: the streaming engine drops whole sentences (15 s at 56 s, 25 s at 81 s, 17 s at 132 s). The words it does give are mostly right. The batch transcript also drops two sentences, so the batch is not a true reference. `--reference <text file>` scores both against the real text.
  - `--engine window` uses no streaming attention. At each chunk it runs batch `generate` on the last `--window` seconds and keeps the tokens that two passes in a row agree on (LocalAgreement-2). The model keeps full attention, so the shared-model risk goes away. On CPU, on a 7-second clip, its mic line matched the batch text word for word.
  - At stop, the rest of each feed is padded to a whole chunk, so the last words are not lost.
  - Local attention runs only as a Metal kernel, so the streaming path cannot run on Linux. MLX streams are thread-local, so each worker loads its model on its own thread.
- [x] Live: Paul runs it on the Mac during a real or test call (2026-12-14, mic only, 1 to 3 minutes per run). `report.json` gives, per channel, the delay from speech to final text, the real-time factor, peak memory, and the word difference from the batch transcript of the same audio.
- [x] Decision recorded in decisions.md D24: the sliding-window engine on one model, `chunk_s = 2`, `window_s = 12`. Streaming is rejected.

## P8. TUI: start screen, consent, recording

- [x] Files: `tui/{app,backend,theme}.py`, `tui/screens/{start,consent,recording,dialogs,saved}.py`, `tui/widgets/{bar,meter,events}.py`, `recording.py`, `asr/{live,cache}.py`, `process/live.py`, `store/live.py`, `tests/tui/` (pilot tests, the fake backend, `shots.py` for screenshots, `demo.py`), `docs/recording.md` and `docs/config.md` updates. Runtime dependency `textual` 8.2.8 (handoff §3).
- [x] Change: bare `smolscribe` opens the TUI. The start screen offers a meeting and a voice note (D21). A meeting opens the consent screen (§11.4) when `general.require_consent` is true, and a voice note skips it. The recording screen follows D17 (header with status, level meters, footer keys) and D24 for its main panel: live text with the notes inline, and a dim draft line (D34). One live worker thread runs the window engine from P8a and appends to `live.jsonl`. Keys follow D25. Every key writes to `events.jsonl` before the screen updates. Stop runs in a thread worker. After stop, a saved screen shows the folder and the `process` command until P10.
- [x] Change: the TUI imports only `smolscribe.api` (and `smolscribe.model`). `api.Recordings` is the TUI backend. The TUI contract allows indirect imports through `api`.
- [x] Change: no mascot in the app yet (D17). The corner keeps a fixed space for it.
- [x] Mockups (Paul, 2026-12-14): every screen is shown to Paul as a screenshot of the real Textual screen (`python -m tests.tui.shots`) before it ships.
- [x] Unit: Textual `run_test()` pilot tests with a fake backend: each key writes the right event, keys go to an open input, the stop confirm works, `ctrl+q` and `ctrl+c` ask the stop question, a voice note has no consent and no system meter, a "no" records nothing. `tests/test_recording.py` runs `api.Recordings` with fake sources and a fake live backend.
- [x] Unit: the live engine with a fake backend: agreement, lines, session times, the silent skip, `live.jsonl`, and no model means notes only with a hint.
- [x] Live: a 2-minute meeting and a 1-minute voice note on Paul's Mac, with live text on both. Then `kill -9` the TUI during a recording, and `smolscribe process` still works on the folder. Paul, 2026-12-17: done on his Mac.

## P9. TUI: doctor and model setup

- [x] Files: `doctor.py` (checks, no UI), `modelsetup.py`, `asr/{catalog,download}.py`, `tui/screens/{doctor,models}.py`, `cli.py` (`smolscribe doctor`), each capture adapter's `checks()` (§19.2), `docs/doctor.md`. Runtime dependency `huggingface-hub` (already approved for P6), floor raised to 2.7.0 (D35).
- [x] Change: checks for platform, macOS 14.2 or later, mic and system audio (D29), disk space, the ASR model in the cache, and Ollama when the summary is on. Each failed check shows its fix. `smolscribe doctor` prints the same list and exits non-zero on a blocking failure.
- [x] Change: the model setup screen (D18, D35) lists the models with sizes and shows a progress bar. The download runs in a child process with offline mode off (D31). Checked in huggingface-hub 2.7.0 and with real downloads in the container: `snapshot_download` takes `tqdm_class` and `dry_run`, and a dry run returns `file_size` and `will_download` per file. Cancel stops the child and deletes its `.incomplete` files (D35), checked on a real download of `parakeet-tdt_ctc-110m`.
- [x] Unit: each check with a fake adapter (`tests/test_doctor.py`, `tests/capture/test_checks.py`). The download with a fake child, including cancel (`tests/asr/test_download.py`). The screens with a fake downloader, including cancel and a failure (`tests/tui/test_setup.py`).
- [x] Live: `smolscribe doctor` on the Mac. Then download `parakeet-tdt_ctc-110m` (0.5 GB) from the screen, cancel once halfway, download it again, and switch back to v3. Paul, 2026-12-17: done on his Mac.

## P10. TUI: wizard, processing, write

- [x] Files: `wrapup.py`, `tui/fuzzy.py`, `tui/screens/{wizard,picker,processing,saved}.py`, `tests/test_wrapup.py`, `tests/tui/`, `docs/notes.md` update.
- [x] Change: stop opens the wizard: profile (a voice note defaults to the `voice_note` profile), title, the note for an `append` profile (D32: a list of the notes in its folder, or a new name), vault folder (fuzzy list of vault folders), keep audio (default from config), summary on or off. The wizard writes `meta.toml` first, so a quit here loses nothing. Processing runs P6's pipeline in a worker with progress per channel and can be cancelled. A missing model opens the model setup screen (D18). Write goes through the P4 writer (D5) and shows the path. A writer error keeps the note in the session folder and shows that path (§13). See D36.
- [x] Mockups: screens 18 to 26 of `python -m tests.tui.shots`. Paul approved them on 2026-12-14.
- [x] Unit: pilot tests for each wizard field, cancel, and the missing-model jump.
- [x] Live: a real meeting, start to note in Obsidian, with a note and a bookmark at the right place. Paul, 2026-12-17: done on his Mac.

## P11. Summary through Ollama

- [x] Files: `summary/base.py` (`Summariser` protocol), `summary/ollama.py`, `summary/prompt.py`, `summary/prompts/summary.md` default, `cli.py` (`process --summary`, `summarise`), `docs/summary.md`. No new dependency (D26).
- [x] Change: send the merged transcript, the notes, the profile name and the dictionary terms to `/api/chat` with `stream: true`, an explicit `options.num_ctx`, and `truncate` and `shift` off (D33). Write `summary.md` to the session folder. A transcript that does not fit stops with a clear message and no summary (D26). Ollama down means no summary and a message, never a failed note (§13). The wizard toggle arrives with P10 or P14, whichever lands later.
- [x] Unit: a fake Ollama HTTP server: streamed reply, server down, model missing, transcript too long, an error in the stream, a stream with no end, a full context.
- [x] Live: summarise the test session and a fake 30-minute transcript on Paul's Mac. Record the model, `num_ctx`, wall time and memory use in decisions.md. A real meeting comes with the P10 live check.
- [x] Live: send one over-long request with `truncate: false` and record the error Ollama gives (D33).

## P12. TUI: review

- [x] Files: `review.py`, `tui/screens/review.py`, `store/annotations.py`, `tests/tui/`, `docs/review.md`.
- [x] Change: keys from §11.3. Speaker labels and text edits go to `transcript.jsonl` (`speaker`, `edited`, `raw` kept). Moved and added notes go to `annotations.jsonl` (D27). `r` re-runs ASR after a warning and keeps the old transcript as a backup (D27). `w` writes the note. Recent names come from past sessions' speaker marks and review labels in `transcript.jsonl` (`meta.toml` has no names). See D37.
- [x] Mockups: screens 29 to 35 of `python -m tests.tui.shots`. Paul approved them on 2026-12-14.
- [x] Unit: each edit round-trips through the files. Re-render after a label shows the name. Merge reads `annotations.jsonl` when it exists.
- [x] Live: label a real meeting and re-render it. Paul, 2026-12-17: done on his Mac.

## P13. Retention, unfinished sessions, sessions screen

- [x] Files: `store/retention.py`, `sessions.py`, `tui/screens/sessions.py`, `docs/sessions.md`.
- [x] Change: on TUI start, delete WAV files past `delete_after` under the D28 rules, and log each delete. Offer to process unfinished sessions (§13). The sessions screen lists sessions with audio size and the total (P11 note, PR 6), and can reopen review, re-render, or delete audio after a confirm. See D38.
- [x] Mockups: screens 36 to 41 of `python -m tests.tui.shots`. Paul approved them on 2026-12-14.
- [x] Unit: retention never deletes a session without `transcript.jsonl`, never deletes a text file, and does nothing to a session with `keep_audio = true` and no date.
- [x] Live: open the list on the Mac, process a session from it, and delete the audio of a test session. Paul, 2026-12-17: done on his Mac.

## P14. TUI: settings, dictionary, prompts

- [x] Files: `tui/screens/{settings,settings_fields,dictionary,prompts}.py`, `tui/widgets/field.py`, `settings.py`, `docs/settings.md`.
- [x] Change: edit the D23 config sections and profiles, check them with the P7 parser before save, save with a backup. The dictionary screen tests a sentence live with `asr/dictionary.py` and warns on a single-word source. The prompts screen edits `prompts/summary.md` with a preview of the filled prompt. The LLM model is picked from Ollama's `/api/tags`.
- [x] Unit: §15 step 6, a config change takes effect on the next session without a restart (`tests/test_settings.py`). D39 records the details.
- [x] Live: change `[live] chunk_s` in the app on Paul's Mac, record a voice note, and see the new delay with no restart. Paul, 2026-12-17: done on his Mac.

## P15. Installer, release, docs site, domain, mascot

This can land as two PRs: release and installer first, then the site and mascot.

- [x] Files: `install.sh`, `.github/workflows/release.yml` (not built, see below), `docs/{index,install,quickstart,faq}.md`, `docs/assets/` mascot SVG and PNG, `docs/CNAME`.
- [x] Change (D43): `install.sh` follows §18.2, and also refuses macOS before 14.2 (D1 floor). The installer test runs on a fresh `macos-15` runner (CI `installer` job).
- [ ] Change: the release workflow builds on a `v*` tag and publishes with PyPI trusted publishing. Paul must add the pending publisher on pypi.org first. The installer test runs on a fresh `macos-15` runner.
- [x] Change: the mascot SVG and favicon come from the Smol sprite grid with a small script that writes SVG rects. This needs no new dependency. The docs are already on GitHub Pages (D14). P15 adds `docs/CNAME` and the Cloudflare DNS record for `smolscribe.dev`. Done in PR 34 with `spikes/mascot_sprites.py`. `docs.smolscribe.dev` serves the docs with Smol as the favicon.
- [ ] Live: §18.6 on a clean Mac user account, without the library criterion (D45).

## L. Linux support (D52)

Each PR passes `make check` on its own and changes nothing for Mac users until L8. L2 and L3 can run in parallel with L1. "Live" in this section means a run on Paul's Ubuntu machine.

| PR | Change | Depends on |
|---|---|---|
| L0 | D52 and this section. No code | none |
| L1 | Platform profiles, per-platform registries and doctor checks | L0 |
| L2 | `capture/pulse.py` and Linux capture checks | L0 |
| L3 | `asr/onnx.py`, `asr/merge.py`, per-backend model catalog | L0 |
| L4 | Live text on CPU: measure and tune | L1, L2, L3 |
| L5 | Installer Linux branch | L1 |
| L6 | Linux real-audio test in `make check-slow` (not CI) | L2, L3, L4 |
| L7 | Docs pages, Linux Doctor shot, zoetty clip | L1 to L5 |
| L8 | Turn on Linux in doctor, release | L4, L6, L7 |
| L9 | smolscribe.dev copy | L8 released |

### L1. Platform profiles (PR 53)

- [x] Files: `platform.py`, `doctor.py`, `config/schema.py`, `capture/base.py`, `asr/base.py`, `pyproject.toml`, tests, `docs/doctor.md`.
- [x] Change: one profile per machine (sources, ASR backend, default model, platform checks). `darwin-arm64` keeps today's values. `linux-x86_64` names `pulse` and `onnx-parakeet`, and doctor shows it as not supported yet. Config validation reads the current platform's registries. `check_macos` runs only on darwin. `huggingface-hub` loses its darwin marker.
- [x] Unit: each profile's names exist in the registries. A Mac config fails with a clear message on Linux.

### L2. Linux capture (PRs 55, 57, 59)

- [x] Files: `capture/pulse.py`, `capture/base.py`, `pyproject.toml` (import-linter), `tests/capture/`, `docs/recording.md`, `docs/settings.md`.
- [x] Change: `PulseSource` runs `parec --raw --format=s16le --channels=1 --rate=<native> --latency-msec=20 -d <target>`, reads stdout on a thread, and stops cleanly. Call target `@DEFAULT_MONITOR@`, mic target from `capture.mic_device`. `input_devices()` and `speakers_on()` from `pactl`. Checks: audio server, `parec`, mic not silent, monitor present.
- [x] Unit: the shared `AudioSource` contract tests, against PulseAudio null sinks where `pulseaudio` is installed, skipped elsewhere.
- [x] Live: replaced by the L6 simulated call. No real-Linux run (Paul, 2026-12-16: he cannot test Linux).

### L3. Linux ASR (PR 56)

- [x] Files: `asr/onnx.py`, `asr/merge.py`, `asr/catalog.py`, `asr/cache.py`, `asr/base.py`, `pyproject.toml`, `tests/asr/`, `docs/processing.md`, `docs/config-reference.md`.
- [x] Change: `OnnxParakeetTranscriber` with `transcribe()` (120 s chunks, 15 s overlap, shared merge) and `tokens()` for the live window. A short silence pad in front of each pass. Model files per catalog entry. Never downloads during processing (D18).
- [x] Unit: the merge, the pad, and the chunk loop with a fake model. Contract tests with the real model where it is cached.

### L4 to L9

- [x] L4: two live channels on Paul's CPU. Tune ONNX Runtime threads, and `chunk_s` per backend if needed. Done in the container (D52 addendum): full-precision model, threads = cores - 1, live engine stall fixed, defaults stay.
- No real-Linux run (Paul, 2026-12-16: he cannot test Linux). The container numbers in the D52 addendum are the basis. Anyone with a Linux box can check with `uv run spikes/live_cpu.py --bench` and `uv run spikes/live_cpu.py --mode both`.
- [x] L5 (PR 58): `install.sh` Linux branch, package hints, `~/.bashrc` PATH hint, Linux next steps.
- [x] L6: a simulated call with PulseAudio null sinks and the real model, in `make test-linux` and `make check-slow`, not in CI (D51). It is the Linux gate (D52 addendum). The Ubuntu installer job is in L5.
- [x] L7 (PR 61): docs pages (install, recording, doctor, processing, settings, config-reference, index, privacy, quickstart, README), changelog, Linux Doctor shot, zoetty clip.
- [x] L8: doctor passes on Linux and `make test-linux` passes with Linux on. `Profile.supported` is gone, because each profile is on. The tests run with the Mac profile on every machine (`tests/conftest.py`), and the real-app tests run as on the machine. No real-Linux run (Paul, 2026-12-16).
- [x] L8 release: v0.1.0 is on PyPI and tagged `v0.1.0` (6358e36), with Linux on.
- [x] L9 (phalt/smolscribe.dev PR 5): smolscribe.dev badge and "Made on your Mac" heading, and a platform line under the install box.
