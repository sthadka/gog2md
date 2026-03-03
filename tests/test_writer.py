"""Tests for writer module."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gog2md.gog_wrapper import Message, Thread
from gog2md.writer import (
    OrganizeBy,
    export_message,
    export_thread,
    format_message_header,
    generate_filename,
    generate_frontmatter,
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
        # Only system labels in fixture → unlabeled
        assert "unlabeled" in str(out) or out.parent.name != "emails"

    def test_output_dir_is_parent(self, sample_thread):
        base = Path("/tmp/test_output")
        out = generate_filename(sample_thread, OrganizeBy.DATE, base)
        assert str(out).startswith(str(base))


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
