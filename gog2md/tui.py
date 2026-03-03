"""Textual TUI for browsing Gmail threads and exporting to Markdown."""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Footer, Header, Input, Label, Static

from .gog_wrapper import GogError, ThreadSummary, get_thread, search_threads
from .writer import OrganizeBy, export_thread, generate_filename, should_skip_existing


class StatusBar(Static):
    """Status bar at the bottom of the TUI."""

    def set_status(self, message: str) -> None:
        self.update(message)


class GogMDApp(App[None]):
    """Interactive TUI for browsing and exporting Gmail threads."""

    CSS = """
    Screen {
        layout: vertical;
    }

    #search-bar {
        height: 3;
        padding: 0 1;
        background: $surface;
        layout: horizontal;
    }

    #search-input {
        width: 1fr;
        margin-right: 1;
    }

    #refresh-btn {
        width: 12;
    }

    #thread-table {
        height: 1fr;
        border: solid $primary;
    }

    #action-bar {
        height: 3;
        padding: 0 1;
        background: $surface;
        layout: horizontal;
    }

    #export-btn {
        width: 20;
        margin-right: 1;
    }

    #status-bar {
        height: 1;
        background: $surface-darken-1;
        padding: 0 1;
        color: $text-muted;
    }
    """

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
        Binding("e", "export_selected", "Export"),
        Binding("space", "toggle_select", "Select"),
        Binding("a", "select_all", "Select All"),
        Binding("n", "deselect_all", "Deselect All"),
    ]

    def __init__(
        self,
        query: str = "newer_than:7d",
        output_dir: Path = Path("./emails"),
        organize_by: str = OrganizeBy.DATE,
    ) -> None:
        super().__init__()
        self._query = query
        self._output_dir = output_dir
        self._organize_by = organize_by
        self._threads: list[ThreadSummary] = []
        self._selected_ids: set[str] = set()

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical():
            with Horizontal(id="search-bar"):
                yield Input(
                    value=self._query,
                    placeholder="Gmail search query...",
                    id="search-input",
                )
                yield Button("Refresh", id="refresh-btn", variant="primary")
            yield DataTable(id="thread-table", cursor_type="row")
            with Horizontal(id="action-bar"):
                yield Button("Export Selected", id="export-btn", variant="success")
                yield Label("", id="select-count")
            yield StatusBar("Ready. Press 'r' to refresh.", id="status-bar")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns("✓", "Subject", "From", "Date", "Labels")
        self._load_threads()

    def _load_threads(self) -> None:
        query = self.query_one("#search-input", Input).value or self._query
        status = self.query_one("#status-bar", StatusBar)
        status.set_status(f"Loading threads for: {query}")
        try:
            self._threads = search_threads(query, max_results=50)
            self._populate_table()
            status.set_status(f"Loaded {len(self._threads)} thread(s)")
        except GogError as e:
            status.set_status(f"Error: {e}")

    def _populate_table(self) -> None:
        table = self.query_one(DataTable)
        table.clear()
        for t in self._threads:
            selected = "✓" if t.id in self._selected_ids else " "
            date_str = t.date.strftime("%Y-%m-%d")
            labels = ", ".join(t.labels[:3])
            table.add_row(selected, t.subject[:60], t.from_[:30], date_str, labels)
        self._update_count()

    def _update_count(self) -> None:
        count_label = self.query_one("#select-count", Label)
        count_label.update(f"{len(self._selected_ids)} selected")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "refresh-btn":
            self.action_refresh()
        elif event.button.id == "export-btn":
            self.action_export_selected()

    def action_refresh(self) -> None:
        self._selected_ids.clear()
        self._load_threads()

    def action_toggle_select(self) -> None:
        table = self.query_one(DataTable)
        row_idx = table.cursor_row
        if 0 <= row_idx < len(self._threads):
            thread_id = self._threads[row_idx].id
            if thread_id in self._selected_ids:
                self._selected_ids.discard(thread_id)
            else:
                self._selected_ids.add(thread_id)
            self._populate_table()
            table.move_cursor(row=row_idx)

    def action_select_all(self) -> None:
        self._selected_ids = {t.id for t in self._threads}
        self._populate_table()

    def action_deselect_all(self) -> None:
        self._selected_ids.clear()
        self._populate_table()

    def action_export_selected(self) -> None:
        status = self.query_one("#status-bar", StatusBar)
        if not self._selected_ids:
            status.set_status("No threads selected. Use Space to select.")
            return

        exported = 0
        skipped = 0
        for thread_id in self._selected_ids:
            try:
                thread = get_thread(thread_id)
                out_path = generate_filename(
                    thread, self._organize_by, self._output_dir
                )
                if should_skip_existing(out_path):
                    skipped += 1
                    continue
                export_thread(thread, out_path)
                exported += 1
            except GogError as e:
                status.set_status(f"Error exporting {thread_id}: {e}")
                return

        status.set_status(
            f"Exported {exported} thread(s) to {self._output_dir}/ (skipped {skipped})"
        )


def run_tui(
    query: str = "newer_than:7d",
    output_dir: Path = Path("./emails"),
    organize_by: str = OrganizeBy.DATE,
) -> None:
    """Launch the TUI application."""
    app = GogMDApp(query=query, output_dir=output_dir, organize_by=organize_by)
    app.run()
