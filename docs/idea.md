# gog2md

## Problem

Email contains valuable information for documentation and analysis, but Gmail's native interface and export options don't provide clean, portable, version-controllable text formats. Users need to:

- Extract technical discussions and decisions for documentation
- Archive important emails in a future-proof format
- Process email content with LLMs and text analysis tools
- Convert conversation threads into readable knowledge artifacts

**Current pain**: Manually copy-pasting emails loses metadata and structure. Gmail's "Download message" produces raw .eml files that aren't human-readable. Existing email-to-markdown tools require IMAP access and don't leverage gog's OAuth/API layer.

**Solution**: A CLI tool that uses gog to fetch emails and converts them to clean Markdown with preserved threading, metadata, and optional attachments.

## Context

**Technical foundation**:
- User has [gog](https://github.com/steipete/gogcli) installed and configured
- Python + uv for package management
- Target use case: Ad-hoc archiving of dozens to hundreds of emails
- Open source on GitHub

**What we're building on**:
- gog's JSON output provides structured email data
- gog's search syntax (`newer_than:7d`, labels, etc.) for filtering
- gog's attachment download capabilities (`--download`, `--out-dir`)
- Python HTML-to-Markdown libraries (markdownify, MarkItDown, html2text)

**Constraints**:
- Keep it simple (no performance optimization for thousands of emails)
- Shell out to gog commands (don't reimplement Gmail API)
- Graceful degradation (warn on conversion errors, continue processing)

## Approach: Unified CLI with Thread Awareness + TUI

**Architecture**: Python package with both CLI and TUI interfaces that wrap gog commands.

**Structure**:
```
gog2md/
├── gog2md/
│   ├── __init__.py
│   ├── cli.py           # Typer-based CLI
│   ├── tui.py           # Textual-based TUI
│   ├── gog_wrapper.py   # Shell out to gog, parse JSON
│   ├── converter.py     # HTML → Markdown conversion
│   ├── threading.py     # Thread structure preservation
│   └── writer.py        # File organization, frontmatter
├── tests/
├── pyproject.toml       # uv config
└── README.md
```

**CLI interface** (using [Typer](https://typer.tiangolo.com/)):
```bash
# Single email by message ID
gog2md message <messageId> [--output file.md] [--download-attachments]

# Thread (conversation) by thread ID
gog2md thread <threadId> [--output file.md] [--download-attachments] [--flatten]

# Search query (multiple results)
gog2md search 'newer_than:7d label:important' \
  [--output-dir ./emails] \
  [--organize-by date|thread|label] \
  [--max 100] \
  [--download-attachments]

# Launch TUI (interactive mode)
gog2md tui
```

**TUI interface** (using [Textual](https://github.com/Textualize/textual)):
- **Default view**: Shows top 50 most recent messages in a table
- **Search**: Text input for Gmail query syntax (`newer_than:7d`, `from:alice`, etc.)
- **Filter by labels**: Multi-select label filter (checkboxes)
- **Select messages**: Checkbox selection for individual messages or threads
- **Export**: Button to export selected messages to Markdown
- **Preview**: Optional pane showing email preview before export

**TUI Benefits**:
- Browse and select emails visually
- See subjects, senders, dates before exporting
- Filter and refine selection interactively
- Avoid memorizing query syntax

**Threading strategy**:
- By default, preserve thread structure (create one .md per thread with messages in chronological order)
- `--flatten` flag creates one .md per message
- Each message within a thread gets a level-2 heading with sender/date

**Output format**:
```markdown
---
subject: "Re: API design discussion"
thread_id: "18d4f2a3b8c9e1f0"
message_ids: ["msg1", "msg2", "msg3"]
participants: ["alice@example.com", "bob@example.com"]
date_range: "2026-03-01 to 2026-03-03"
labels: ["important", "engineering"]
---

# Re: API design discussion

## Alice <alice@example.com> — 2026-03-01 14:32

Hey Bob, I've been thinking about the API design...

[converted markdown content]

---

## Bob <bob@example.com> — 2026-03-02 09:15

Thanks Alice, I like the approach. One question...

[converted markdown content]
```

**HTML conversion**: Use **markdownify** with pre-cleaning via BeautifulSoup:
1. Parse HTML with BeautifulSoup
2. Remove `<script>`, `<style>`, tracking pixels
3. Extract content (handle Gmail quote blocks specially)
4. Pass cleaned HTML to markdownify
5. Post-process: normalize whitespace, fix common artifacts

**File naming** (when `--organize-by date`):
```
./emails/
  2026-03-01_api-design-discussion.md
  2026-03-01_bug-report-auth.md
  2026-03-02_weekly-sync.md
```

**gog JSON Schema** (discovered via testing):

*Search results* (`gog gmail search --json '<query>'`):
```json
{
  "nextPageToken": "...",
  "threads": [
    {
      "id": "19cb3be7fdab5ca0",
      "date": "2026-03-03 13:48",
      "from": "sender@example.com",
      "subject": "Email subject",
      "labels": ["UNREAD", "INBOX"],
      "messageCount": 1
    }
  ]
}
```

*Thread details* (`gog gmail thread get <threadId> --json`):
```json
{
  "thread": {
    "id": "19cb3be7fdab5ca0",
    "historyId": "11753823",
    "messages": [
      {
        "id": "19cb3be7fdab5ca0",
        "internalDate": "1772542126000",
        "labelIds": ["UNREAD", "INBOX"],
        "payload": {
          "mimeType": "multipart/mixed",
          "headers": [
            {"name": "From", "value": "sender@example.com"},
            {"name": "To", "value": "recipient@example.com"},
            {"name": "Subject", "value": "Email subject"},
            {"name": "Date", "value": "Tue, 3 Mar 2026 12:48:46 +0000"},
            {"name": "Message-ID", "value": "<...>"},
            {"name": "In-Reply-To", "value": "<...>"},
            {"name": "References", "value": "<...>"}
          ],
          "body": {},
          "parts": [
            {
              "mimeType": "text/html",
              "partId": "0.0",
              "body": {
                "data": "PCFkb2N0eXBlIGh0bWw+...",  // base64-encoded HTML
                "size": 4547
              }
            }
          ]
        }
      }
    ]
  }
}
```

**Key parsing notes**:
- HTML body is in `.payload.parts[]` (find `mimeType: "text/html"`)
- Body data is base64-encoded (`body.data`)
- Headers are in `.payload.headers[]` as `{name, value}` pairs
- Threading headers: `Message-ID`, `In-Reply-To`, `References`
- Attachments appear in `parts[]` with `filename` field

**Trade-offs**:
- ✅ Clean CLI + visual TUI
- ✅ Handles threading naturally
- ✅ Modular code (easy to extend)
- ✅ Typer provides excellent UX (autocomplete, validation, help)
- ✅ TUI makes browsing and selection intuitive
- ⚠️ More complex than a single script
- ⚠️ Need to parse gog JSON output (schema might change)
- ⚠️ TUI adds dependency (Textual) and more code

## Design Decisions

Based on requirements and research, here are the finalized decisions:

### 1. Quote Handling
**Decision**: Preserve quotes as nested Markdown block quotes

Gmail quote blocks (`<div class="gmail_quote">`) will be converted to Markdown block quote syntax:
```markdown
> On Mar 1, Alice wrote:
> > Original message content
```

### 2. Inline Images
**Decision**: Download and save locally with relative paths

Images in `<img>` tags will be:
1. Downloaded to `<output_dir>/images/<email_id>_<image_name>`
2. Referenced in Markdown with relative paths: `![alt text](./images/thread123_image.png)`

### 3. Thread Deduplication
**Decision**: Deduplicate threads

If a search query matches multiple messages from the same thread, export the thread only once.

### 4. Incremental Updates
**Decision**: Skip existing non-empty files

When exporting to a directory that already contains output files:
- Check if file exists and has non-zero size
- Skip re-exporting (no overwrite)
- Log skipped files for user awareness

### 5. Error Handling
**Decisions**:
- **gog not installed**: Print dependency message and exit cleanly
- **gog authentication fails**: Forward gog's error message, suggest `gog auth login`
- **HTML conversion fails**: Log warning, continue with next message
- **Empty HTML body**: Export with placeholder text, log warning

---

## Removed Alternatives

### Approach B: Simple Pipeline Script

**Architecture**: Single Python file (~300 lines) with minimal dependencies.

**Structure**:
```
gog2md.py     # Everything in one file
```

**CLI interface**:
```bash
# Always works on search results
python gog2md.py 'newer_than:7d' --output-dir ./emails
python gog2md.py 'thread:18d4f2a3b8c9e1f0' --output-dir ./emails
```

**Workflow**:
1. Run `gog gmail search --json '<query>'`
2. Parse JSON → extract message/thread IDs
3. For each ID, run `gog gmail thread get <id> --json`
4. Convert HTML body to Markdown (html2text library - zero config needed)
5. Write one .md file per thread (flat structure)

**Output format**:
```markdown
# Re: API design discussion

**From:** Alice <alice@example.com>
**Date:** 2026-03-01 14:32
**Thread:** 18d4f2a3b8c9e1f0
**Labels:** important, engineering

---

[First message body in markdown]

---

**From:** Bob <bob@example.com>
**Date:** 2026-03-02 09:15

[Reply body in markdown]
```

**HTML conversion**: Use **html2text** with default settings:
- No pre-cleaning (html2text is aggressive about stripping junk)
- Accept that some formatting may be lost
- Fast and simple

**File naming**: `<thread_id>_<subject_slug>.md`

**Why not chosen**: Too simplistic for open source release. Lacks extensibility and visual interface. No YAML frontmatter.

### Approach C: Modular Package with Pluggable Converters

**Architecture**: Python package with a converter plugin system.

**Structure**:
```
gog2md/
├── gog2md/
│   ├── __init__.py
│   ├── cli.py
│   ├── gog_client.py
│   ├── converters/
│   │   ├── base.py          # Abstract converter interface
│   │   ├── markdownify.py   # Markdownify-based converter
│   │   ├── html2text.py     # html2text-based converter
│   │   └── markitdown.py    # Microsoft MarkItDown converter
│   ├── formatters/
│   │   ├── base.py
│   │   ├── thread.py        # Thread-aware formatter
│   │   └── flat.py          # Flat message formatter
│   └── writer.py
├── tests/
└── pyproject.toml
```

**CLI interface**:
```bash
gog2md search 'label:receipts' \
  --converter markdownify \   # or html2text, markitdown
  --format thread \            # or flat
  --output-dir ./emails
```

**Converter abstraction**:
```python
class BaseConverter:
    def convert(self, html: str) -> str:
        """Convert HTML to Markdown."""
        raise NotImplementedError

class MarkdownifyConverter(BaseConverter):
    def convert(self, html: str) -> str:
        # Pre-clean with BeautifulSoup
        # Convert with markdownify
        # Post-process
        return markdown
```

**Why this helps**:
- Different converters for different email types (receipts vs. technical discussions)
- Easy to A/B test conversion quality
- Users can contribute new converters
- Future: could add PDF, plain text, or custom format converters

**Why not chosen**: Over-engineered for initial use case. Plugin system adds complexity without clear immediate benefit. Can always refactor to this later if needed.

---

## Implementation Priority

**Phase 1: Core CLI**
1. gog wrapper (search, thread get, JSON parsing)
2. HTML-to-Markdown converter (markdownify + BeautifulSoup pre-cleaning)
3. Thread-aware writer (YAML frontmatter + Markdown output)
4. `search` and `thread` commands

**Phase 2: Enhancements**
5. Quote block preservation
6. Inline image downloading
7. File organization options (by date/thread/label)
8. `message` command (single message export)

**Phase 3: TUI**
9. Textual TUI scaffolding
10. Message list table view
11. Search and label filtering
12. Export selected messages

**Phase 4: Polish**
13. Error handling refinements
14. Incremental update logic
15. Tests and documentation
16. README, examples, GIF demos
