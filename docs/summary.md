# Summarise a session

smolscribe can write a summary of a session with [Ollama](https://ollama.com). Ollama runs the language model on your computer. smolscribe sends the transcript only to the Ollama address in the config, and never through a proxy.

The summary goes into `summary.md` in the session folder. The note shows it in the Summary section.

## Before you summarise

1. Install Ollama and start it.
2. Download a model. Pick a model that fits in the memory of your computer. For example:

    ```sh
    ollama pull qwen2.5:14b
    ```

3. Set the model in the `[llm]` table of the [config](config.md):

    ```toml
    [llm]
    enabled = true
    model = "qwen2.5:14b"
    num_ctx = 32768
    ```

## Summarise a processed session

A session must have `transcript.jsonl` first. See [Process a session](processing.md). Then give the session folder, or the session id:

```sh
smolscribe summarise 2026-12-13_140005
```

smolscribe shows the summary while the model writes it. Then it writes `summary.md` and `note.md` in the session folder, and tells you how many tokens the prompt used.

These options change the config for one run:

- `--model` sets the Ollama model. The default is `llm.model`.
- `--num-ctx` sets the context size in tokens. The default is `llm.num_ctx`.
- `--sessions` sets the folder that holds the session folders, if you use a session id.

You can summarise a session again at any time. Each run replaces `summary.md`.

## Summarise during process

`smolscribe process` makes a summary after the transcript when two settings are `true`: `llm.enabled`, and `summary` in the profile of the session. Use `--summary` or `--no-summary` to change this for one run.

If the summary fails during `process`, smolscribe shows a warning and still writes the note. The note then has the old summary, or no summary.

## Context size

The context size is the number of tokens that the model can read and write in one request. A token is about four characters of English text. A one-hour meeting is often 10,000 to 20,000 tokens.

Ollama sets its own context size from the GPU memory of your computer. With less than 24 GiB of GPU memory, it is 4096 tokens. That is too small for most meetings. If the prompt is too long, Ollama removes text from it and does not tell you. So smolscribe sends `llm.num_ctx` with each request, and tells Ollama to fail and not to remove text.

Before it calls Ollama, smolscribe estimates the size of the prompt. If the prompt needs more than 80% of `llm.num_ctx`, smolscribe stops. It shows the size to set, and it writes no summary. The other 20% is for the summary. A larger context uses more memory.

## The prompt

smolscribe sends two messages:

1. The prompt file. smolscribe uses `~/.config/smolscribe/prompts/summary.md` if it exists. If not, it uses its own prompt. The prompt asks for decisions, action items with owners, open questions and key quotes. To change the prompt, copy it to `~/.config/smolscribe/prompts/summary.md` and edit it. `llm.prompt_file` sets a different file.
2. The session. This has the profile label, the title, the transcript with a time and a speaker on each line, and your notes, bookmarks and pauses at their times. If `llm.send_dictionary` is `true`, it also has the dictionary terms and the replacement targets, so the summary spells the names correctly.

## Title and tags

After the summary, smolscribe asks Ollama for a title and tags for the note. Ollama reads only the summary, so this request is short. The tags go into the frontmatter of a new note as `tags`. In a running note, each entry gets its tags on a line below its heading, for example `#kraken #pricing`. Obsidian finds the tags in both places.

![The tags after the note is written](screens/102-written-tags.svg)

The prompt also has the tags of your earlier sessions, the most used first. Ollama uses a known tag when one fits, so one subject keeps one tag. A tag is lowercase, with `-` between words. smolscribe removes `#`, changes spaces to `-` and keeps up to 5 tags.

The title from the wrap-up screen always wins. If you typed no title, the Title row shows `Auto`. After the summary, the app shows the title from Ollama in a Title field. Press `Enter` to write the note with it, or change it first. Press `Esc` to go back to the review screen. Without a summary, there is no suggested title, and smolscribe uses the session id.

![The suggested title before the write](screens/104-title-suggested.svg)

`smolscribe summarise` and `smolscribe process` ask nothing. They use the title from Ollama when the session has no title.

![The Title and tags row in the settings](screens/103-settings-summary.svg)

smolscribe writes the title and the tags to `labels.toml` in the session folder. `smolscribe summarise` makes them again. To turn this step off, set `llm.title_and_tags` to `false`, or turn off **Title and tags** in the Summary section of the settings.

If this step fails, smolscribe still writes the note with the summary, and the app shows the reason.

## Action items

The included prompt writes each action item as an Obsidian task, for example `- [ ] Sam: send the pricing draft by Friday.` You can tick it in Obsidian. If you have your own prompt file, smolscribe does not change it. To get the tasks, change the Action items part of your prompt file. See [Prompt](settings.md#prompt).

## When the summary fails

smolscribe writes no summary and keeps the old `summary.md` when:

- Ollama does not run, or `llm.base_url` is wrong.
- Ollama does not have the model. The message shows the `ollama pull` command.
- The prompt is too long for `llm.num_ctx`.
- The summary fills the context before it is complete.
- Ollama stops with an error.
