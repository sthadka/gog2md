"""File output: YAML frontmatter, Markdown formatting, file naming, and writing."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

import yaml

from .converter import convert_html_to_markdown
from .gog_wrapper import Message, Thread
from .threading import sort_messages_in_thread


class OrganizeBy:
    DATE = "date"
    THREAD = "thread"
    LABEL = "label"


def slugify(text: str, max_length: int = 50) -> str:
    """Convert subject to filename-safe slug."""
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-+", "-", text)
    text = text.strip("-")
    return text[:max_length].rstrip("-")


def generate_frontmatter(thread: Thread) -> str:
    """Generate YAML frontmatter as string."""
    start, end = thread.date_range
    date_range = (
        f"{start.strftime('%Y-%m-%d')} to {end.strftime('%Y-%m-%d')}"
        if start.date() != end.date()
        else start.strftime("%Y-%m-%d")
    )
    data = {
        "subject": thread.subject,
        "thread_id": thread.id,
        "message_ids": [m.id for m in thread.messages],
        "participants": thread.participants,
        "date_range": date_range,
        "labels": thread.labels,
        "exported_at": datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    dumped = yaml.dump(data, default_flow_style=False, allow_unicode=True)
    return f"---\n{dumped}---"


def format_message_header(message: Message) -> str:
    """Return: ## Sender Name <email> — YYYY-MM-DD HH:MM"""
    date_str = message.date.strftime("%Y-%m-%d %H:%M")
    return f"## {message.from_} — {date_str}"


_SYSTEM_LABELS = frozenset(
    {"INBOX", "UNREAD", "SENT", "DRAFT", "SPAM", "TRASH", "STARRED", "IMPORTANT"}
)


def _primary_label(thread: Thread) -> str:
    """Return the first non-system label, or 'unlabeled' if none found."""
    for label in thread.labels:
        if label not in _SYSTEM_LABELS:
            return label
    return "unlabeled"


def generate_filename(
    thread: Thread,
    organize_by: str,
    output_dir: Path,
) -> Path:
    """Generate output filename based on organization strategy."""
    slug = slugify(thread.subject)
    if organize_by == OrganizeBy.DATE:
        start, _ = thread.date_range
        prefix = start.strftime("%Y-%m-%d")
        return output_dir / f"{prefix}_{slug}.md"
    elif organize_by == OrganizeBy.THREAD:
        return output_dir / f"{thread.id}_{slug}.md"
    elif organize_by == OrganizeBy.LABEL:
        label = _primary_label(thread)
        label_dir = output_dir / slugify(label)
        return label_dir / f"{slug}.md"
    else:
        return output_dir / f"{slug}.md"


def should_skip_existing(output_path: Path) -> bool:
    """Return True if file exists and is non-empty."""
    return output_path.exists() and output_path.stat().st_size > 0


def is_source_newer(output_path: Path, source_date: datetime) -> bool:
    """Return True if source_date is newer than output_path's mtime.

    Returns True (should re-export) when the file doesn't exist or the
    source message is newer than the last export.
    """
    if not output_path.exists():
        return True
    file_mtime = datetime.fromtimestamp(output_path.stat().st_mtime, tz=UTC)
    return source_date > file_mtime


def _render_message_body(
    message: Message,
    image_dir: Path | None,
    strip_quotes: bool = False,
) -> str:
    """Convert message body to Markdown."""
    html = message.get_html_body()
    if html:
        return convert_html_to_markdown(
            html, message.id, image_dir, strip_quotes=strip_quotes
        )
    text = message.get_text_body()
    if text:
        return text.strip()
    return "(Empty message)"


def export_thread(
    thread: Thread,
    output_path: Path,
    download_attachments: bool = False,
    image_dir: Path | None = None,
    strip_quotes: bool = False,
) -> None:
    """Export a single thread to a Markdown file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    messages = sort_messages_in_thread(thread.messages)
    parts: list[str] = [generate_frontmatter(thread), f"\n# {thread.subject}\n"]

    for i, msg in enumerate(messages):
        parts.append(format_message_header(msg))
        parts.append("")
        parts.append(_render_message_body(msg, image_dir, strip_quotes=strip_quotes))
        if i < len(messages) - 1:
            parts.append("\n---\n")

    output_path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def export_message(
    message: Message,
    output_path: Path,
    download_attachments: bool = False,
    image_dir: Path | None = None,
) -> None:
    """Export a single message (not thread-aware)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    data = {
        "subject": message.subject,
        "message_id": message.id,
        "thread_id": message.thread_id,
        "from": message.from_,
        "to": message.to,
        "date": message.date.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "labels": message.label_ids,
        "exported_at": datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    dumped = yaml.dump(data, default_flow_style=False, allow_unicode=True)
    frontmatter = f"---\n{dumped}---"

    body = _render_message_body(message, image_dir)
    header = format_message_header(message)
    content = f"{frontmatter}\n\n# {message.subject}\n\n{header}\n\n{body}\n"
    output_path.write_text(content, encoding="utf-8")
