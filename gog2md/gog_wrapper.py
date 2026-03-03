"""gog command interface - subprocess calls, JSON parsing, typed data structures."""

from __future__ import annotations

import base64
import json
import logging
import subprocess
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class GogError(Exception):
    """Base exception for gog-related errors."""


class GogNotFoundError(GogError):
    """gog command not found in PATH."""


class GogAuthError(GogError):
    """gog authentication failed."""


class GogAPIError(GogError):
    """Gmail API error from gog."""


@dataclass
class Header:
    name: str
    value: str


@dataclass
class MessagePart:
    mime_type: str
    part_id: str
    body_data: str | None  # base64-encoded
    body_size: int
    filename: str | None = None
    parts: list[MessagePart] = field(default_factory=list)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> MessagePart:
        body = data.get("body", {})
        parts = [MessagePart.from_json(p) for p in data.get("parts", [])]
        return cls(
            mime_type=data.get("mimeType", ""),
            part_id=data.get("partId", ""),
            body_data=body.get("data"),
            body_size=body.get("size", 0),
            filename=data.get("filename") or None,
            parts=parts,
        )

    def decode_body(self) -> str | None:
        """Decode base64url-encoded body data."""
        if not self.body_data:
            return None
        try:
            padded = self.body_data + "=" * (-len(self.body_data) % 4)
            return base64.urlsafe_b64decode(padded).decode("utf-8", errors="replace")
        except Exception:
            return None


@dataclass
class Message:
    id: str
    thread_id: str
    internal_date: datetime
    label_ids: list[str]
    headers: list[Header]
    parts: list[MessagePart]

    def get_header(self, name: str) -> str | None:
        """Get header value by name (case-insensitive)."""
        name_lower = name.lower()
        for h in self.headers:
            if h.name.lower() == name_lower:
                return h.value
        return None

    def _find_parts(
        self, mime_type: str, part: MessagePart | None = None
    ) -> list[MessagePart]:
        """Recursively find parts with the given MIME type."""
        results: list[MessagePart] = []
        parts = part.parts if part else self.parts
        for p in parts:
            if p.mime_type == mime_type:
                results.append(p)
            results.extend(self._find_parts(mime_type, p))
        return results

    def get_html_body(self) -> str | None:
        """Extract and decode HTML body from parts."""
        html_parts = self._find_parts("text/html")
        for p in html_parts:
            decoded = p.decode_body()
            if decoded:
                return decoded
        return None

    def get_text_body(self) -> str | None:
        """Extract and decode plain text body from parts."""
        text_parts = self._find_parts("text/plain")
        for p in text_parts:
            decoded = p.decode_body()
            if decoded:
                return decoded
        return None

    @property
    def from_(self) -> str:
        return self.get_header("From") or "Unknown"

    @property
    def to(self) -> str:
        return self.get_header("To") or "Unknown"

    @property
    def subject(self) -> str:
        return self.get_header("Subject") or "(No Subject)"

    @property
    def date(self) -> datetime:
        date_str = self.get_header("Date")
        if date_str:
            try:
                from email.utils import parsedate_to_datetime

                return parsedate_to_datetime(date_str)
            except Exception:
                pass
        return self.internal_date

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Message:
        """Parse from gog message JSON."""
        internal_date_ms = int(data.get("internalDate", 0))
        internal_date = datetime.fromtimestamp(internal_date_ms / 1000, tz=UTC)
        payload = data.get("payload", {})
        headers = [
            Header(name=h.get("name", ""), value=h.get("value", ""))
            for h in payload.get("headers", [])
        ]
        parts_data = payload.get("parts", [])
        if not parts_data:
            # Single-part message: payload itself is the part
            parts = [MessagePart.from_json(payload)]
        else:
            parts = [MessagePart.from_json(p) for p in parts_data]
        return cls(
            id=data["id"],
            thread_id=data.get("threadId", ""),
            internal_date=internal_date,
            label_ids=data.get("labelIds", []),
            headers=headers,
            parts=parts,
        )


@dataclass
class Thread:
    id: str
    history_id: str
    messages: list[Message]

    @property
    def subject(self) -> str:
        return self.messages[0].subject if self.messages else "(No Subject)"

    @property
    def participants(self) -> list[str]:
        """Extract unique email addresses from From/To headers."""
        seen: set[str] = set()
        result: list[str] = []
        for msg in self.messages:
            for addr in [msg.from_, msg.to]:
                if addr and addr != "Unknown" and addr not in seen:
                    seen.add(addr)
                    result.append(addr)
        return result

    @property
    def date_range(self) -> tuple[datetime, datetime]:
        dates = [m.date for m in self.messages]
        return min(dates), max(dates)

    @property
    def labels(self) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for msg in self.messages:
            for label in msg.label_ids:
                if label not in seen:
                    seen.add(label)
                    result.append(label)
        return result

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Thread:
        messages = [Message.from_json(m) for m in data.get("messages", [])]
        return cls(
            id=data["id"],
            history_id=data.get("historyId", ""),
            messages=messages,
        )


