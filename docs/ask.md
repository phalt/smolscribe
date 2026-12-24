# Ask your notes

Press `a` on the start screen to ask a question about your past meetings. Smol answers from your notes and shows the source of each answer. Ask uses [Ollama](https://ollama.com) on your computer, so your notes stay there.

![Smol answers a question](screens/104-ask-answer.svg)

## Before you ask

1. Install Ollama and start it.
2. [Select a summary model](summary.md#before-you-summarise). Ask uses the same model for its answers. The summaries can stay off.
3. Download the embedding model. It finds the correct notes for each question, and its size is about 620 MB:

    ```sh
    ollama pull embeddinggemma
    ```

If a model is missing, the Ask screen shows the command to run. To use a different embedding model, change Settings > Summary > **Ask model**.

## Ask a question

Type a question and press `Enter`. smolscribe finds the six parts of your notes that match best, and Ollama answers from those parts only. A number such as `[1]` refers to a source below the answer. If no part matches the question, Smol tells you.

| Key | What it does |
| --- | --- |
| `Enter` | Ask the question. If the question field is empty, open the selected source in Obsidian. |
| `↑` `↓` | Select a source. |
| `Esc` | Stop the answer. Press `Esc` again to go back. |

Check the sources before you use an answer. A small model can mix up two meetings or leave out the numbers. If an answer has no numbers, the list shows the parts of your notes that match best.

## Which notes Ask reads

Ask reads the Markdown notes in your profile folders and in your default folder, with their subfolders. It does not read other folders in your vault. If a folder has a placeholder, for example `Meetings/{{ date }}`, Ask reads all the notes in `Meetings`.

Ask reads the notes in your vault, not the session files. If you edit a note in Obsidian, Ask reads your edit. If you delete the transcript of a session, Ask still finds the note.

The first time that you open Ask, it reads all the notes. After that, it reads only the new and changed notes.

![smolscribe reads the notes](screens/102-ask-reading.svg)

Ask keeps its index in `notes-index.jsonl` in your sessions folder. You can delete this file at any time. Ask makes it again.
