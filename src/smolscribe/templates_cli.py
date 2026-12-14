"""`smolscribe templates`: seed the shipped templates into a folder, and preview a template with sample data."""

from pathlib import Path
from typing import Annotated

import typer

from smolscribe import config, templates

app = typer.Typer(help="Copy the note templates to a folder, and preview a template with sample data.")


@app.command()
def seed(
    folder: Annotated[Path, typer.Argument(help="The folder for the templates, for example in your vault.")],
) -> None:
    """Copy the shipped templates into FOLDER and use FOLDER as the templates folder.

    A template that is in FOLDER already stays as it is. Profiles that use a shipped template change to the copy.
    """
    try:
        result = templates.seed(folder)
    except (config.FormatError, OSError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error
    for name in result.copied:
        typer.echo(f"Copied   {name}")
    for name in result.skipped:
        typer.echo(f"Kept     {name}")
    for name in result.profiles:
        typer.echo(f"Profile  {name} uses the copy")
    typer.echo(f"Templates folder: {templates.home_relative(result.folder)}")


@app.command()
def preview(
    template: Annotated[
        str | None, typer.Argument(help="The template name. The default is the template of the first profile.")
    ] = None,
    out: Annotated[Path, typer.Option(help="The folder for the preview note.")] = Path(),
    append: Annotated[
        bool, typer.Option("--append", help="Write two sample sessions into one note, as an append profile does.")
    ] = False,
) -> None:
    """Write a note from TEMPLATE with a sample session, so you can see the result.

    The preview never replaces a file: it goes to `<name> preview.md`, then `<name> preview 2.md`.
    """
    try:
        settings = config.load()
        name = template or next(iter(settings.profiles.values())).template
        path = templates.preview(name, out, append=append, settings=settings)
    except (config.FormatError, ValueError, OSError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error
    typer.echo(f"Wrote {templates.home_relative(path)}")