@dataclass
class ThreadSummary:
    id: str
    date: datetime
    from_: str
    subject: str
    labels: list[str]
    message_count: int

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> ThreadSummary:
        """Parse from gog search JSON (gog native or Gmail API format)."""
        # gog native: "date" is "YYYY-MM-DD HH:MM"
        # Gmail API fallback: "internalDate" is milliseconds since epoch
        date_str = str(data.get("date", ""))
        date: datetime
        if date_str:
            try:
                date = datetime.strptime(date_str, "%Y-%m-%d %H:%M").replace(tzinfo=UTC)
            except ValueError:
                date = datetime.now(tz=UTC)
        else:
            internal_date_ms = int(data.get("internalDate", 0))
            date = datetime.fromtimestamp(internal_date_ms / 1000, tz=UTC)

        # gog native: "from"/"subject" at top level
        # Gmail API: nested in payload.headers
        from_val: str = str(data["from"]) if "from" in data else ""
        subject_val: str = str(data["subject"]) if "subject" in data else ""
        if not from_val or not subject_val:
            payload = data.get("payload", {})
            headers = {
                h["name"].lower(): h["value"] for h in payload.get("headers", [])
            }
            from_val = from_val or str(headers.get("from", "Unknown"))
            subject_val = subject_val or str(headers.get("subject", "(No Subject)"))

        return cls(
            id=str(data["id"]),
            date=date,
            from_=from_val or "Unknown",
            subject=subject_val or "(No Subject)",
            labels=list(data.get("labels", data.get("labelIds", []))),
            message_count=int(data.get("messageCount", 1)),
        )


def _run_gog(args: list[str]) -> Any:
    """Run a gog command and return parsed JSON output."""
    logger.debug("Running: gog %s", " ".join(args))
    try:
        result = subprocess.run(
            ["gog"] + args,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        raise GogNotFoundError(
            "gog command not found in PATH.\n"
            "Install gog: https://github.com/steipete/gogcli\n"
            "Or: brew install steipete/tap/gog"
        )

    if result.returncode != 0:
        stderr = result.stderr.lower()
        if "auth" in stderr or "unauthorized" in stderr or "token" in stderr:
            raise GogAuthError(
                f"gog authentication failed.\nRun: gog auth login\n\n{result.stderr}"
            )
        raise GogAPIError(
            f"gog command failed (exit {result.returncode}):\n{result.stderr}"
        )

    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as e:
        raise GogAPIError(
            f"Failed to parse gog output as JSON: {e}\n{result.stdout[:500]}"
        )


def check_gog_installed() -> bool:
    """Check if gog is installed and in PATH."""
    try:
        subprocess.run(["gog", "--version"], capture_output=True, check=False)
        return True
    except FileNotFoundError:
        return False


def search_threads(query: str, max_results: int = 100) -> list[ThreadSummary]:
    """Execute: gog gmail search '<query>' --json --max <max>"""
    data = _run_gog(["gmail", "search", query, "--json", "--max", str(max_results)])
    items: list[Any]
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        # gog native: {"threads": [...]}; fallback: {"messages": [...]}
        raw = data.get("threads") or data.get("messages") or []
        items = raw if isinstance(raw, list) else []
    else:
        items = []
    return [ThreadSummary.from_json(item) for item in items]


def get_thread(thread_id: str) -> Thread:
    """Execute: gog gmail thread get <thread_id> --json"""
    data = _run_gog(["gmail", "thread", "get", thread_id, "--json"])
    if not isinstance(data, dict):
        raise GogAPIError(f"Expected dict from thread get, got {type(data)}")
    # Unwrap gog envelope: {"downloaded": null, "thread": {...}}
    if "thread" in data:
        data = data["thread"]
    return Thread.from_json(data)


def get_message(message_id: str) -> Message:
    """Execute: gog gmail message get <message_id> --json"""
    data = _run_gog(["gmail", "message", "get", message_id, "--json"])
    if not isinstance(data, dict):
        raise GogAPIError(f"Expected dict from message get, got {type(data)}")
    return Message.from_json(data)


def download_attachments(thread_id: str, output_dir: Path) -> list[Path]:
    """Execute: gog gmail thread get <thread_id> --download --out-dir <output_dir>"""
    output_dir.mkdir(parents=True, exist_ok=True)
    out = str(output_dir)
    _run_gog(["gmail", "thread", "get", thread_id, "--download", "--out-dir", out])
    return list(output_dir.iterdir())
