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
def search_json() -> dict:
    return json.loads((FIXTURES / "gog_search_response.json").read_text())  # type: ignore[return-value]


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

    def test_handles_dict_response_with_threads_key(self, search_json):
        """Cover the dict branch in search_threads (gog native format)."""
        mock_result = MagicMock(returncode=0, stdout=json.dumps(search_json), stderr="")
        with patch("subprocess.run", return_value=mock_result):
            summaries = search_threads("test")
        assert len(summaries) == 2

    def test_handles_dict_response_with_messages_key(self):
        """Cover the fallback 'messages' key in search_threads."""
        item = {
            "id": "t1",
            "date": "2026-03-01 10:00",
            "from": "a@b.com",
            "subject": "Test",
            "labels": [],
            "messageCount": 1,
        }
        wrapped = {"messages": [item]}
        mock_result = MagicMock(returncode=0, stdout=json.dumps(wrapped), stderr="")
        with patch("subprocess.run", return_value=mock_result):
            summaries = search_threads("test")
        assert len(summaries) == 1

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

    def test_raises_api_error_on_non_dict_response(self):
        """Cover the 'not isinstance(data, dict)' branch in get_thread."""
        mock_result = MagicMock(returncode=0, stdout=json.dumps([1, 2, 3]), stderr="")
        with patch("subprocess.run", return_value=mock_result):
            with pytest.raises(GogAPIError):
                get_thread("someid")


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

    def test_raises_api_error_on_non_dict_response(self):
        """Cover the 'not isinstance(data, dict)' branch in get_message."""
        mock_result = MagicMock(returncode=0, stdout=json.dumps([1, 2, 3]), stderr="")
        with patch("subprocess.run", return_value=mock_result):
            with pytest.raises(GogAPIError):
                get_message("someid")


class TestDownloadAttachments:
    def test_calls_gog_with_download_flags(self, tmp_path):
        from gog2md.gog_wrapper import download_attachments

        mock_result = MagicMock(returncode=0, stdout="[]", stderr="")
        with patch("subprocess.run", return_value=mock_result) as mock_run:
            result = download_attachments("threadX", tmp_path)
        args = mock_run.call_args[0][0]
        assert "--download" in args
        assert "--out-dir" in args
        assert isinstance(result, list)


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

    def test_decode_body_no_data_returns_none(self, thread_json):
        from gog2md.gog_wrapper import MessagePart

        part = MessagePart(
            mime_type="text/plain",
            part_id="0",
            body_data=None,
            body_size=0,
        )
        assert part.decode_body() is None

    def test_decode_body_invalid_base64_returns_none(self, thread_json):
        """Cover lines 65-66: except Exception → return None."""
        from unittest.mock import patch

        from gog2md.gog_wrapper import MessagePart

        part = MessagePart(
            mime_type="text/plain",
            part_id="0",
            body_data="dGVzdA==",  # valid base64 for "test"
            body_size=4,
        )
        # Force an exception in urlsafe_b64decode to cover the except branch
        import base64

        with patch.object(base64, "urlsafe_b64decode", side_effect=ValueError("bad")):
            result = part.decode_body()
        assert result is None

    def test_get_html_body_returns_none_when_no_html(self, thread_json):
        data = thread_json["messages"][0]
        data["payload"]["mimeType"] = "text/plain"
        data["payload"]["body"]["data"] = ""  # no content either
        msg = Message.from_json(data)
        # Only has text/plain part — get_html_body should return None
        assert msg.get_html_body() is None

    def test_get_text_body_returns_none_when_no_text(self, thread_json):
        data = thread_json["messages"][0]
        # mimeType is text/html, so _find_parts("text/plain") finds nothing
        msg = Message.from_json(data)
        assert msg.get_text_body() is None

    def test_date_property_falls_back_to_internal_date_on_bad_header(self, thread_json):
        """Cover lines 136-138: invalid Date header falls back to internal_date."""
        data = thread_json["messages"][0]
        # Inject an unparseable Date header
        for h in data["payload"]["headers"]:
            if h["name"] == "Date":
                h["value"] = "not a date"
        msg = Message.from_json(data)
        # Should fall back to internal_date without raising
        date = msg.date
        assert date == msg.internal_date

    def test_message_from_json_multipart(self, thread_json):
        """Cover the parts_data branch (non-empty list)."""
        import base64

        html_b64 = base64.b64encode(b"<p>hello</p>").decode()
        text_b64 = base64.b64encode(b"hello").decode()
        data = {
            "id": "msgX",
            "threadId": "threadX",
            "labelIds": ["INBOX"],
            "internalDate": "1740844320000",
            "payload": {
                "mimeType": "multipart/alternative",
                "headers": [
                    {"name": "From", "value": "a@b.com"},
                    {"name": "Subject", "value": "Test"},
                    {"name": "Date", "value": "Mon, 01 Mar 2026 14:32:00 +0000"},
                ],
                "parts": [
                    {
                        "mimeType": "text/plain",
                        "partId": "0",
                        "body": {"size": 5, "data": text_b64},
                        "parts": [],
                    },
                    {
                        "mimeType": "text/html",
                        "partId": "1",
                        "body": {"size": 12, "data": html_b64},
                        "parts": [],
                    },
                ],
            },
        }
        msg = Message.from_json(data)
        assert msg.get_html_body() == "<p>hello</p>"
        assert msg.get_text_body() == "hello"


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
