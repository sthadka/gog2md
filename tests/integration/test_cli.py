"""Integration tests for CLI commands using mocked gog subprocess."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from gog2md.cli import app

FIXTURES = Path(__file__).parent.parent / "fixtures"
runner = CliRunner()


@pytest.fixture
def thread_data() -> dict:
    return json.loads((FIXTURES / "gog_thread_response.json").read_text())


@pytest.fixture
def search_data() -> list:
    return json.loads((FIXTURES / "gog_search_response.json").read_text())


def _mock_run(returncode: int = 0, stdout: str = "", stderr: str = "") -> MagicMock:
    return MagicMock(returncode=returncode, stdout=stdout, stderr=stderr)


class TestVersionCommand:
    def test_version_flag(self):
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert "gog2md" in result.output
        assert "0.1.0" in result.output


class TestThreadCommand:
    def test_exports_thread_to_file(self, thread_data, tmp_path):
        out = tmp_path / "thread.md"
        mock_gog = _mock_run(stdout=json.dumps(thread_data))
        with patch("subprocess.run", return_value=mock_gog):
            result = runner.invoke(
                app, ["thread", "18d4f2a3b8c9e1f0", "--output", str(out)]
            )
        assert result.exit_code == 0, result.output
        assert out.exists()
        content = out.read_text()
        assert "---" in content
        assert "Re: API design discussion" in content

    def test_gog_not_found_exits_with_1(self, tmp_path):
        out = tmp_path / "thread.md"
        with patch("subprocess.run", side_effect=FileNotFoundError):
            result = runner.invoke(app, ["thread", "someid", "--output", str(out)])
        assert result.exit_code == 1

    def test_creates_default_filename_when_no_output(self, thread_data, tmp_path):
        mock_gog = _mock_run(stdout=json.dumps(thread_data))
        with (
            patch("subprocess.run", return_value=mock_gog),
            runner.isolated_filesystem(temp_dir=tmp_path),
        ):
            result = runner.invoke(app, ["thread", "18d4f2a3b8c9e1f0"])
        assert result.exit_code == 0, result.output

    def test_message_count_in_output(self, thread_data, tmp_path):
        out = tmp_path / "thread.md"
        mock_gog = _mock_run(stdout=json.dumps(thread_data))
        with patch("subprocess.run", return_value=mock_gog):
            result = runner.invoke(
                app, ["thread", "18d4f2a3b8c9e1f0", "--output", str(out)]
            )
        assert "2 message(s)" in result.output


class TestSearchCommand:
    def test_exports_threads_to_directory(self, thread_data, search_data, tmp_path):
        out_dir = tmp_path / "emails"

        def fake_run(cmd, **kwargs):
            # First call: search, subsequent calls: get_thread
            if "search" in cmd:
                return _mock_run(stdout=json.dumps(search_data))
            return _mock_run(stdout=json.dumps(thread_data))

        with patch("subprocess.run", side_effect=fake_run):
            result = runner.invoke(
                app,
                ["search", "newer_than:7d", "--output-dir", str(out_dir)],
            )
        assert result.exit_code == 0, result.output
        assert "Exported" in result.output

    def test_gog_not_found_exits_with_1(self, tmp_path):
        with patch("subprocess.run", side_effect=FileNotFoundError):
            result = runner.invoke(
                app,
                ["search", "newer_than:7d", "--output-dir", str(tmp_path)],
            )
        assert result.exit_code == 1

    def test_auth_error_exits_with_1(self, tmp_path):
        mock_gog = _mock_run(returncode=1, stderr="unauthorized: token expired")
        with patch("subprocess.run", return_value=mock_gog):
            result = runner.invoke(
                app,
                ["search", "newer_than:7d", "--output-dir", str(tmp_path)],
            )
        assert result.exit_code == 1


class TestMessageCommand:
    def test_exports_single_message(self, thread_data, tmp_path):
        msg_data = thread_data["messages"][0]
        out = tmp_path / "msg.md"
        mock_gog = _mock_run(stdout=json.dumps(msg_data))
        with patch("subprocess.run", return_value=mock_gog):
            result = runner.invoke(app, ["message", "msg001", "--output", str(out)])
        assert result.exit_code == 0, result.output
        assert out.exists()
        content = out.read_text()
        assert "message_id:" in content
