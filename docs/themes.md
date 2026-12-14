# Themes

A theme sets the colours of the app. smolscribe has 7 themes. The default theme is Catppuccin Mocha.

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

## The themes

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

smolscribe has no theme files. You cannot add a theme of your own.
