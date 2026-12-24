# Summarise a session

smolscribe can add a summary to your notes with [Ollama](https://ollama.com). Ollama runs language models on your own computer. The summary has the decisions, action items, open questions and key quotes. To get different content, [change the prompt](#change-the-prompt).

## Before you summarise

1. Install Ollama and start it.
2. Download a model that fits in the memory of your computer. For example:

    ```sh
    ollama pull qwen2.5:14b
    ```

3. In the app, go to Settings > Summary > **Model** and select the model. This also turns on summaries. Press `ctrl+s` to save.

You can also do step 3 in `~/.config/smolscribe/config.toml`:

```toml
[llm]
enabled = true
model = "qwen2.5:14b"
```

A session then gets a summary if its [profile](config.md#profiles) has `summary = true`. The `meeting` profile has this setting, and the `voice_note` profile does not. To change it for one session, use the wrap-up screen.

## Title and tags

Ollama also suggests a title and up to 5 tags for each note. When one of your earlier tags fits, Ollama uses it again.

If you typed a title on the wrap-up screen, smolscribe uses your title. If you did not, the app shows the suggested title. Edit it if necessary, then press `Enter` to write the note.

![The suggested title before the write](screens/109-title-suggested.svg)

The tags go in the frontmatter of the note, and Obsidian finds them there. In a [running note](config.md#one-note-for-many-sessions), the tags go on a line below the heading of the session.

![The tags after the note is written](screens/107-written-tags.svg)

To turn this off, set **Title and tags** to Off in Settings > Summary.

## Action items

Each action item is an Obsidian task that you can tick, for example `- [ ] Sam: send the pricing draft by Friday.`

If you have your own prompt, add an instruction to write tasks.

## Change the prompt

Go to Settings > **Prompt**. The [Prompt screen](settings.md#prompt) shows your prompt and the text of a session. With the prompt, smolscribe sends the title, the transcript, your notes and the names in your dictionary.

## Summarise with a command

```sh
smolscribe summarise 2026-12-13_140005
```

This command writes a new `summary.md` and `note.md` in the session folder. The session must have a transcript. To use a different model or context size for one run, use `--model` and `--num-ctx`.

`smolscribe process` also makes a summary, with the same rules as the app.

## Long meetings

A model can read a limited quantity of text at one time. This limit is the context size, in tokens. A token is about four characters. One hour of a meeting is often 10,000 to 20,000 tokens.

The default context size of Ollama can be only 4,096 tokens. If the text is too long, Ollama removes some of it and does not tell you. To prevent this, smolscribe asks for 32,768 tokens and tells Ollama not to remove text. If your session is still too long, smolscribe makes no summary and shows the necessary size. Set this size in Settings > Summary > **Context**. A larger context uses more memory.

## If the summary fails

smolscribe still writes the note, without a new summary, and shows the reason. These are the usual reasons:

- Ollama does not run, or **Ollama URL** is wrong.
- The model is not on your computer. The message shows the `ollama pull` command.
- The session is too long for the context size.
