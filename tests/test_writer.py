"""Tests for writer module."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gog2md.gog_wrapper import Message, MessagePart, Thread
from gog2md.writer import (
    OrganizeBy,
    _render_message_body,
    export_message,
    export_thread,
    format_message_header,
    generate_filename,
    generate_frontmatter,
    is_source_newer,
    should_skip_existing,
    slugify,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def thread_json() -> dict:
    return json.loads((FIXTURES / "gog_thread_response.json").read_text())


@pytest.fixture
def sample_thread(thread_json) -> Thread:
    return Thread.from_json(thread_json)


@pytest.fixture
def sample_message(thread_json) -> Message:
    return Message.from_json(thread_json["messages"][0])


class TestSlugify:
    def test_lowercases(self):
        assert slugify("HELLO WORLD") == "hello-world"

    def test_replaces_spaces_with_hyphens(self):
        result = slugify("hello world")
        assert " " not in result
        assert "-" in result

    def test_removes_special_chars(self):
        result = slugify("Re: Hello! (test)")
        assert "!" not in result
        assert "(" not in result
        assert ")" not in result

    def test_truncates_to_max_length(self):
        long_text = "a" * 100
        result = slugify(long_text, max_length=50)
        assert len(result) <= 50

    def test_handles_empty_string(self):
        assert slugify("") == ""

    def test_removes_leading_trailing_hyphens(self):
        result = slugify("!hello!")
        assert not result.startswith("-")
        assert not result.endswith("-")


class TestGenerateFrontmatter:
    def test_contains_required_keys(self, sample_thread):
        fm = generate_frontmatter(sample_thread)
        assert "subject:" in fm
        assert "thread_id:" in fm
        assert "message_ids:" in fm
        assert "participants:" in fm
        assert "date_range:" in fm
        assert "labels:" in fm
        assert "exported_at:" in fm

    def test_starts_and_ends_with_delimiters(self, sample_thread):
        fm = generate_frontmatter(sample_thread)
        assert fm.startswith("---")
        assert fm.endswith("---")

    def test_subject_matches_thread(self, sample_thread):
        fm = generate_frontmatter(sample_thread)
        assert sample_thread.subject in fm


class TestFormatMessageHeader:
    def test_includes_sender_and_date(self, sample_message):
        header = format_message_header(sample_message)
        assert "alice@example.com" in header or "Alice Johnson" in header
        assert "2026" in header

    def test_starts_with_h2_marker(self, sample_message):
        header = format_message_header(sample_message)
        assert header.startswith("## ")


class TestGenerateFilename:
    def test_date_strategy(self, sample_thread):
        out = generate_filename(sample_thread, OrganizeBy.DATE, Path("/tmp/emails"))
        name = out.name
        # Should start with date prefix YYYY-MM-DD
        assert name[:4].isdigit()
        assert name[4] == "-"
        assert name.endswith(".md")

    def test_thread_strategy(self, sample_thread):
        out = generate_filename(sample_thread, OrganizeBy.THREAD, Path("/tmp/emails"))
        assert sample_thread.id in out.name

    def test_label_strategy(self, sample_thread):
        out = generate_filename(sample_thread, OrganizeBy.LABEL, Path("/tmp/emails"))
        # Should be nested under a label subdirectory
        assert out.parent != Path("/tmp/emails")
        assert out.name.endswith(".md")

    def test_label_strategy_skips_system_labels(self, thread_json):
        # Thread with INBOX + IMPORTANT (both system) → fallback to unlabeled
        thread = Thread.from_json(thread_json)
        out = generate_filename(thread, OrganizeBy.LABEL, Path("/tmp/emails"))
        # Only system labels in fixture → unlabeled subdir
        assert "unlabeled" in str(out)

    def test_label_strategy_uses_first_non_system_label(self, thread_json):
        """Cover line 68: return label (non-system label found)."""
        thread = Thread.from_json(thread_json)
        # Inject a non-system label into the first message
        thread.messages[0].label_ids = ["INBOX", "project-alpha"]
        out = generate_filename(thread, OrganizeBy.LABEL, Path("/tmp/emails"))
        assert "project-alpha" in str(out)

    def test_output_dir_is_parent(self, sample_thread):
        base = Path("/tmp/test_output")
        out = generate_filename(sample_thread, OrganizeBy.DATE, base)
        assert str(out).startswith(str(base))

    def test_unknown_strategy_returns_slug_md(self, sample_thread):
        """Cover the else branch in generate_filename."""
        out = generate_filename(sample_thread, "unknown", Path("/tmp/emails"))
        assert out.name.endswith(".md")
        assert out.parent == Path("/tmp/emails")


class TestIsSourceNewer:
    def test_returns_true_when_file_missing(self, tmp_path):
        from datetime import UTC, datetime

        date = datetime.now(tz=UTC)
        assert is_source_newer(tmp_path / "missing.md", date) is True

    def test_returns_true_when_source_newer_than_file(self, tmp_path):
        import time
        from datetime import UTC, datetime

        f = tmp_path / "old.md"
        f.write_text("old content")
        # Ensure file mtime is in the past
        time.sleep(0.01)
        future_date = datetime.now(tz=UTC)
        assert is_source_newer(f, future_date) is True

    def test_returns_false_when_file_newer_than_source(self, tmp_path):
        from datetime import UTC, datetime

        f = tmp_path / "new.md"
        f.write_text("content")
        past_date = datetime.fromtimestamp(0, tz=UTC)  # epoch
        assert is_source_newer(f, past_date) is False


class TestShouldSkipExisting:
    def test_returns_false_for_nonexistent_file(self, tmp_path):
        assert not should_skip_existing(tmp_path / "missing.md")

    def test_returns_true_for_existing_nonempty_file(self, tmp_path):
        f = tmp_path / "exists.md"
        f.write_text("content")
        assert should_skip_existing(f)

    def test_returns_false_for_empty_file(self, tmp_path):
        f = tmp_path / "empty.md"
        f.write_text("")
        assert not should_skip_existing(f)


class TestRenderMessageBody:
    def _make_message(self, thread_json, *, with_html=True, with_text=True) -> Message:
        import base64
        from datetime import UTC, datetime

        from gog2md.gog_wrapper import Header

        html_b64 = base64.b64encode(b"<p>hello html</p>").decode()
        text_b64 = base64.b64encode(b"hello text").decode()
        parts: list[MessagePart] = []
        if with_html:
            parts.append(
                MessagePart(
                    mime_type="text/html",
                    part_id="0",
                    body_data=html_b64,
                    body_size=len(html_b64),
                )
            )
        if with_text:
            parts.append(
                MessagePart(
                    mime_type="text/plain",
                    part_id="1",
                    body_data=text_b64,
                    body_size=len(text_b64),
                )
            )
        return Message(
            id="msg_test",
            thread_id="thread_test",
            internal_date=datetime.now(tz=UTC),
            label_ids=["INBOX"],
            headers=[
                Header(name="From", value="a@b.com"),
                Header(name="Subject", value="Test"),
                Header(name="Date", value="Mon, 01 Mar 2026 14:32:00 +0000"),
            ],
            parts=parts,
        )

    def test_text_fallback_when_no_html(self, thread_json):
        """Cover lines 109-111: text body used when no HTML."""
        msg = self._make_message(thread_json, with_html=False, with_text=True)
        result = _render_message_body(msg, None)
        assert "hello text" in result

    def test_empty_message_when_no_content(self, thread_json):
        """Cover line 112: returns '(Empty message)' when no body."""
        msg = self._make_message(thread_json, with_html=False, with_text=False)
        result = _render_message_body(msg, None)
        assert result == "(Empty message)"


class TestExportThread:
    def test_creates_file_at_path(self, sample_thread, tmp_path):
        out = tmp_path / "thread.md"
        export_thread(sample_thread, out)
        assert out.exists()

    def test_file_contains_frontmatter(self, sample_thread, tmp_path):
        out = tmp_path / "thread.md"
        export_thread(sample_thread, out)
        content = out.read_text()
        assert content.startswith("---")
        assert "subject:" in content

    def test_file_contains_subject_heading(self, sample_thread, tmp_path):
        out = tmp_path / "thread.md"
        export_thread(sample_thread, out)
        content = out.read_text()
        assert f"# {sample_thread.subject}" in content

    def test_creates_parent_dirs(self, sample_thread, tmp_path):
        out = tmp_path / "nested" / "dir" / "thread.md"
        export_thread(sample_thread, out)
        assert out.exists()


class TestExportMessage:
    def test_creates_file_at_path(self, sample_message, tmp_path):
        out = tmp_path / "message.md"
        export_message(sample_message, out)
        assert out.exists()

    def test_file_contains_frontmatter(self, sample_message, tmp_path):
        out = tmp_path / "message.md"
        export_message(sample_message, out)
        content = out.read_text()
        assert content.startswith("---")
        assert "message_id:" in content

    def test_file_contains_subject_heading(self, sample_message, tmp_path):
        out = tmp_path / "message.md"
        export_message(sample_message, out)
        content = out.read_text()
        assert f"# {sample_message.subject}" in content
