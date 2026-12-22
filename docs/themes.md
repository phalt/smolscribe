# Themes

A theme sets the colours of the app. smolscribe has 7 built-in themes. The default theme is Catppuccin Mocha. You can also [add your own theme](#add-your-own-theme).

## Change the theme

1. Press `c` on the start screen to open the settings.
2. In the General section, select **Theme** and press `Enter`.
3. Select a theme with `↑` and `↓`, then press `Enter`. The colours change at once.
4. Press `^s` to save.

![The theme list](screens/57-settings-theme.svg)

If you press `Esc` and discard your changes, the old theme comes back.

You can also set `ui.theme` in `~/.config/smolscribe/config.toml`:

```toml
[ui]
theme = "tokyo-night"
```

If the config has no `[ui]` table, smolscribe uses `catppuccin-mocha`. For the rules of the config file, see the [Config reference](config-reference.md#ui).

## The built-in themes

Each theme uses a soft purple from its own palette for the selected item and the key hints. The screens below show the recording screen in each theme.

| Theme | `ui.theme` | Look |
| --- | --- | --- |
| Catppuccin Mocha | `catppuccin-mocha` | Dark. This is the default. |
| Catppuccin Macchiato | `catppuccin-macchiato` | Dark, a little lighter than Mocha. |
| Catppuccin Frappé | `catppuccin-frappe` | Dark, lighter than Macchiato. |
| Catppuccin Latte | `catppuccin-latte` | Light. |
| Rosé Pine | `rose-pine` | Dark. |
| Tokyo Night | `tokyo-night` | Dark. |
| smolscribe classic | `classic` | Dark, on near-black. This was the first smolscribe look. |

<div class="ss-gallery" markdown>

<figure markdown>
![Catppuccin Mocha](screens/60-meeting-catppuccin-mocha.svg)
<figcaption>Catppuccin Mocha</figcaption>
</figure>

<figure markdown>
![Catppuccin Macchiato](screens/60-meeting-catppuccin-macchiato.svg)
<figcaption>Catppuccin Macchiato</figcaption>
</figure>

<figure markdown>
![Catppuccin Frappé](screens/60-meeting-catppuccin-frappe.svg)
<figcaption>Catppuccin Frappé</figcaption>
</figure>

<figure markdown>
![Catppuccin Latte](screens/60-meeting-catppuccin-latte.svg)
<figcaption>Catppuccin Latte</figcaption>
</figure>

<figure markdown>
![Rosé Pine](screens/60-meeting-rose-pine.svg)
<figcaption>Rosé Pine</figcaption>
</figure>

<figure markdown>
![Tokyo Night](screens/60-meeting-tokyo-night.svg)
<figcaption>Tokyo Night</figcaption>
</figure>

<figure markdown>
![smolscribe classic](screens/60-meeting-classic.svg)
<figcaption>smolscribe classic</figcaption>
</figure>

</div>

## Add your own theme

A theme of your own is a TOML file in `~/.config/smolscribe/themes/`. Each file is one theme.

1. Make the folder:

    ```sh
    mkdir -p ~/.config/smolscribe/themes
    ```

2. Make a file in the folder, for example `gruvbox.toml`. The file name can have letters, digits, `-` and `_`. It cannot be the name of a built-in theme.
3. Set the colours that you want to change. This file is a full example:

    ```toml
    --8<-- "docs/examples/gruvbox.toml"
    ```

4. Press `c` on the start screen, select **Theme** and press `Enter`. Your theme is at the end of the list.
5. Select your theme and press `Enter`. Then press `^s` to save.

![A custom theme in the theme list](screens/110-settings-custom-theme.svg)

The recording screen in this theme:

![The recording screen in the Gruvbox theme](screens/111-meeting-custom-theme.svg)

In `config.toml`, the name of the theme is the file name without `.toml`:

```toml
[ui]
theme = "gruvbox"
```

### Start from a built-in theme

Each key is optional. smolscribe takes a missing colour from the theme in `base`. This theme is Catppuccin Latte with a blue accent:

```toml
label = "Latte blue"
base = "catppuccin-latte"
accent = "#1e66f5"
```

### Theme keys

| Key | Type | What it does |
| --- | --- | --- |
| `label` | text | The name in the theme list. If it is missing, smolscribe shows the file name. |
| `base` | the name of a built-in theme | The theme that gives the missing values. The default is `catppuccin-mocha`. |
| `dark` | `true` or `false` | Set it to `false` for a light theme. If it is missing, smolscribe uses the value of `base`. |
| `background` | colour | The background of each screen. |
| `surface` | colour | The bottom bar of the recording screen, and the selected item in a list window. |
| `panel` | colour | The top bar, the key hints bar, windows and the selected row. |
| `foreground` | colour | Text. |
| `muted` | colour | Labels, and the other people in a call before they have a name. |
| `dim` | colour | Times, hints and live text that can still change. |
| `accent` | colour | Your name, your notes, borders and keys. |
| `rec` | colour | The recording dot and errors. |
| `bookmark` | colour | Bookmarks. |
| `speaker` | colour | A speaker who has no colour from `people`. |
| `warning` | colour | Warnings, and the **Unsaved** mark. |
| `success` | colour | A good result, for example more recorded time than last week. |
| `people` | list of colours | One colour for each speaker, in the order that they first speak. After the last colour, smolscribe starts again at the first. |

Write each colour as `#` and 6 hex digits, for example `"#d3869b"`. smolscribe does not know colour names.

Smol does not use the theme. To change the colour of Smol, see [Mascot](settings.md#mascot).

### Change a theme file

smolscribe reads the theme files when it starts, and each time that you open the theme list. To see a change in your file, open the list and select the theme again.

### Errors

If a theme file has an error, the theme is not in the list, and smolscribe shows the file, the key and the reason. For example:

```text
~/.config/smolscribe/themes/gruvbox.toml: 'accent' must be a colour such as '#cba6f7', got 'purple'
```

If your config uses a theme that has an error or that does not exist, smolscribe starts with Catppuccin Mocha and shows the error. Your config does not change.
