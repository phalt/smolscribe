# Themes

smolscribe has 7 themes. You can also [add your own](#add-your-own-theme).

Press `c` on the start screen, then select **Theme** in the General section. The colours change when you select a theme. Press `ctrl+s` to save the theme. To go back to the old theme, press `Esc` and discard your changes.

![The theme list](screens/57-settings-theme.svg)

## Built-in themes

| Theme | Name in the config | Look |
| --- | --- | --- |
| Catppuccin Mocha | `catppuccin-mocha` | Dark. The default. |
| Catppuccin Macchiato | `catppuccin-macchiato` | Dark, a little lighter than Mocha. |
| Catppuccin Frappé | `catppuccin-frappe` | Dark, a little lighter than Macchiato. |
| Catppuccin Latte | `catppuccin-latte` | Light. |
| Rosé Pine | `rose-pine` | Dark. |
| Tokyo Night | `tokyo-night` | Dark. |
| smolscribe classic | `classic` | Almost black. This was the first smolscribe theme. |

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

A theme is a TOML file in `~/.config/smolscribe/themes/`.

1. Make the folder:

    ```sh
    mkdir -p ~/.config/smolscribe/themes
    ```

2. Add a file, for example `gruvbox.toml`:

    ```toml
    --8<-- "docs/examples/gruvbox.toml"
    ```

3. Select your theme at the end of the theme list, then press `ctrl+s`.

![A custom theme in the theme list](screens/110-settings-custom-theme.svg)

![The recording screen in the Gruvbox theme](screens/111-meeting-custom-theme.svg)

The file name can have letters, digits, `-` and `_`. It cannot be the name of a built-in theme. In the config, the name of the theme is the file name without `.toml`.

### Change only a few colours

Each key is optional. smolscribe takes a missing colour from the `base` theme. This example is Catppuccin Latte with a blue accent:

```toml
label = "Latte blue"
base = "catppuccin-latte"
accent = "#1e66f5"
```

### Theme keys

Write each colour as `#` and 6 hex digits, for example `"#d3869b"`. You cannot use the name of a colour.

| Key | What it sets |
| --- | --- |
| `label` | The name in the theme list. The default is the file name. |
| `base` | The built-in theme to start from. The default is `catppuccin-mocha`. |
| `dark` | `true` or `false`. Use `false` for a light theme. The default comes from `base`. |
| `background` | The background of each screen. |
| `surface` | The bottom bar of the recording screen, and the selected item in a list window. |
| `panel` | The top bar, the key hints, windows and the selected row. |
| `foreground` | Text. |
| `muted` | Labels, and the people on a call who have no name. |
| `dim` | Times, hints, and live text that can still change. |
| `accent` | Your name, your notes, borders and keys. |
| `rec` | The recording dot and errors. |
| `bookmark` | Bookmarks. |
| `people` | A list of colours for the speakers, in the order that they first speak. After the last colour, smolscribe starts again at the first. |
| `speaker` | A speaker with no colour from `people`. |
| `warning` | Warnings, and the **Unsaved** mark. |
| `success` | A good result, for example more recorded time than last week. |

Smol has the same colour in every theme. To change it, see [Mascot](settings.md#mascot).

### If a theme is not in the list

If a theme file has an error, the theme is not in the list. smolscribe shows the file and the reason:

```text
~/.config/smolscribe/themes/gruvbox.toml: 'accent' must be a colour such as '#cba6f7', got 'purple'
```

Correct the file, then open the list again. If smolscribe cannot find or read the theme in your config, it uses Catppuccin Mocha. It does not change your config.
