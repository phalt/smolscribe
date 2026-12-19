# Ask your notes

Press `a` on the start screen to ask a question about your past notes. Smol answers from the notes and gives numbered sources. Ask uses [Ollama](https://ollama.com) on your computer. Your notes do not go to a cloud service.

![Smol answers a question](screens/104-ask-answer.svg)

## Before you ask

1. Install Ollama and start it.
2. Set a model for the summary. Ask uses the same model, `llm.model`, for its answers. See [Summarise a session](summary.md#before-you-summarise). The summary itself can stay off.
3. Download the embedding model:

    ```sh
    ollama pull embeddinggemma
    ```

    The model is about 620 MB. To use a different embedding model, set `ask.embed_model`, or use Settings > Summary > Ask model.

If a model is missing, the Ask screen shows the command to run.

![No embedding model](screens/105-ask-no-model.svg)

## Which notes smolscribe reads

smolscribe reads the Markdown notes in the profile folders. The profile folders are the `folder` of each profile and `general.default_folder`, with their subfolders. smolscribe does not read other folders in your vault.

For a folder with a placeholder, smolscribe reads the folder before the first placeholder. For example, `Meetings/{{ date }}/{{ slug }}` gives `Meetings`.

smolscribe reads the notes in the vault, not the session files. So smolscribe still finds the note of a session after you delete its transcript files. If you edit a note in Obsidian, smolscribe reads your edit.

## The index

When the Ask screen opens, smolscribe reads the notes that are new or changed since the last time. The top bar shows the progress. The first time, smolscribe reads every note.

![smolscribe reads the notes](screens/102-ask-reading.svg)

smolscribe divides each note into parts of about 900 characters. A part does not cross a heading. The embedding model turns each part into a list of numbers. smolscribe keeps the parts and the numbers in `notes-index.jsonl` in the sessions folder. You can delete this file at any time. smolscribe makes it again the next time you open the Ask screen.

## Ask a question

Type a question and press `Enter`. smolscribe finds the six parts that are nearest to the question. Then `llm.model` answers from those parts only. The answer cites each part with a number, for example `[1]`.

![Smol thinks](screens/103-ask-thinking.svg)

If no part is near the question, Smol says that it cannot find the answer. smolscribe then does not send the question to `llm.model`.

| Key | What it does |
| --- | --- |
| `Enter` | Asks the question. With an empty question field, it opens the selected source in Obsidian. |
| `↑` `↓` | Selects a source. The line under the source is the text in the note that matches best. |
| `Esc` | Stops the answer. Press `Esc` again to go back. |

A source opens in Obsidian at its block or heading. The vault name is the name of the `general.vault` folder.

## Limits

- A small model can mix up two meetings or leave out the numbers. Check the sources before you use an answer.
- If the answer has no number, the sources are the parts that are nearest to the question.
- With a different `ask.embed_model`, smolscribe makes the index again.
