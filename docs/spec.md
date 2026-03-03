# Technical Spec: gog2md

## Overview

gog2md is a Python CLI/TUI tool that converts Gmail emails to Markdown using [gog](https://github.com/steipete/gogcli) for Gmail API access. It preserves thread structure, metadata, and optionally downloads attachments and inline images.

**Target Python version**: 3.11+
**Package manager**: uv
**Dependencies**: typer, textual, markdownify, beautifulsoup4, pyyaml

## Architecture

### High-Level Flow

```
User Input (CLI/TUI)
    ↓
gog_wrapper.py → Shell out to gog commands
    ↓
JSON parsing → Extract threads/messages
    ↓
converter.py → HTML → Markdown
    ↓
writer.py → YAML frontmatter + Markdown files
    ↓
Output directory with .md files
```

### Module Breakdown

#### 1. `cli.py` - Typer-based CLI

**Responsibilities**:
- Define CLI commands: `message`, `thread`, `search`, `tui`
- Parse arguments and options
- Validate inputs (message IDs, thread IDs, queries)
- Call gog_wrapper and coordinate conversion pipeline
- Handle user-facing errors (gog not found, auth failures)

**Commands**:

```python
@app.command()
def message(
    message_id: str,
    output: Optional[Path] = None,
    download_attachments: bool = False
) -> None:
    """Export a single message to Markdown."""

@app.command()
def thread(
    thread_id: str,
    output: Optional[Path] = None,
    download_attachments: bool = False,
    flatten: bool = False
) -> None:
    """Export a thread (conversation) to Markdown."""

@app.command()
def search(
    query: str,
    output_dir: Path = Path("./emails"),
    organize_by: OrganizeBy = OrganizeBy.DATE,
    max_results: int = 100,
    download_attachments: bool = False
) -> None:
    """Search and export multiple messages/threads."""

@app.command()
def tui() -> None:
    """Launch interactive TUI for browsing and exporting."""
```

**Key types**:
```python
from enum import Enum

class OrganizeBy(str, Enum):
    DATE = "date"
    THREAD = "thread"
    LABEL = "label"
```

#### 2. `tui.py` - Textual-based TUI

**Responsibilities**:
- Display message list table (top 50 by default)
- Provide search input (Gmail query syntax)
- Label filter checkboxes (populated from available labels)
- Message selection (checkboxes in table)
- Export button (calls same pipeline as CLI)
- Status bar for feedback

**Textual widgets**:
- `DataTable`: Message list (columns: select, subject, from, date, labels)
- `Input`: Search query field
- `Checkbox`: Label filters
- `Button`: Export, Refresh
- `Footer`: Status messages, progress

**Data flow**:
```
Load messages (gog gmail search)
    ↓
Display in table
    ↓
User selects messages + filters
    ↓
Export button clicked
    ↓
Call writer.export_threads(selected_threads)
```

**State management**:
```python
class TUIState:
    messages: List[Message]
    selected_message_ids: Set[str]
    active_labels: Set[str]
    search_query: str

    def get_filtered_messages(self) -> List[Message]:
        """Apply label filters and search to messages."""
```

#### 3. `gog_wrapper.py` - gog Command Interface

**Responsibilities**:
- Execute gog commands via subprocess
- Parse JSON output
- Handle errors (command not found, auth failures, network issues)
- Provide typed data structures for gog responses

**Functions**:

```python
def check_gog_installed() -> bool:
    """Check if gog is installed and in PATH."""

def search_threads(
    query: str,
    max_results: int = 100
) -> List[ThreadSummary]:
    """
    Execute: gog gmail search '<query>' --json --max <max>
    Returns list of thread summaries.
    """

def get_thread(thread_id: str) -> Thread:
    """
    Execute: gog gmail thread get <thread_id> --json
    Returns full thread with messages.
    """

def get_message(message_id: str) -> Message:
    """
    Execute: gog gmail message get <message_id> --json
    Returns single message.
    """

def download_attachments(
    thread_id: str,
    output_dir: Path
) -> List[Path]:
    """
    Execute: gog gmail thread get <thread_id> --download --out-dir <output_dir>
    Returns paths to downloaded attachments.
    """
```

**Data structures**:

```python
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

@dataclass
class ThreadSummary:
    id: str
    date: datetime
    from_: str
    subject: str
    labels: List[str]
    message_count: int

    @classmethod
    def from_json(cls, data: dict) -> 'ThreadSummary':
        """Parse from gog search JSON."""

@dataclass
class Header:
    name: str
    value: str

@dataclass
class MessagePart:
    mime_type: str
    part_id: str
    body_data: Optional[str]  # base64-encoded
    body_size: int
    filename: Optional[str] = None

@dataclass
class Message:
    id: str
    thread_id: str
    internal_date: datetime
    label_ids: List[str]
    headers: List[Header]
    parts: List[MessagePart]

    def get_header(self, name: str) -> Optional[str]:
        """Get header value by name (case-insensitive)."""

    def get_html_body(self) -> Optional[str]:
        """Extract and decode HTML body from parts."""

    def get_text_body(self) -> Optional[str]:
        """Extract and decode plain text body from parts."""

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
        # Parse from "Date" header or fall back to internal_date

    @classmethod
    def from_json(cls, data: dict) -> 'Message':
        """Parse from gog message JSON."""

@dataclass
class Thread:
    id: str
    history_id: str
    messages: List[Message]

    @property
    def subject(self) -> str:
        """Get subject from first message."""
        return self.messages[0].subject if self.messages else "(No Subject)"

    @property
    def participants(self) -> List[str]:
        """Extract unique email addresses from From/To headers."""

    @property
    def date_range(self) -> tuple[datetime, datetime]:
        """Get earliest and latest message dates."""

    @property
    def labels(self) -> List[str]:
        """Get unique labels across all messages."""

    @classmethod
    def from_json(cls, data: dict) -> 'Thread':
        """Parse from gog thread get JSON."""
```

**Error handling**:

```python
class GogError(Exception):
    """Base exception for gog-related errors."""

class GogNotFoundError(GogError):
    """gog command not found in PATH."""

class GogAuthError(GogError):
    """gog authentication failed."""

class GogAPIError(GogError):
    """Gmail API error from gog."""
```

#### 4. `converter.py` - HTML to Markdown Conversion

**Responsibilities**:
- Clean HTML (remove scripts, styles, tracking pixels)
- Handle Gmail-specific structures (quote blocks, signatures)
- Convert HTML to Markdown using markdownify
- Extract and download inline images
- Post-process Markdown (normalize whitespace, fix artifacts)

**Functions**:

```python
from bs4 import BeautifulSoup
from markdownify import markdownify as md

def convert_html_to_markdown(
    html: str,
    message_id: str,
    image_dir: Optional[Path] = None
) -> str:
    """
    Main conversion pipeline:
    1. Parse HTML with BeautifulSoup
    2. Pre-clean (remove junk)
    3. Handle Gmail quote blocks
    4. Extract inline images
    5. Convert to Markdown
    6. Post-process
    """

def pre_clean_html(soup: BeautifulSoup) -> BeautifulSoup:
    """
    Remove:
    - <script> tags
    - <style> tags
    - Tracking pixels (1x1 images)
    - Gmail metadata divs
    """

def handle_gmail_quotes(soup: BeautifulSoup) -> BeautifulSoup:
    """
    Convert <div class="gmail_quote"> to blockquote structure
    that markdownify will convert to > syntax.
    """

def extract_inline_images(
    soup: BeautifulSoup,
    message_id: str,
    image_dir: Path
) -> BeautifulSoup:
    """
    Find <img> tags with src:
    - data:image/... → decode base64, save to file
    - http(s):// → download, save to file
    Replace src with relative path: ./images/<message_id>_<n>.png
    """

def post_process_markdown(md_text: str) -> str:
    """
    - Normalize whitespace (no more than 2 consecutive newlines)
    - Fix common markdownify artifacts
    - Trim leading/trailing whitespace
    """
```

**Configuration**:

```python
from markdownify import MarkdownConverter

class GmailMarkdownConverter(MarkdownConverter):
    """Custom converter with Gmail-specific handling."""

    def convert_blockquote(self, el, text, convert_as_inline):
        """Handle nested quotes properly."""

    def convert_table(self, el, text, convert_as_inline):
        """Convert HTML tables to Markdown tables."""
```

#### 5. `threading.py` - Thread Structure Preservation

**Responsibilities**:
- Group messages into threads
- Sort messages chronologically within threads
- Deduplicate threads (when same thread appears multiple times in search)
- Determine thread hierarchy (for potential future nested display)

**Functions**:

```python
from typing import Dict, List

def group_messages_by_thread(messages: List[Message]) -> Dict[str, List[Message]]:
    """Group messages by thread_id."""

def deduplicate_threads(threads: List[Thread]) -> List[Thread]:
    """Remove duplicate threads (by thread ID)."""

def sort_messages_in_thread(messages: List[Message]) -> List[Message]:
    """Sort messages chronologically (by date)."""

def get_thread_hierarchy(thread: Thread) -> List[List[Message]]:
    """
    Analyze In-Reply-To and References headers to determine
    message hierarchy within thread.

    Returns list of levels, where each level contains messages
    at that depth.

    Future feature: not used in initial implementation.
    """
```

#### 6. `writer.py` - File Output

**Responsibilities**:
- Generate YAML frontmatter
- Format Markdown content (headers, separators)
- Organize output files (by date/thread/label)
- Handle file naming (slugify subjects, avoid collisions)
- Check for existing files (incremental update logic)

**Functions**:

```python
import yaml
from pathlib import Path
from datetime import datetime

def export_thread(
    thread: Thread,
    output_path: Path,
    download_attachments: bool = False,
    image_dir: Optional[Path] = None
) -> None:
    """
    Export a single thread to a Markdown file.

    Format:
    ---
    subject: "..."
    thread_id: "..."
    message_ids: [...]
    participants: [...]
    date_range: "YYYY-MM-DD to YYYY-MM-DD"
    labels: [...]
    ---

    # Subject

    ## Sender <email> — Date

    [message body in markdown]

    ---

    ## Sender <email> — Date

    [message body in markdown]
    """

def export_message(
    message: Message,
    output_path: Path,
    download_attachments: bool = False,
    image_dir: Optional[Path] = None
) -> None:
    """Export a single message (not thread-aware)."""

def generate_frontmatter(thread: Thread) -> str:
    """Generate YAML frontmatter as string."""

def format_message_header(message: Message) -> str:
    """
    Return: ## Sender Name <email> — YYYY-MM-DD HH:MM
    """

def slugify(text: str, max_length: int = 50) -> str:
    """
    Convert subject to filename-safe slug:
    - Lowercase
    - Replace spaces with hyphens
    - Remove special characters
    - Truncate to max_length
    """

def generate_filename(
    thread: Thread,
    organize_by: OrganizeBy,
    output_dir: Path
) -> Path:
    """
    Generate output filename based on organization strategy:

    - DATE: <output_dir>/YYYY-MM-DD_<subject_slug>.md
    - THREAD: <output_dir>/<thread_id>_<subject_slug>.md
    - LABEL: <output_dir>/<primary_label>/<subject_slug>.md
    """

def should_skip_existing(output_path: Path) -> bool:
    """
    Check if file exists and is non-empty.
    Returns True if we should skip writing.
    """
```

**Output format**:

```markdown
---
subject: "Re: API design discussion"
thread_id: "18d4f2a3b8c9e1f0"
message_ids: ["msg1", "msg2", "msg3"]
participants: ["alice@example.com", "bob@example.com"]
date_range: "2026-03-01 to 2026-03-03"
labels: ["important", "engineering"]
exported_at: "2026-03-03T14:32:00Z"
---

# Re: API design discussion

## Alice Johnson <alice@example.com> — 2026-03-01 14:32

Hey Bob, I've been thinking about the API design...

[converted markdown content]

---

## Bob Smith <bob@example.com> — 2026-03-02 09:15

> On Mar 1, Alice wrote:
> > Hey Bob, I've been thinking about the API design...

Thanks Alice, I like the approach. One question...

[converted markdown content]
```

## Data Flow Examples

### CLI: Search and Export

```
$ gog2md search 'newer_than:7d label:important' --output-dir ./emails --organize-by date

1. cli.search() called
2. gog_wrapper.check_gog_installed() → verify gog exists
3. gog_wrapper.search_threads(query, max=100) → get thread summaries
4. threading.deduplicate_threads() → remove duplicates
5. For each thread:
   a. gog_wrapper.get_thread(thread_id) → get full thread
   b. For each message in thread:
      - converter.convert_html_to_markdown(html) → convert body
   c. writer.export_thread(thread, output_path) → write to file
6. Print summary: "Exported 5 threads to ./emails/"
```

### TUI: Browse and Export

```
$ gog2md tui

1. tui.run() → launch Textual app
2. On startup:
   - gog_wrapper.search_threads('newer_than:7d', max=50) → load messages
   - Populate DataTable
3. User filters by label "important":
   - TUIState.active_labels.add("important")
   - Refresh table with filtered messages
4. User selects 3 messages (checkboxes)
5. User clicks "Export" button:
   - Get thread IDs from selected messages
   - For each thread:
     - gog_wrapper.get_thread(thread_id)
     - converter.convert_html_to_markdown()
     - writer.export_thread()
6. Show success message in status bar
```

## Configuration

**pyproject.toml**:

```toml
[project]
name = "gog2md"
version = "0.1.0"
description = "Convert Gmail emails to Markdown using gog CLI"
authors = [{name = "Your Name", email = "you@example.com"}]
requires-python = ">=3.11"
dependencies = [
    "typer[all]>=0.12.0",
    "textual>=0.82.0",
    "markdownify>=0.13.0",
    "beautifulsoup4>=4.12.0",
    "pyyaml>=6.0.0",
    "lxml>=5.0.0",  # for BeautifulSoup HTML parsing
]

[project.scripts]
gog2md = "gog2md.cli:app"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.uv]
dev-dependencies = [
    "pytest>=8.0.0",
    "pytest-cov>=5.0.0",
    "mypy>=1.11.0",
    "ruff>=0.6.0",
]
```

## Testing Strategy

### Unit Tests

**`tests/test_gog_wrapper.py`**:
- Mock subprocess calls to gog
- Test JSON parsing with sample gog output
- Test error handling (command not found, auth errors)

**`tests/test_converter.py`**:
- Test HTML cleaning (remove scripts/styles)
- Test Gmail quote block conversion
- Test inline image extraction
- Test post-processing

**`tests/test_threading.py`**:
- Test message grouping by thread
- Test deduplication
- Test chronological sorting

**`tests/test_writer.py`**:
- Test frontmatter generation
- Test filename generation (all organize strategies)
- Test slugification
- Test file existence checking

### Integration Tests

**`tests/integration/test_cli.py`**:
- Use sample gog JSON responses (fixtures)
- Test end-to-end CLI commands
- Verify output file structure and content

**`tests/integration/test_tui.py`**:
- Use Textual's testing framework
- Test user interactions (search, filter, select, export)

### Test Fixtures

**`tests/fixtures/gog_search_response.json`**:
Sample output from `gog gmail search --json`

**`tests/fixtures/gog_thread_response.json`**:
Sample output from `gog gmail thread get --json`

**`tests/fixtures/sample_email.html`**:
Sample Gmail HTML email with quotes, images, tables

## Security & Privacy

### Credentials
- **No credential storage**: gog2md relies on gog's authentication
- **No Gmail API direct access**: Only shells out to gog commands
- **User responsibility**: Users must secure their gog credentials

### Data Handling
- **Local processing only**: No data sent to external services
- **Image downloads**: Downloaded from Gmail servers via gog, saved locally
- **Temporary files**: HTML parsing happens in-memory, no temp files

### Input Validation
- **Thread/message IDs**: Validate format (alphanumeric strings)
- **File paths**: Sanitize to prevent path traversal
- **Gmail queries**: Pass through to gog (gog validates)

## Performance Considerations

### Bottlenecks
- **gog subprocess calls**: Each thread requires a subprocess call
- **HTML parsing**: BeautifulSoup parsing can be slow for complex emails
- **Image downloads**: Sequential downloads (not parallelized initially)

### Optimizations
- **Batch processing**: Process threads in batches of 10-20
- **Caching**: Consider caching thread data during TUI session
- **Parallel downloads**: Future enhancement for image downloads

### Limits
- **TUI message limit**: Default 50 messages (configurable)
- **Search results**: Default 100 threads (respects `--max` flag)
- **File size**: No explicit limit, but large threads may be slow

## Error Handling

### Error Categories

1. **Dependency Errors**:
   - gog not installed → Print message, exit with code 1
   - gog not authenticated → Forward gog error, suggest `gog auth login`

2. **Input Errors**:
   - Invalid thread/message ID → Typer validation error
   - Invalid query syntax → Forward gog error

3. **Conversion Errors**:
   - HTML parsing fails → Log warning, export with placeholder
   - Empty HTML body → Log warning, export with "(Empty message)"
   - Image download fails → Log warning, use broken image link

4. **I/O Errors**:
   - Output directory not writable → Print error, exit with code 1
   - Disk full → Print error, exit with code 1

### Error Messages

**User-friendly format**:
```
❌ Error: gog command not found

gog2md requires gog to be installed and in your PATH.

Install gog: https://github.com/steipete/gogcli

Or install with Homebrew:
  brew install steipete/tap/gog
```

**Warning format**:
```
⚠️  Warning: Failed to convert HTML for message <message_id>
    Reason: Invalid HTML structure
    Action: Exported with placeholder text
```

## Logging

**Levels**:
- `DEBUG`: gog commands, JSON parsing details
- `INFO`: Export progress (threads processed, files written)
- `WARNING`: Conversion failures, skipped files
- `ERROR`: Fatal errors (gog not found, auth failures)

**Output**:
- CLI: Log to stderr (don't mix with stdout)
- TUI: Log to status bar + optional log file

**Configuration**:
```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
    stream=sys.stderr
)
```

## Future Enhancements (Out of Scope)

1. **Attachment conversion**: Convert PDF/DOCX attachments to Markdown
2. **Parallel processing**: Concurrent thread fetching and conversion
3. **Watch mode**: Monitor label for new emails, auto-export
4. **Custom templates**: User-defined output format templates
5. **Plugin system**: Custom converters, formatters
6. **Export formats**: PDF, HTML, JSON in addition to Markdown
7. **Thread hierarchy visualization**: Nested display of replies
8. **Search history**: Save and reuse common queries
9. **Diff mode**: Show changes between exports of same thread
10. **Integration**: Direct API access (bypass gog for performance)
