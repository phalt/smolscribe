# Use it in Obsidian

!!! warning "Experimental"
    The Obsidian plugin is new. It is not in the Obsidian plugin directory and it has no release yet, so you must build it. We have tested it on Linux. We have not tested a recording on a Mac. If you find a problem, [open an issue](https://github.com/phalt/smolscribe-obsidian/issues).

You can use smolscribe with Obsidian without the plugin. Set your [vault](quickstart.md#1-set-your-name-and-vault), and smolscribe writes your notes there.

The plugin runs smolscribe in an Obsidian tab, so you can record a meeting next to your notes.

![smolscribe in an Obsidian tab beside a meeting note](assets/obsidian-pane.png)

## Install the plugin

You need the Obsidian desktop app, `git` and [Node.js](https://nodejs.org). The plugin does not run on phones or tablets.

1. [Install smolscribe](install.md).
2. Build the plugin:

    ```sh
    git clone https://github.com/phalt/smolscribe-obsidian
    cd smolscribe-obsidian
    npm ci
    npm run build
    ```

3. Copy the plugin into your vault. Change `~/Vault` to the path of your vault:

    ```sh
    mkdir -p ~/Vault/.obsidian/plugins/smolscribe
    cp main.js manifest.json styles.css ~/Vault/.obsidian/plugins/smolscribe/
    ```

4. Start Obsidian again and go to **Settings > Community plugins**. If community plugins are off, turn them on. Then turn on **smolscribe**.

On a Mac, Obsidian needs its own permissions to record, also when your terminal app has them. Turn on Obsidian in the two places in [Mac permissions](install.md#mac-permissions).

## Use the plugin

Click Smol in the ribbon on the left, or run the command **smolscribe: Open**. The keys are the same as in a terminal.

**Stop the recording before you close the tab.** When you close the tab, smolscribe stops. If you close it during a recording, smolscribe keeps the audio, and the session stays in the [sessions list](sessions.md).

### Where notes go

smolscribe 0.1.0 writes notes to the vault in your [settings](settings.md), so set the correct vault there. Version 0.2.0 and later write to the vault that Obsidian has open.

## If the tab shows "smolscribe not installed"

Click **Install guide**, install smolscribe, then click **Check again**.

If smolscribe is on your computer and the tab still shows this message, run `which smolscribe` in a terminal. Copy the result into **smolscribe path** in the plugin settings, then click **Check again**.
