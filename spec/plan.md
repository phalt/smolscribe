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
| P7 | TUI: doctor, model setup (D18), consent, recording | P5 | P6 |
| P8 | TUI: wizard and write | P6, P7 | none |
| P9 | TUI: review | P8 | P10 |
| P10 | Summary through Ollama | P6 | P9 |
| P11 | Retention and sessions screen | P8 | P10 |
| P12 | TUI: settings, dictionary and prompts screens | P8, P10 | P11 |
| P13 | Library API (`api.py`) | P6 | P7 to P12 |
| P14 | `install.sh` and tag-based release workflow | P6 | P7 to P13 |
| P15 | Docs pages, custom domain and mascot | P14 | none |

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
- [ ] Deferred to the first real meeting, because two 30-second runs settled D2. Input: a 5-minute recording from `uv run spikes/capture.py --seconds 300` with headphones on, during a real or test call. Paul reads this line into the mic at least twice: "For Kraken we need to ship the Kraken release before Friday." Copy `spikes/out/headphones/` aside, because the next run overwrites it.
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

- [ ] Files: `asr/base.py`, `asr/<backend>.py`, `process/pipeline.py`, `cli.py`.
- [ ] Change: resample, transcribe each channel, apply the dictionary, write `transcript.jsonl`, render to the session folder.
- [ ] Unit: the `Transcriber` contract test runs against a fake backend.
- [ ] Live: process the P5 session twice. The second run gives the same `transcript.jsonl`.

## Next step without Paul's Mac

P3 and P4 need no audio hardware, so they can start while P1 waits. Begin with P3.

## P7 to P15

Sections get written when P6 lands. The TUI design depends on what the CLI shows works in practice. The look, layout and mascot follow D17 and `spikes/mascot.py`.

P7 note (Paul, 2026-12-13, D21): the TUI start screen offers a voice note mode next to the meeting mode. A voice note records the mic only, skips the consent screen, and shows only the mic level meter.

P11 note (Paul, PR 6 review): the sessions screen shows the audio size of each session and the total, and offers to delete the audio. One hour of 48 kHz mono 16-bit WAV is about 330 MiB, so a one-hour session with two such channels is about 660 MiB.
