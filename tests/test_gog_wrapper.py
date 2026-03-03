"""Tests for gog_wrapper module."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from gog2md.gog_wrapper import (
    GogAPIError,
    GogAuthError,
    GogNotFoundError,
    Message,
    Thread,
    ThreadSummary,
    check_gog_installed,
    get_message,
    get_thread,
    search_threads,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def thread_json() -> dict:
    return json.loads((FIXTURES / "gog_thread_response.json").read_text())


@pytest.fixture
def search_json() -> list:
    return json.loads((FIXTURES / "gog_search_response.json").read_text())


class TestCheckGogInstalled:
    def test_returns_true_when_gog_present(self):
        mock_result = MagicMock(returncode=0)
        with patch("subprocess.run", return_value=mock_result):
            assert check_gog_installed() is True

    def test_returns_false_when_gog_missing(self):
        with patch("subprocess.run", side_effect=FileNotFoundError):
            assert check_gog_installed() is False


class TestSearchThreads:
    def test_returns_thread_summaries(self, search_json):
        mock_result = MagicMock(returncode=0, stdout=json.dumps(search_json), stderr="")
        with patch("subprocess.run", return_value=mock_result):
            summaries = search_threads("newer_than:7d")
        assert len(summaries) == 2
        assert isinstance(summaries[0], ThreadSummary)
        assert summaries[0].id == "18d4f2a3b8c9e1f0"

    def test_raises_not_found_when_gog_missing(self):
        with patch("subprocess.run", side_effect=FileNotFoundError):
            with pytest.raises(GogNotFoundError):
                search_threads("test")

    def test_raises_auth_error_on_auth_failure(self):
        mock_result = MagicMock(
            returncode=1, stdout="", stderr="unauthorized: token expired"
        )
        with patch("subprocess.run", return_value=mock_result):
            with pytest.raises(GogAuthError):
                search_threads("test")

    def test_raises_api_error_on_gog_failure(self):
        mock_result = MagicMock(returncode=1, stdout="", stderr="some other error")
        with patch("subprocess.run", return_value=mock_result):
            with pytest.raises(GogAPIError):
                search_threads("test")

    def test_passes_max_results_argument(self, search_json):
        mock_result = MagicMock(returncode=0, stdout=json.dumps(search_json), stderr="")
        with patch("subprocess.run", return_value=mock_result) as mock_run:
            search_threads("test", max_results=50)
        call_args = mock_run.call_args[0][0]
        assert "--max" in call_args
        assert "50" in call_args


class TestGetThread:
    def test_parses_thread_json(self, thread_json):
        mock_result = MagicMock(returncode=0, stdout=json.dumps(thread_json), stderr="")
        with patch("subprocess.run", return_value=mock_result):
            thread = get_thread("18d4f2a3b8c9e1f0")
        assert isinstance(thread, Thread)
        assert thread.id == "18d4f2a3b8c9e1f0"
        assert len(thread.messages) == 2

    def test_thread_messages_have_correct_data(self, thread_json):
        mock_result = MagicMock(returncode=0, stdout=json.dumps(thread_json), stderr="")
        with patch("subprocess.run", return_value=mock_result):
            thread = get_thread("18d4f2a3b8c9e1f0")
        msg = thread.messages[0]
        assert msg.id == "msg001"
        assert msg.subject == "Re: API design discussion"
        assert "alice@example.com" in msg.from_


class TestGetMessage:
    def test_parses_message_json(self, thread_json):
        msg_data = thread_json["messages"][0]
        mock_result = MagicMock(returncode=0, stdout=json.dumps(msg_data), stderr="")
        with patch("subprocess.run", return_value=mock_result):
            msg = get_message("msg001")
        assert isinstance(msg, Message)
        assert msg.id == "msg001"

    def test_raises_api_error_on_invalid_json(self):
        mock_result = MagicMock(returncode=0, stdout="not-json", stderr="")
        with patch("subprocess.run", return_value=mock_result):
            with pytest.raises(GogAPIError):
                get_message("msg001")


class TestMessageParsing:
    def test_get_header_case_insensitive(self, thread_json):
        msg = Message.from_json(thread_json["messages"][0])
        assert msg.get_header("subject") == msg.get_header("Subject")
        assert msg.get_header("FROM") == msg.get_header("from")

    def test_get_html_body_decodes_base64(self, thread_json):
        msg = Message.from_json(thread_json["messages"][0])
        html = msg.get_html_body()
        assert html is not None
        html_lower = html.lower()
        assert "<html>" in html or "thinking" in html_lower or "hey bob" in html_lower

    def test_missing_header_returns_none(self, thread_json):
        msg = Message.from_json(thread_json["messages"][0])
        assert msg.get_header("X-Nonexistent") is None


class TestThreadParsing:
    def test_subject_from_first_message(self, thread_json):
        thread = Thread.from_json(thread_json)
        assert thread.subject == "Re: API design discussion"

    def test_participants_are_unique(self, thread_json):
        thread = Thread.from_json(thread_json)
        participants = thread.participants
        assert len(participants) == len(set(participants))

    def test_labels_across_messages(self, thread_json):
        thread = Thread.from_json(thread_json)
        labels = thread.labels
        assert "INBOX" in labels
        assert "IMPORTANT" in labels

    def test_date_range(self, thread_json):
        thread = Thread.from_json(thread_json)
        start, end = thread.date_range
        assert start <= end
