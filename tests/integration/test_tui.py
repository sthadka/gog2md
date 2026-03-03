"""Integration tests for TUI using Textual's async test framework."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from gog2md.gog_wrapper import ThreadSummary
from gog2md.tui import GogMDApp, StatusBar

FIXTURES = Path(__file__).parent.parent / "fixtures"


def _make_summaries() -> list[ThreadSummary]:
    search_json = json.loads((FIXTURES / "gog_search_response.json").read_text())
    items = (
        search_json if isinstance(search_json, list) else search_json.get("threads", [])
    )
    return [ThreadSummary.from_json(item) for item in items]


@pytest.fixture
def summaries() -> list[ThreadSummary]:
    return _make_summaries()


def _status_text(app: GogMDApp) -> str:
    """Get the current status bar text."""
    status = app.query_one("#status-bar", StatusBar)
    # Access the underlying content set via update()
    return str(status._Static__content)  # type: ignore[attr-defined]


async def test_tui_launches_and_loads_threads(summaries: list[ThreadSummary]) -> None:
    """Cover GogMDApp compose, on_mount, _load_threads, _populate_table."""
    with patch("gog2md.tui.search_threads", return_value=summaries):
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            from textual.widgets import DataTable

            table = app.query_one(DataTable)
            assert table.row_count == len(summaries)


async def test_tui_label_sidebar_populated(summaries: list[ThreadSummary]) -> None:
    """Cover _update_label_sidebar — SelectionList populated with labels."""
    with patch("gog2md.tui.search_threads", return_value=summaries):
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            from textual.widgets import SelectionList

            label_list = app.query_one("#label-list", SelectionList)
            assert label_list.option_count > 0
            assert len(app._active_labels) > 0
            assert app._labels_initialized is True


async def test_tui_select_all(summaries: list[ThreadSummary]) -> None:
    """Cover action_select_all."""
    with patch("gog2md.tui.search_threads", return_value=summaries):
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_select_all()
            assert len(app._selected_ids) == len(summaries)


async def test_tui_deselect_all(summaries: list[ThreadSummary]) -> None:
    """Cover action_deselect_all."""
    with patch("gog2md.tui.search_threads", return_value=summaries):
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_select_all()
            app.action_deselect_all()
            assert len(app._selected_ids) == 0


async def test_tui_toggle_select(summaries: list[ThreadSummary]) -> None:
    """Cover action_toggle_select — toggles the cursor row."""
    with patch("gog2md.tui.search_threads", return_value=summaries):
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_toggle_select()
            assert len(app._selected_ids) == 1
            app.action_toggle_select()  # toggle off
            assert len(app._selected_ids) == 0


async def test_tui_export_no_selection(summaries: list[ThreadSummary]) -> None:
    """Cover action_export_selected with no selection."""
    with patch("gog2md.tui.search_threads", return_value=summaries):
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_export_selected()
            assert "No threads selected" in _status_text(app)


async def test_tui_export_selected(
    summaries: list[ThreadSummary], tmp_path: Path
) -> None:
    """Cover action_export_selected — exports selected threads."""
    thread_data = json.loads((FIXTURES / "gog_thread_response.json").read_text())
    from gog2md.gog_wrapper import Thread

    thread = Thread.from_json(thread_data)

    with (
        patch("gog2md.tui.search_threads", return_value=summaries),
        patch("gog2md.tui.get_thread", return_value=thread),
        patch("gog2md.tui.export_thread"),
        patch("gog2md.tui.generate_filename", return_value=tmp_path / "out.md"),
        patch("gog2md.tui.should_skip_existing", return_value=False),
    ):
        app = GogMDApp(output_dir=tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_select_all()
            app.action_export_selected()
            assert "Exported" in _status_text(app)


async def test_tui_export_skips_existing(
    summaries: list[ThreadSummary], tmp_path: Path
) -> None:
    """Cover the skip_existing branch in action_export_selected."""
    thread_data = json.loads((FIXTURES / "gog_thread_response.json").read_text())
    from gog2md.gog_wrapper import Thread

    thread = Thread.from_json(thread_data)

    with (
        patch("gog2md.tui.search_threads", return_value=summaries),
        patch("gog2md.tui.get_thread", return_value=thread),
        patch("gog2md.tui.generate_filename", return_value=tmp_path / "out.md"),
        patch("gog2md.tui.should_skip_existing", return_value=True),
    ):
        app = GogMDApp(output_dir=tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_select_all()
            app.action_export_selected()
            assert "skipped" in _status_text(app)


async def test_tui_refresh(summaries: list[ThreadSummary]) -> None:
    """Cover action_refresh — clears selection and reloads."""
    with patch("gog2md.tui.search_threads", return_value=summaries) as mock_search:
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_select_all()
            assert len(app._selected_ids) > 0
            app.action_refresh()
            await pilot.pause()
            assert len(app._selected_ids) == 0
            assert mock_search.call_count >= 2


async def test_tui_label_filter_updates_table(summaries: list[ThreadSummary]) -> None:
    """Cover on_selection_list_selected_changed — label filter updates table."""
    with patch("gog2md.tui.search_threads", return_value=summaries):
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            initial_active = len(app._active_labels)
            assert initial_active > 0
            # Simulate deselecting all labels
            app._active_labels = set()
            app._populate_table()
            from textual.widgets import DataTable

            table = app.query_one(DataTable)
            # With no active labels, table should be empty
            assert table.row_count == 0


async def test_tui_get_filtered_threads_not_initialized(
    summaries: list[ThreadSummary],
) -> None:
    """Cover _get_filtered_threads when labels not yet initialized."""
    with patch("gog2md.tui.search_threads", return_value=summaries):
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app._labels_initialized = False
            app._threads = [
                ThreadSummary(
                    id="t1",
                    date=datetime.now(tz=UTC),
                    from_="a@b.com",
                    subject="Test",
                    labels=["INBOX"],
                    message_count=1,
                )
            ]
            result = app._get_filtered_threads()
            assert result == app._threads


async def test_tui_refresh_button(summaries: list[ThreadSummary]) -> None:
    """Cover on_button_pressed for refresh-btn."""
    with patch("gog2md.tui.search_threads", return_value=summaries) as mock_search:
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.click("#refresh-btn")
            await pilot.pause()
            assert mock_search.call_count >= 2


async def test_tui_export_button_no_selection(summaries: list[ThreadSummary]) -> None:
    """Cover on_button_pressed for export-btn."""
    with patch("gog2md.tui.search_threads", return_value=summaries):
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.click("#export-btn")
            assert "No threads selected" in _status_text(app)


async def test_tui_search_error() -> None:
    """Cover _load_threads GogError handling."""
    from gog2md.gog_wrapper import GogError

    with patch("gog2md.tui.search_threads", side_effect=GogError("auth failed")):
        app = GogMDApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            assert "Error" in _status_text(app)


async def test_run_tui_sets_up_file_logging(summaries: list[ThreadSummary]) -> None:
    """Cover run_tui() — sets up file logging and launches app."""
    from unittest.mock import MagicMock, patch

    from gog2md.tui import run_tui

    mock_app = MagicMock()

    with (
        patch("gog2md.tui.search_threads", return_value=summaries),
        patch("gog2md.tui.GogMDApp", return_value=mock_app),
    ):
        run_tui()

    # App should have been created and run
    mock_app.run.assert_called_once()


async def test_tui_export_gog_error(
    summaries: list[ThreadSummary], tmp_path: Path
) -> None:
    """Cover action_export_selected GogError during get_thread."""
    from gog2md.gog_wrapper import GogError

    with (
        patch("gog2md.tui.search_threads", return_value=summaries),
        patch("gog2md.tui.get_thread", side_effect=GogError("thread not found")),
    ):
        app = GogMDApp(output_dir=tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_select_all()
            app.action_export_selected()
            assert "Error" in _status_text(app)
