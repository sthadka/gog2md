# gog2md

Convert Gmail emails to Markdown using [gog](https://github.com/steipete/gogcli).

## Features

- Export Gmail threads and messages to well-formatted Markdown
- YAML frontmatter with metadata (subject, participants, dates, labels)
- Gmail quote block conversion to `>` blockquote syntax
- File organization by date, thread ID, or label
- Label filtering for search exports
- `--strip-quotes` flag to remove quoted replies
- Interactive TUI for browsing and selecting threads
- Fully local: no credentials stored, relies on `gog` for Gmail access

## Requirements

- Python 3.11+
- [gog](https://github.com/steipete/gogcli) installed and authenticated

## Installation

```bash
# Install with uv (recommended)
uv pip install gog2md

# Or with pip
pip install gog2md
```

### Install gog

```bash
brew install steipete/tap/gog
gog auth login
```

## Usage

### Search and export

```bash
# Export threads matching a query (organized by date)
gog2md search 'newer_than:7d'

# Specify output directory and organization
gog2md search 'label:important' --output-dir ./emails --organize-by label

# Filter by label and strip quoted replies
gog2md search 'newer_than:30d' --label INBOX --strip-quotes

# Limit results
gog2md search 'from:boss@company.com' --max-results 20
```

### Export a thread

```bash
gog2md thread <thread-id> --output ./thread.md
gog2md thread <thread-id> --strip-quotes --flatten
```

### Export a single message

```bash
gog2md message <message-id> --output ./message.md
```

### Interactive TUI

```bash
gog2md tui
```

**TUI keyboard shortcuts:**
| Key | Action |
|-----|--------|
| Space | Toggle selection |
| a | Select all |
| n | Deselect all |
| e | Export selected |
| r | Refresh |
| q | Quit |

## Output Format

Each thread exports as a single `.md` file:

```markdown
---
subject: "Re: API design discussion"
thread_id: "18d4f2a3b8c9e1f0"
message_ids: ["msg1", "msg2"]
participants: ["alice@example.com", "bob@example.com"]
date_range: "2026-03-01 to 2026-03-03"
labels: ["INBOX", "important"]
exported_at: "2026-03-03T14:32:00Z"
---

# Re: API design discussion

## Alice Johnson <alice@example.com> — 2026-03-01 14:32

Hey Bob, I've been thinking about the API design...

---

## Bob Smith <bob@example.com> — 2026-03-02 09:15

> On Mar 1, Alice wrote:
> > Hey Bob...

Thanks Alice, I like the approach...
```

## File Organization

| Strategy | Path format |
|----------|-------------|
| `date` (default) | `./emails/2026-03-01_subject-slug.md` |
| `thread` | `./emails/<thread-id>_subject-slug.md` |
| `label` | `./emails/<primary-label>/subject-slug.md` |

## Development

```bash
git clone https://github.com/you/gog2md
cd gog2md
uv venv && uv pip install -e ".[dev]"

# Run tests
uv run pytest

# Quality gates
uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run mypy gog2md/
```

## Troubleshooting

**`gog command not found`**
Install gog: `brew install steipete/tap/gog`

**`gog authentication failed`**
Re-authenticate: `gog auth login`

**`Empty message` in output**
The email may be plain text only; gog2md falls back to the text body automatically.

## License

MIT
