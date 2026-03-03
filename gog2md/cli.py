"""Typer-based CLI for gog2md."""

from __future__ import annotations

import logging
import sys
from enum import StrEnum
from pathlib import Path

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from . import __version__
from .gog_wrapper import (
    GogError,
    check_gog_installed,
    get_message,
    get_thread,
    search_threads,
)
from .threading import deduplicate_threads, sort_messages_in_thread
from .writer import (
    export_message,
    export_thread,
    generate_filename,
    is_source_newer,
    should_skip_existing,
)

app = typer.Typer(
    name="gog2md",
    help="Convert Gmail emails to Markdown using gog CLI.",
    add_completion=False,
)
err_console = Console(stderr=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"gog2md {__version__}")
        raise typer.Exit()


def _verbose_callback(value: bool) -> None:
    if value:
        logging.getLogger().setLevel(logging.DEBUG)


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        callback=_verbose_callback,
        is_eager=True,
        help="Enable verbose DEBUG logging.",
    ),
) -> None:
    """Convert Gmail emails to Markdown using gog CLI."""


class OrganizeByOption(StrEnum):
    DATE = "date"
    THREAD = "thread"
    LABEL = "label"


def _require_gog() -> None:
    if not check_gog_installed():
        typer.echo(
            "❌ Error: gog command not found\n\n"
            "gog2md requires gog to be installed and in your PATH.\n\n"
            "Install gog: https://github.com/steipete/gogcli\n"
            "Or install with Homebrew:\n"
            "  brew install steipete/tap/gog",
            err=True,
        )
        raise typer.Exit(1)


@app.command()
def message(
    message_id: str = typer.Argument(..., help="Gmail message ID to export"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output file path"),
    download_attachments: bool = typer.Option(
        False, "--download-attachments", "-a", help="Download attachments"
    ),
) -> None:
    """Export a single message to Markdown."""
    _require_gog()
    try:
        msg = get_message(message_id)
        out_path = output or Path(f"{message_id}.md")
        export_message(msg, out_path, download_attachments=download_attachments)
        typer.echo(f"Exported to {out_path}")
    except GogError as e:
        err_console.print(f"[bold red]❌ Error:[/bold red] {e}")
        raise typer.Exit(1)


@app.command()
def thread(
    thread_id: str = typer.Argument(..., help="Gmail thread ID to export"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output file path"),
    download_attachments: bool = typer.Option(
        False, "--download-attachments", "-a", help="Download attachments"
    ),
    flatten: bool = typer.Option(
        False, "--flatten", help="Flatten thread (ignore reply structure)"
    ),
    strip_quotes: bool = typer.Option(
        False, "--strip-quotes", help="Remove quoted reply blocks instead of converting"
    ),
) -> None:
    """Export a thread (conversation) to Markdown."""
    _require_gog()
    try:
        t = get_thread(thread_id)
        if flatten:
            t.messages = sort_messages_in_thread(t.messages)
        out_path = output or Path(f"{thread_id}.md")
        export_thread(
            t,
            out_path,
            download_attachments=download_attachments,
            strip_quotes=strip_quotes,
        )
        typer.echo(f"Exported {len(t.messages)} message(s) to {out_path}")
    except GogError as e:
        err_console.print(f"[bold red]❌ Error:[/bold red] {e}")
        raise typer.Exit(1)


@app.command()
def search(
    query: str = typer.Argument(..., help="Gmail search query"),
    output_dir: Path = typer.Option(
        Path("./emails"), "--output-dir", "-d", help="Output directory"
    ),
    organize_by: OrganizeByOption = typer.Option(
        OrganizeByOption.DATE, "--organize-by", help="File organization strategy"
    ),
    max_results: int = typer.Option(
        100, "--max-results", "-n", help="Maximum number of threads to fetch"
    ),
    labels: list[str] = typer.Option(
        [],
        "--label",
        "-l",
        help="Filter by label (can be specified multiple times)",
    ),
    download_attachments: bool = typer.Option(
        False, "--download-attachments", "-a", help="Download attachments"
    ),
    skip_existing: bool = typer.Option(
        True,
        "--skip-existing/--no-skip-existing",
        help="Skip already exported threads",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Re-export even if output file already exists",
    ),
    update: bool = typer.Option(
        False,
        "--update",
        "-u",
        help="Re-export only if source message is newer than existing file",
    ),
    strip_quotes: bool = typer.Option(
        False,
        "--strip-quotes",
        help="Remove quoted reply blocks instead of converting",
    ),
) -> None:
    """Search and export multiple messages/threads."""
    _require_gog()
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("{task.description}"),
            console=err_console,
            transient=True,
        ) as progress:
            task = progress.add_task(f"Searching: {query}", total=None)
            summaries = search_threads(query, max_results=max_results)
            progress.update(task, description=f"Found {len(summaries)} thread(s)")

        err_console.print(f"Found [bold]{len(summaries)}[/bold] thread(s)")

        label_set = set(labels)
        exported = 0
        skipped = 0
        with Progress(
            SpinnerColumn(),
            TextColumn("{task.description}"),
            console=err_console,
            transient=True,
        ) as progress:
            task = progress.add_task("Exporting...", total=len(summaries))
            for summary in summaries:
                # Filter by label if specified
                if label_set and not label_set.intersection(summary.labels):
                    progress.advance(task)
                    continue
                try:
                    t = get_thread(summary.id)
                    out_path = generate_filename(t, organize_by.value, output_dir)
                    if force:
                        pass  # always export
                    elif update:
                        _, latest_date = t.date_range
                        if not is_source_newer(out_path, latest_date):
                            skipped += 1
                            progress.advance(task)
                            continue
                    elif skip_existing and should_skip_existing(out_path):
                        skipped += 1
                        progress.advance(task)
                        continue
                    export_thread(
                        t,
                        out_path,
                        download_attachments=download_attachments,
                        strip_quotes=strip_quotes,
                    )
                    exported += 1
                    logger.info("Exported: %s → %s", t.subject, out_path)
                except GogError as e:
                    logger.warning("Skipping thread %s: %s", summary.id, e)
                progress.advance(task)

        typer.echo(
            f"Exported {exported} thread(s) to {output_dir}/ (skipped {skipped})"
        )

        # deduplicate_threads is available for programmatic callers
        _ = deduplicate_threads

    except GogError as e:
        err_console.print(f"[bold red]❌ Error:[/bold red] {e}")
        raise typer.Exit(1)


@app.command()
def tui(
    query: str = typer.Option(
        "newer_than:7d",
        "--query",
        "-q",
        help="Initial Gmail search query to pre-populate the TUI search box.",
    ),
    output_dir: Path = typer.Option(
        Path("./emails"), "--output-dir", "-d", help="Output directory for exports"
    ),
    organize_by: OrganizeByOption = typer.Option(
        OrganizeByOption.DATE, "--organize-by", help="File organization strategy"
    ),
) -> None:
    """Launch interactive TUI for browsing and exporting."""
    try:
        from .tui import run_tui  # noqa: PLC0415

        run_tui(query=query, output_dir=output_dir, organize_by=organize_by.value)
    except ImportError as e:
        typer.echo(f"❌ TUI dependencies not available: {e}", err=True)
        raise typer.Exit(1)
